# CoThinker — surfaces/quote_wall/curation.py: staff view of every published quote (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Post-moderation (design spec Q16, Q17): every quote is live at once; staff
list all of them, newest first, and deactivate or re-activate one at a
time. `/curation/api/*` needs a bearer token (the staff password in the
`Authorization` request header), compared in constant time; no configured password refuses everything (503). The page
itself is public and holds no data."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Mapping, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from shared.results_store import iso_utc
from surfaces.contract.quote_curation import ActiveChange, CurationItem, CurationList
from surfaces.operator.auth import check_token

STATIC_DIR = Path(__file__).resolve().parent / "static"
PAGE_ASSETS = {"curation.js": "text/javascript", "curation.css": "text/css",
               "curation-texts.js": "text/javascript", "tokens.css": "text/css"}


def to_curation_item(item: Mapping) -> CurationItem:
    p = item["payload"]
    return CurationItem(id=item["id"], quote=p["quote"], crew=p["crew"], question_id=p["question_id"],
                        question=p["question"], published_at=iso_utc(item["published_at"]),
                        changed_at=iso_utc(item["changed_at"]), active=bool(item["active"]))


def create_curation_router(*, list_items: Callable[[], list[dict]],
                           set_active: Callable[[str, bool], Optional[dict]],
                           password: Optional[str]) -> APIRouter:
    def require_password(request: Request) -> None:
        if not password:
            raise HTTPException(status_code=503, detail="curation password not configured")
        header = request.headers.get("authorization", "")
        candidate = header[len("Bearer "):] if header.startswith("Bearer ") else None
        if not check_token(candidate, password):
            raise HTTPException(status_code=401, detail="missing or invalid curation password")

    router = APIRouter()

    @router.get("/curation/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(STATIC_DIR / "curation.html", media_type="text/html")

    @router.get("/curation/{asset}", include_in_schema=False)
    def asset(asset: str) -> FileResponse:
        if asset not in PAGE_ASSETS:
            raise HTTPException(status_code=404, detail="not found")
        return FileResponse(STATIC_DIR / asset, media_type=PAGE_ASSETS[asset])

    @router.get("/curation/fonts/{name}", include_in_schema=False)
    def font(name: str) -> FileResponse:
        # Only the .woff2 files that tokens.css names; the name is a bare file name.
        path = STATIC_DIR / "fonts" / name
        if not name.endswith(".woff2") or "/" in name or not path.is_file():
            raise HTTPException(status_code=404, detail="not found")
        return FileResponse(path, media_type="font/woff2")

    @router.get("/curation/api/items", response_model=CurationList, tags=["curation"],
                dependencies=[Depends(require_password)])
    def items() -> CurationList:
        """Every published quote, active or not, newest first."""
        return CurationList(items=[to_curation_item(i) for i in list_items()])

    @router.post("/curation/api/items/{item_id}/active", response_model=CurationItem, tags=["curation"],
                 dependencies=[Depends(require_password)])
    def change(item_id: str, body: ActiveChange) -> CurationItem:
        """Deactivate (`false`) or re-activate (`true`) one quote."""
        changed = set_active(item_id, body.active)
        if changed is None:
            raise HTTPException(status_code=404, detail="unknown item")
        return to_curation_item(changed)

    return router
