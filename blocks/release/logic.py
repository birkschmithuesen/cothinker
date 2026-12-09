# CoThinker — blocks/release/logic.py: the released/withdrawn result shape
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`build_release`, `build_withdrawal`, `state_of` (issue #102, issue #111
follow-up): the pure shape of a published result, ported from the
archive's `workshop/release.py`. A released object carries `released_at`
(int ms), `withdrawn_at` (null until withdrawn), `version`, `quote` and
`prologue`, plus the table it belongs to (`table`, e.g. `"01"`) and that
table's poster (`poster`, the dict shape `blocks.poster` emits: at least
`artefact` and `title`); a withdrawal sets `withdrawn_at` and nulls
`quote`/`prologue`, keeping the rest (including `table`/`poster`, so the
withdrawn record still identifies which table it was).
`build_item`/`with_active` build the general shape, a published item with an
active flag (issue #380, ADR 0034); the per-table shape above stays as it is.
"""
from __future__ import annotations

from typing import Mapping, Optional


def build_release(*, version: str, quote: str, prologue: str, table: str,
                   poster: Mapping, at_ms: int) -> dict:
    return {"released_at": at_ms, "withdrawn_at": None,
            "version": version, "quote": quote, "prologue": prologue,
            "table": table, "poster": poster}


def build_withdrawal(released: dict, at_ms: int) -> dict:
    return {**released, "withdrawn_at": at_ms, "quote": None, "prologue": None}


def state_of(released: Optional[Mapping]) -> str:
    """`none`, `released` or `withdrawn` -- for a per-table record (by
    `withdrawn_at`) and for a published item (by `active`, ADR 0034)."""
    if released is None:
        return "none"
    if "active" in released:
        return "released" if released["active"] else "withdrawn"
    return "withdrawn" if released.get("withdrawn_at") is not None else "released"


def build_item(*, item_id: str, kind: str, payload: Mapping, at_ms: int) -> dict:
    """A published item (ADR 0034): live at once (post-moderation)."""
    return {"id": item_id, "kind": kind, "active": True, "published_at": at_ms,
            "changed_at": at_ms, "payload": dict(payload)}


def with_active(item: Mapping, active: bool, at_ms: int) -> dict:
    return {**item, "active": bool(active), "changed_at": at_ms}
