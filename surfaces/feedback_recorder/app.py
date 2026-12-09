# CoThinker — surfaces/feedback_recorder/app.py (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Routes: GET /feedback/ (page), GET /feedback/{asset}, POST /feedback/upload.
Every refusal is the same plain 404, except a bad table/seat or size on upload (400)."""
from __future__ import annotations

import html
import json
import re
import time
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from .store import FeedbackStore
from .tokens import token_ok

HERE = Path(__file__).resolve().parent
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
TABLE_RE = re.compile(r"[0-9]{2}")
OTHER_METHODS = ["POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
FONT_RE = re.compile(r"^[a-z0-9-]+\.woff2$")
STATIC = {"feedback.js": (HERE / "static" / "feedback.js", "text/javascript; charset=utf-8"),
          "feedback.css": (HERE / "static" / "feedback.css", "text/css; charset=utf-8"),
          "tokens.css": (HERE / "tokens.css", "text/css; charset=utf-8")}
STRINGS = json.loads((HERE / "strings.json").read_text(encoding="utf-8"))["en"]
PAGE = (HERE / "static" / "feedback.html").read_text(encoding="utf-8")
DATA_KEYS = ("speak", "done", "saved", "retry", "uploading", "saved_ok", "upload_failed", "recording",
             "mic_denied", "unsupported")


def valid_table(s: str) -> bool:
    return bool(TABLE_RE.fullmatch(s or ""))


def valid_seat(s: str) -> bool:
    return (s or "").isascii() and (s or "").isdigit() and 1 <= int(s) <= 5


def _headers(ctype: str) -> dict:
    return {"Content-Type": ctype, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex, nofollow"}


def _not_found() -> Response:
    return Response(b"not found", status_code=404, headers=_headers("text/plain"))


def _json(code: int, obj: dict) -> Response:
    return Response(json.dumps(obj), status_code=code, headers=_headers("application/json"))


def render_page(table: str, seat: str, strings: dict | None = None) -> str:
    s = strings or STRINGS
    attrs = {"info": s["info"].format(table=table, seat=seat), **{k: s[k] for k in DATA_KEYS}}
    data = " ".join(f'data-{k.replace("_", "-")}="{html.escape(v, quote=True)}"' for k, v in attrs.items())
    out = PAGE.replace("{{data}}", data)
    for k in ("info", "speak", "done", "retry"):
        out = out.replace("{{%s}}" % k, html.escape(attrs[k]))
    return out.replace("{{saved}}", html.escape(s["saved"].format(n=0)))


def create_router(run_dir: Path, *, token: str, secret: str = "") -> APIRouter:
    router = APIRouter()
    store = FeedbackStore(run_dir)

    def other_method() -> Response:
        return _not_found()

    def get(path: str):
        """GET and HEAD; every other method on the path is the same plain 404."""
        def deco(fn):
            router.add_api_route(path, fn, methods=["GET", "HEAD"])
            router.add_api_route(path, other_method, methods=OTHER_METHODS, include_in_schema=False)
            return fn
        return deco

    def allowed(request: Request) -> bool:
        q = request.query_params
        return token_ok(q.get("t", ""), q.get("table", ""), token, secret)

    @get("/feedback/")
    def page(request: Request) -> Response:
        q = request.query_params
        table, seat = q.get("table", ""), q.get("seat", "")
        if not allowed(request) or not valid_table(table) or not valid_seat(seat):
            return _not_found()
        return Response(render_page(table, seat).encode("utf-8"), headers=_headers("text/html; charset=utf-8"))

    router.add_api_route("/feedback/upload", other_method, methods=["GET", "HEAD", "PUT", "DELETE", "PATCH", "OPTIONS"],
                         include_in_schema=False)

    @router.post("/feedback/upload")
    async def upload(request: Request) -> Response:
        if not allowed(request):
            return _not_found()
        q = request.query_params
        table, seat = q.get("table", ""), q.get("seat", "")
        if not valid_table(table) or not valid_seat(seat):
            return _json(400, {"ok": False, "error": "bad table or seat"})
        try:
            length = int(request.headers.get("content-length", ""))
        except ValueError:
            return _json(400, {"ok": False, "error": "missing content-length"})
        if length < 0 or length > MAX_UPLOAD_BYTES:
            return _json(400, {"ok": False, "error": "too large"})
        body = await request.body()
        row = await run_in_threadpool(store.save, table, seat, request.headers.get("content-type", ""), body,
                                      int(time.time() * 1000))
        return _json(200, {"ok": True, "file": row["file"]})

    @get("/feedback/fonts/{name}")
    def font(name: str) -> Response:
        path = HERE / "fonts" / name
        if not FONT_RE.match(name) or not path.is_file():
            return _not_found()
        return Response(path.read_bytes(), headers=_headers("font/woff2"))

    @get("/feedback/{name}")
    def asset(name: str) -> Response:
        spec = STATIC.get(name)
        if spec is None:
            return _not_found()
        return Response(spec[0].read_bytes(), headers=_headers(spec[1]))

    return router
