# CoThinker — plugins/release/logic.py: the released/withdrawn result shape
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`build_release`, `build_withdrawal`, `state_of` (issue #102, #381): the pure
shape of a published result, record v2 (ADR 0034). A released object carries
`released_at` (int ms), `withdrawn_at` (null until withdrawn), `version`, `table`
(e.g. `"01"`), `language`, `quote`, the structured `prologue` (`narration`,
`lines` of `role`/`text`/`verbatim`, `ending`), the table's `poster` and the
public `graph`. An accept with a malformed prologue or table publishes nothing
(None). A withdrawal sets `withdrawn_at` and nulls `quote`, `prologue` and `graph`,
keeping the rest so the record still identifies its table.
`build_item`/`with_active` build the general shape, a published item with an
active flag (issue #380, quote-wall ADR); the per-table shape above stays as it is.
"""
from __future__ import annotations

import re
from typing import Mapping, Optional

from .public_graph import public_graph

TABLE_RE = re.compile(r"^\d{2}$")
LANG_RE = re.compile(r"^[A-Za-z]{2,3}$")
POSTER_KEYS = ("artefact", "title", "w", "h", "version")  # the record's poster, ADR 0034


def _valid_prologue(p: object) -> bool:
    """The previous results server's "well-formed" test: narration and ending are
    strings, `lines` a list of objects each with a string `role` and `text`."""
    if not isinstance(p, Mapping):
        return False
    if not isinstance(p.get("narration"), str) or not isinstance(p.get("ending"), str):
        return False
    lines = p.get("lines")
    return isinstance(lines, list) and all(
        isinstance(ln, Mapping) and isinstance(ln.get("role"), str) and isinstance(ln.get("text"), str)
        for ln in lines)


def _public_prologue(p: Mapping) -> dict:
    return {"narration": p["narration"],
            "lines": [{"role": ln["role"], "text": ln["text"],
                       "verbatim": ln["verbatim"] if isinstance(ln.get("verbatim"), list) else []}
                      for ln in p["lines"]],
            "ending": p["ending"]}


def build_release(*, version, quote, prologue, table, poster, at_ms: int,
                  language: Optional[str] = None, graph: Optional[Mapping] = None) -> Optional[dict]:
    """The public snapshot of one table (ADR 0034), or None when it must not be published."""
    if not isinstance(table, str) or not TABLE_RE.match(table) or not _valid_prologue(prologue):
        return None
    return {"released_at": at_ms, "withdrawn_at": None, "version": version, "table": table,
            "language": language if isinstance(language, str) and LANG_RE.match(language) else None,
            "quote": quote, "prologue": _public_prologue(prologue),
            "poster": ({k: poster[k] for k in POSTER_KEYS if k in poster}
                       if isinstance(poster, Mapping) else None),
            "graph": public_graph(graph)}


def build_withdrawal(released: dict, at_ms: int) -> dict:
    return {**released, "withdrawn_at": at_ms, "quote": None, "prologue": None, "graph": None}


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
