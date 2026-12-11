# CoThinker — surfaces/guest_view/app.py: the public results pages (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Guest view (issue #381): the previous implementation's public results pages,
ported 1:1 onto release records (ADR 0034) and the phase bar. Read-only: no write
verb, no action. Paths: ADR 0035."""
from __future__ import annotations

import mimetypes
import re
from pathlib import Path
from typing import Callable, Iterator, Sequence

from fastapi import APIRouter
from fastapi.responses import Response

from shared.surface import UserAction, ViewIntent

from .entries import entries, phase_reached, served_name
from .landing import landing_photo, load_landing, render_landing
from .pages import (render_results_graph_page, render_results_page, render_results_prologue_page,
                    render_text)
from .strings import Strings

HERE = Path(__file__).resolve().parent
STATIC = {"guest_view.css": (HERE / "static" / "guest_view.css", "text/css; charset=utf-8"),
          "results.js": (HERE / "static" / "results.js", "text/javascript; charset=utf-8"),
          "results-graph.js": (HERE / "static" / "results-graph.js", "text/javascript; charset=utf-8"),
          "tokens.css": (HERE / "tokens.css", "text/css; charset=utf-8")}
FONT_RE = re.compile(r"^[a-z0-9-]+\.woff2$")
NN = re.compile(r"^\d{2}$")
TXT = re.compile(r"^(\d{2})\.txt$")
OTHER_METHODS = ["POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
PHOTO_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")
POSTER = re.compile(r"^tisch-(\d{2})-v[A-Za-z0-9.]+-titled\.png$")


def _html_headers(frame_ancestors: str) -> dict:
    return {"Content-Security-Policy": (f"frame-ancestors {frame_ancestors}; default-src 'self'; img-src 'self'; "
                                        "style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'"),
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}


def _plain(ctype: str) -> dict:
    return {"Content-Type": ctype, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}


def _not_found() -> Response:
    return Response(b"not found", status_code=404, headers=_plain("text/plain; charset=utf-8"))


def _redirect(status: int, location: str) -> Response:
    return Response(b"", status_code=status, headers={**_plain("text/plain; charset=utf-8"), "Location": location})


def _file(path: Path, ctype: str) -> Response:
    try:
        data = path.read_bytes()
    except OSError:
        return _not_found()
    return Response(data, headers=_plain(ctype))


def create_router(source: Callable[[], Sequence[ViewIntent]], *, instance_root: Path | None = None,
                  language: str = "en", poster_source: Callable[[str], bytes | None] = lambda nn: None,
                  icon_dir: Path | None = None, results_from_phase: str = "8",
                  frame_ancestors: str = "'none'") -> APIRouter:
    router = APIRouter()

    def other_method() -> Response:
        return _not_found()

    def get(path: str):
        """GET and HEAD; every other method on the path is a plain 404."""
        def deco(fn):
            router.add_api_route(path, fn, methods=["GET", "HEAD"])
            router.add_api_route(path, other_method, methods=OTHER_METHODS, include_in_schema=False)
            return fn
        return deco

    strings = Strings(instance_root)

    def html_page(body: str) -> Response:
        return Response(body.encode("utf-8"), media_type="text/html; charset=utf-8",
                        headers=_html_headers(frame_ancestors))

    def entry_for(items: Sequence[ViewIntent], nn: str) -> dict | None:
        return next((e for e in entries(items) if e["table"] == nn), None)

    def icon(seat: int) -> str | None:
        if icon_dir is None:
            return None
        try:
            return (Path(icon_dir) / f"icon-object-{seat - 1}.svg").read_text(encoding="utf-8")
        except OSError:
            return None

    @get("/")
    def root() -> Response:
        items = list(source())
        landing = load_landing(instance_root)
        if landing is None:
            return _not_found()
        if phase_reached(items, results_from_phase) and entries(items):
            return _redirect(302, "/results/")
        headers = {**_plain("text/html; charset=utf-8"), "Cache-Control": "no-cache",
                   "X-Robots-Tag": "noindex, nofollow, noarchive"}
        return Response(render_landing(landing).encode("utf-8"), headers=headers)

    @get("/results")
    def results_slash() -> Response:
        return _redirect(301, "/results/")

    @get("/results/")
    @get("/results/index.html")
    def overview() -> Response:
        items = list(source())
        return html_page(render_results_page(entries(items), strings.for_language(language), language))

    @get("/results/tisch")
    @get("/results/tisch/")
    def table_prefix() -> Response:
        return _not_found()

    @get("/results/tisch/{name}")
    def table_or_text(name: str) -> Response:
        items = list(source())
        m = TXT.match(name)
        if m:
            entry = entry_for(items, m.group(1))
            if entry is None:
                return _not_found()
            body = render_text(entry, strings.for_language(language)).encode("utf-8")
            headers = {**_plain("text/plain; charset=utf-8"),
                       "Content-Disposition": f'attachment; filename="prolog-tisch-{m.group(1)}.txt"'}
            return Response(body, headers=headers)
        if NN.match(name) and entry_for(items, name) is not None:
            return _redirect(301, f"/results/tisch/{name}/")
        return _not_found()

    @get("/results/tisch/{nn}/")
    @get("/results/tisch/{nn}/index.html")
    def prologue(nn: str) -> Response:
        entry = entry_for(list(source()), nn) if NN.match(nn) else None
        if entry is None:
            return _not_found()
        return html_page(render_results_prologue_page(entry, strings.for_language(language), language))

    @get("/results/tisch/{nn}/graph")
    def graph_slash(nn: str) -> Response:
        if not NN.match(nn) or entry_for(list(source()), nn) is None:
            return _not_found()
        return _redirect(301, f"/results/tisch/{nn}/graph/")

    @get("/results/tisch/{nn}/graph/")
    @get("/results/tisch/{nn}/graph/index.html")
    def graph(nn: str) -> Response:
        entry = entry_for(list(source()), nn) if NN.match(nn) else None
        if entry is None:
            return _not_found()
        return html_page(render_results_graph_page(entry, strings.for_language(language), language, icon))

    @get("/results/plakat/{name}")
    def poster(name: str) -> Response:
        m = POSTER.match(name)
        entry = entry_for(list(source()), m.group(1)) if m else None
        if entry is None or entry.get("poster") is None or entry["poster"]["served"] != name:
            return _not_found()
        data = poster_source(m.group(1))
        if data is None:
            return _not_found()
        return Response(data, headers=_plain("image/png"))

    @get("/results/fonts/{name}")
    def font(name: str) -> Response:
        if not FONT_RE.match(name):
            return _not_found()
        return _file(HERE / "fonts" / name, "font/woff2")

    @get("/results/{name}")
    def static_file(name: str) -> Response:
        spec = STATIC.get(name)
        return _file(*spec) if spec else _not_found()

    def photo_route(suffix: str) -> None:
        @get("/{stem}" + suffix)
        def photo(stem: str) -> Response:
            name = stem + suffix
            path = landing_photo(instance_root, name)
            if path is None:
                return _not_found()
            ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
            return _file(path, ctype)

    for suffix in PHOTO_SUFFIXES:
        photo_route(suffix)

    return router


class GuestViewSurface:
    """A `Surface` (ADR 0006) over the current intents. Read-only: `actions()`
    always yields nothing."""

    name = "guest_view"
    kinds = frozenset({"artefact", "status"})

    def render(self, intents: Sequence[ViewIntent]) -> str:
        return render_results_page(entries(intents), Strings(None).for_language("en"), "en")

    def actions(self) -> Iterator[UserAction]:
        return iter(())


def make_surface() -> GuestViewSurface:
    return GuestViewSurface()
