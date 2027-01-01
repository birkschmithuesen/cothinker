# CoThinker — surfaces/inscribe_workshop: the web app (page, assets, short links, sockets)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""FastAPI app of the InScribe Workshop surface.

The desk pages: `/table/<NN>/desk` (one table) and `/desk` (the room overview),
behind a table token. A desk talks over the table's socket (`/table/<NN>/ws`), its
hello naming `client: "desk"`; the room's `Desk` answers its `desk_control`.

Per table: the phone page (`/table/<NN>/?t=<token>&seat=<k>`), its assets, the
shared phone skin, one web socket (`/table/<NN>/ws?t=<token>`) and its poster
image once composed (`/table/<NN>/poster?t=<token>`, `plugins/poster`'s
`poster-<NN>.png` artefact). The short link `/s/<NN><k>/<TOKEN8>` redirects to
the seat URL. Every refusal is the same plain-text 404, so nothing tells which
part was wrong.

Threading: sockets live on the event loop, the `Room` and its blocks on
threads. A socket's `Connection.send` is called from any thread; it only
enqueues (`call_soon_threadsafe`) and a writer task sends. Incoming text goes to
`Table.on_text` in a worker thread, one frame at a time per socket."""
from __future__ import annotations

import asyncio
import re
import secrets
import threading
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import PlainTextResponse, RedirectResponse, Response

from surfaces.external_display.app import create_router as create_display_router
from surfaces.inscribe_workshop.desk import Desk
from surfaces.inscribe_workshop.links import seat_url
from surfaces.inscribe_workshop.room import TABLE_SIZE, Connection, Room
from surfaces.inscribe_workshop.strings import render_cue_sheet_bytes, render_strings_bytes

REPO = Path(__file__).resolve().parents[2]
STATIC_DIR = Path(__file__).resolve().parent / "static"
SKIN_DIR = REPO / "stage" / "static" / "workshop"

ASSET = re.compile(r"^[a-z0-9-]+\.(html|js)\Z")
SKIN_PREFIX = "skin/"
SKIN_ASSET = re.compile(r"^[a-z0-9-]+\.(css|svg|png|webp|woff2)\Z")
SKIN_CTYPE = {"css": "text/css; charset=utf-8", "svg": "image/svg+xml", "png": "image/png",
              "webp": "image/webp", "woff2": "font/woff2"}
CTYPE = {"html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8", **SKIN_CTYPE}
NN = re.compile(r"^\d{2}\Z")
SHORT_LINK_ROUTE = re.compile(r"^/s/(\d{2})(\d)/([0-9A-Z]{8})\Z")
MAX_FRAME = 1 << 16          # incoming text frames: small JSON only
PING_TIMEOUT_S = 60.0        # for the launcher's uvicorn `ws_ping_timeout`
OUT_QUEUE_MAX = 500          # frames waiting for one slow phone
CLOSE_POLICY = 1008
CLOSE_TOO_BIG = 1009


def _not_found() -> Response:
    return PlainTextResponse("not found", status_code=404)


def _bytes_response(body: bytes, ctype: str) -> Response:
    return Response(body, status_code=200,
                    headers={"Content-Type": ctype, "Cache-Control": "no-store"})


def _file_response(path: Path, ctype: str) -> Response:
    return _bytes_response(path.read_bytes(), ctype)


def _skin_file(rest: str, skin_dir: Path) -> Path | None:
    """`skin/<name>` -> the file in `skin_dir`, else None (bad name, missing)."""
    name = rest[len(SKIN_PREFIX):]
    if not SKIN_ASSET.fullmatch(name):
        return None
    f = Path(skin_dir) / name
    return f if f.is_file() else None


class _Sink:
    """The bridge between the thread-safe `Connection.send` and the socket's writer task."""

    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.queue: asyncio.Queue = asyncio.Queue()
        self._lock = threading.Lock()
        self._pending = 0          # frames scheduled or queued, not yet taken by the writer
        self.alive = True

    def send(self, line: str) -> bool:
        with self._lock:
            if not self.alive or self._pending >= OUT_QUEUE_MAX:
                return False
            self._pending += 1
        self.loop.call_soon_threadsafe(self.queue.put_nowait, line)
        return True

    def close(self, code: int) -> None:
        """Queued behind the pending frames; the writer closes the socket."""
        self.alive = False
        try:
            self.loop.call_soon_threadsafe(self.queue.put_nowait, code)
        except RuntimeError:       # the loop is gone: nothing left to close
            pass

    def taken(self) -> None:
        with self._lock:
            self._pending -= 1


async def _writer(ws: WebSocket, sink: _Sink) -> None:
    try:
        while True:
            item = await sink.queue.get()
            if isinstance(item, int):
                await ws.close(code=item)
                return
            sink.taken()
            await ws.send_text(item)
    except Exception:  # noqa: BLE001 -- the peer is gone; the reader ends the session
        sink.alive = False


def create_app(room: Room, *, static_dir: Path = STATIC_DIR, skin_dir: Path = SKIN_DIR) -> FastAPI:
    app = FastAPI(redirect_slashes=False, docs_url=None, redoc_url=None, openapi_url=None)
    room.desk or Desk(room)     # the table sockets route desk messages to the room's desk

    def desk_scope(nn: str | None, token: str) -> bool:
        """A table's desk needs that table's token; the room overview any table's."""
        if nn is None:
            return any(room.token_ok(n, token) for n in room.tables)
        return NN.match(nn) is not None and nn in room.tables and room.token_ok(nn, token)

    def desk_page(nn: str | None, request: Request) -> Response:
        if not desk_scope(nn, request.query_params.get("t", "")):
            return _not_found()
        page = static_dir / ("desk.html" if nn is not None else "gp-desk.html")
        return _file_response(page, CTYPE["html"]) if page.is_file() else _not_found()

    @app.get("/desk")
    def overview_page(request: Request) -> Response:
        return desk_page(None, request)

    @app.get("/desk/{name}")
    def overview_file(name: str, request: Request) -> Response:
        m = ASSET.match(name)
        if m is None:
            return _not_found()
        if name == "cue-sheet-data.js":
            try:
                body = render_cue_sheet_bytes(static_dir, room.instance)
            except (OSError, ValueError) as e:
                room.log(f"desk: cue sheet failed: {type(e).__name__}")
                return _not_found()
            return _bytes_response(body, CTYPE["js"])
        if name == "strings.js":
            try:
                body = render_strings_bytes(room.language, static_dir, room.instance, room.log)
            except (OSError, ValueError) as e:
                room.log(f"desk: strings failed: {type(e).__name__}")
                return _not_found()
            return _bytes_response(body, CTYPE["js"])
        f = static_dir / name
        return _file_response(f, CTYPE[m.group(1)]) if f.is_file() else _not_found()

    @app.get("/table/{nn}/desk")
    def table_desk_page(nn: str, request: Request) -> Response:
        return desk_page(nn, request)

    if room.display is not None:          # wall, floor and room, next to the phone app
        icons = (room.instance.root / "content" / "external-display" / "icons"
                 if room.instance is not None else None)
        app.include_router(create_display_router(
            room.display, token=room.token or room.secret, instance=room.instance,
            icons_dir=icons))

    @app.get("/s/{code}/{tok8}")
    def short_link(code: str, tok8: str) -> Response:
        m = SHORT_LINK_ROUTE.match(f"/s/{code}/{tok8}")
        if m is None:
            return _not_found()
        nn, seat, given = m.group(1), int(m.group(2)), m.group(3)
        want = room.short_token(nn)
        if (nn not in room.tables or not 1 <= seat <= TABLE_SIZE or room.base_url is None
                or want is None or not secrets.compare_digest(given, want)):
            return _not_found()
        return RedirectResponse(seat_url(room.base_url, nn, room.token_for(nn), seat),
                                status_code=302, headers={"Cache-Control": "no-store"})

    @app.get("/table/{nn}/poster")
    def table_poster(nn: str, request: Request) -> Response:
        if NN.match(nn) is None or nn not in room.tables:
            return _not_found()
        token = request.query_params.get("t", "")
        if not room.token_ok(nn, token):
            return _not_found()
        data = room.table(nn).poster_bytes()
        return _bytes_response(data, "image/png") if data is not None else _not_found()

    @app.get("/table/{nn}/{rest:path}")
    def table_file(nn: str, rest: str, request: Request) -> Response:
        if NN.match(nn) is None or nn not in room.tables:
            return _not_found()
        if rest == "":
            token = request.query_params.get("t", "")
            if not room.token_ok(nn, token):
                return _not_found()
            page = static_dir / "table.html"
            return _file_response(page, CTYPE["html"]) if page.is_file() else _not_found()
        if rest.startswith(SKIN_PREFIX):             # the phone's look: by name, no token
            f = _skin_file(rest, skin_dir)
            return _file_response(f, SKIN_CTYPE[f.suffix[1:]]) if f is not None else _not_found()
        m = ASSET.match(rest)
        if m is None:
            return _not_found()
        if rest == "cue-sheet-data.js":
            try:
                body = render_cue_sheet_bytes(static_dir, room.instance)
            except (OSError, ValueError) as e:
                room.log(f"table {nn}: cue sheet failed: {type(e).__name__}")
                return _not_found()
            return _bytes_response(body, CTYPE["js"])
        if rest == "strings.js":                     # the table's own language, same name
            try:
                body = render_strings_bytes(room.table(nn).language, static_dir,
                                            room.instance, room.log)
            except (OSError, ValueError) as e:
                room.log(f"table {nn}: strings failed: {type(e).__name__}")
                return _not_found()
            return _bytes_response(body, CTYPE["js"])
        f = static_dir / rest
        return _file_response(f, CTYPE[m.group(1)]) if f.is_file() else _not_found()

    @app.websocket("/table/{nn}/ws")
    async def table_socket(ws: WebSocket, nn: str) -> None:
        if NN.match(nn) is None or not room.token_ok(nn, ws.query_params.get("t", "")):
            await ws.close(code=CLOSE_POLICY)        # before accept: refused
            return
        await ws.accept()
        table = room.table(nn)
        sink = _Sink(asyncio.get_running_loop())
        conn = Connection(sink.send, sink.close)
        writer = asyncio.create_task(_writer(ws, sink))
        table.connect(conn)
        try:
            while True:
                event = await ws.receive()
                if event["type"] == "websocket.disconnect":
                    break
                text = event.get("text")
                if text is None:
                    data = event.get("bytes")
                    if data:                          # s16le mono 16 kHz PCM (static/table.js sendPcm)
                        await asyncio.to_thread(table.on_pcm, data)
                    continue
                if len(text.encode()) > MAX_FRAME:
                    sink.close(CLOSE_TOO_BIG)
                    await asyncio.wait({writer}, timeout=1.0)   # let the close frame out
                    break
                await asyncio.to_thread(table.on_text, conn, text)
        finally:
            sink.alive = False
            table.disconnect(conn)
            writer.cancel()
            await asyncio.gather(writer, return_exceptions=True)

    return app
