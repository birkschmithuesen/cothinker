# CoThinker — surfaces/external_display: the web app (wall, floor, room pages and their polls)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""FastAPI router of the External Display surface.

Pages (token `?t=` required; a wrong or missing token is the same plain 404 as a wrong
path): `/wall`, `/floor`, `/room`. `/wall?view=timer` and `/wall?view=graph` show a meeting's
timer or graph instead of the workshop wall. Their polls, from the room runtime's intents:
`/wall/state.json`, `/wall/layout.json`, `/wall/cue.json`, `/wall/room_mode.json`, `/wall/projection.json`,
`/wall/poster/<nn>` (a table's composed poster PNG, 404 until it exists),
`/floor/seats.json`, `/wall/control.json` and `/wall/room-look.json` (empty unless the display
provides them) and `/wall/seat_qr_gate.json` (open from the room start). `POST /wall/start?t=...` is the operator's
start: it becomes a `UserAction` on `room:start`.

Assets (`/wall/static/`, `/floor/static/`, `/room/static/`, no token): the surface's own
files, `strings.js` built from the instance's content, the vendored graph library and the
fonts from `stage/static`, and object icons from the instance's `external-display/icons/`."""
from __future__ import annotations

import json
import logging
import re
import secrets
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import PlainTextResponse, Response

from shared.instance import InstanceError
from surfaces.external_display.display import ExternalDisplay
from surfaces.external_display.strings import render_strings_bytes

REPO = Path(__file__).resolve().parents[2]
STATIC_DIR = Path(__file__).resolve().parent / "static"
VENDOR_DIR = REPO / "stage" / "static" / "vendor"
FONT_DIR = REPO / "surfaces" / "design" / "fonts"
MIC_ICON = REPO / "stage" / "static" / "workshop" / "icon-mic.svg"   # the one microphone every instance draws

OWN_ASSET = re.compile(r"^[a-z0-9-]+\.(html|js|css)\Z")
FONT_ASSET = re.compile(r"^[a-z0-9-]+\.woff2\Z")
VENDOR_ASSET = re.compile(r"^cytoscape\.min\.js\Z")
ICON_ASSET = re.compile(r"^(?:icon-)?([a-z0-9-]+)\.svg\Z")
CTYPE = {"html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8",
         "css": "text/css; charset=utf-8", "woff2": "font/woff2", "svg": "image/svg+xml",
         "json": "application/json", "png": "image/png"}
PROJECTION_VIEWS = ("timer", "graph")

_log = logging.getLogger("external_display")


def _not_found() -> Response:
    return PlainTextResponse("not found", status_code=404)


def _bytes(body: bytes, ctype: str) -> Response:
    return Response(body, status_code=200, headers={
        "Content-Type": ctype, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


def _json(value) -> Response:
    return _bytes(json.dumps(value, ensure_ascii=False).encode("utf-8"), CTYPE["json"])


def _file(path: Path, ext: str) -> Response:
    return _bytes(path.read_bytes(), CTYPE[ext]) if path.is_file() else _not_found()


def missing_icon_files(instance, icons_dir: Path | None) -> list[str]:
    """The `icon-<id>.svg` files that the instance's `content/object_icons.json` names but
    its icons folder lacks. Empty without an instance or a mapping (the plain-marker default)."""
    if instance is None:
        return []
    try:
        data = json.loads(instance.content("object_icons.json").read_text(encoding="utf-8"))
    except (InstanceError, OSError, ValueError):
        return []
    if not isinstance(data, dict):
        return []
    out: list[str] = []
    for icon_id in data.values():
        if not isinstance(icon_id, str) or not re.fullmatch(r"[a-z0-9-]+", icon_id):
            continue
        name = f"icon-{icon_id}.svg"
        if name in out:
            continue
        have = icons_dir is not None and any(
            (Path(icons_dir) / f).is_file() for f in (name, f"{icon_id}.svg"))
        if not have:
            out.append(name)
    return out


def create_router(display: ExternalDisplay, *, token: str, instance=None,
                  static_dir: Path = STATIC_DIR, vendor_dir: Path = VENDOR_DIR,
                  font_dir: Path = FONT_DIR, icons_dir: Path | None = None,
                  log=_log.warning) -> APIRouter:
    router = APIRouter()
    want = token.encode("utf-8")
    for missing in missing_icon_files(instance, icons_dir):
        log(f"object_icons.json maps an object to an icon, but {missing} is missing "
            f"from external-display/icons; that seat marker stays plain")

    def allowed(request: Request) -> bool:
        given = request.query_params.get("t", "").encode("utf-8")
        return bool(given) and bool(want) and secrets.compare_digest(given, want)

    def asset(name: str) -> Response:
        if name == "strings.js":
            return _bytes(render_strings_bytes(instance, log), CTYPE["js"])
        m = OWN_ASSET.match(name)
        if m is not None:
            return _file(static_dir / name, m.group(1))
        if FONT_ASSET.match(name):
            return _file(font_dir / name, "woff2")
        if VENDOR_ASSET.match(name):
            return _file(vendor_dir / name, "js")
        return _not_found()

    def icon(name: str) -> Response:
        m = ICON_ASSET.match(name)
        if m is None:
            return _not_found()
        # An instance ships `icon-<id>.svg`; the bare `<id>.svg` form is still accepted.
        if icons_dir is not None:
            for file in (name, f"{m.group(1)}.svg"):
                if (Path(icons_dir) / file).is_file():
                    return _file(Path(icons_dir) / file, "svg")
        # The mic badge is no seat symbol: every instance draws the same microphone, so one
        # without its own `icon-mic.svg` gets the shared one (else the badge is a broken image).
        return _file(MIC_ICON, "svg") if m.group(1) == "mic" else _not_found()

    @router.get("/wall/static/{name}")
    def wall_static(name: str) -> Response:
        m = ICON_ASSET.match(name)
        return icon(name) if m is not None and name.startswith("icon-") else asset(name)

    def font(name: str) -> Response:
        # tokens.css names `fonts/<flat-name>.woff2`; same flat-name rule as `asset`.
        return _file(font_dir / name, "woff2") if FONT_ASSET.match(name) else _not_found()

    @router.get("/wall/static/fonts/{name}")
    def wall_font(name: str) -> Response:
        return font(name)

    @router.get("/floor/static/fonts/{name}")
    def floor_font(name: str) -> Response:
        return font(name)

    @router.get("/room/static/fonts/{name}")
    def room_font(name: str) -> Response:
        return font(name)

    @router.get("/floor/static/icons/{name}")
    def floor_icon(name: str) -> Response:
        return icon(name)

    @router.get("/floor/static/{name}")
    def floor_static(name: str) -> Response:
        return asset(name)

    @router.get("/room/static/{name}")
    def room_static(name: str) -> Response:
        return asset(name)

    @router.get("/wall")
    def wall(request: Request) -> Response:
        if not allowed(request):
            return _not_found()
        view = request.query_params.get("view", "")
        if view in PROJECTION_VIEWS:
            return _file(static_dir / "projection.html", "html")
        return _file(static_dir / "wall.html", "html")

    @router.get("/floor")
    def floor(request: Request) -> Response:
        return _file(static_dir / "floor.html", "html") if allowed(request) else _not_found()

    @router.get("/room")
    def room(request: Request) -> Response:
        return _file(static_dir / "room.html", "html") if allowed(request) else _not_found()

    @router.get("/wall/poster/{nn}")
    def wall_poster(nn: str, request: Request) -> Response:
        if not allowed(request):
            return _not_found()
        data = display.poster_bytes(nn)
        return _bytes(data, CTYPE["png"]) if data else _not_found()

    polls = {
        "/wall/state.json": display.wall_state,
        "/wall/layout.json": display.page_layout,
        "/wall/cue.json": display.cue,
        "/wall/room_mode.json": display.room_mode,
        "/wall/projection.json": display.projection,
        "/floor/seats.json": display.floor_seats,
        # Driven from the desk; a display that knows them answers, else the pages keep
        # their defaults.
        "/wall/control.json": getattr(display, "control", dict),
        "/wall/seat_qr_gate.json": getattr(display, "seat_qr_gate", dict),
        "/wall/room-look.json": getattr(display, "room_look", dict),
    }

    def poll(path: str, produce):
        @router.get(path)
        def handler(request: Request) -> Response:
            return _json(produce()) if allowed(request) else _not_found()
        handler.__name__ = "poll_" + re.sub(r"\W", "_", path)

    for path, produce in polls.items():
        poll(path, produce)

    @router.post("/wall/start")
    def start(request: Request) -> Response:
        if not allowed(request):
            return _not_found()
        display.start()
        return PlainTextResponse("ok")

    return router


def create_app(display: ExternalDisplay, *, token: str, **kw) -> FastAPI:
    app = FastAPI(redirect_slashes=False, docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(create_router(display, token=token, **kw))
    return app
