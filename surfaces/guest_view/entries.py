# CoThinker — surfaces/guest_view/entries.py: released records -> page entries (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Reads only the `release:<nn>` intents (ADR 0034) and `phase:bar`. Same "public"
test as the previous results server: released, not withdrawn, a two-digit table
matching its own intent id, a well-formed prologue. Ordered by table number."""
from __future__ import annotations

import re
from typing import Mapping, Sequence

from shared.surface import ViewIntent

TABLE_RE = re.compile(r"^\d{2}$")


def served_name(table: str, version) -> str:
    return f"tisch-{table}-v{version}-titled.png"


def _poster(table: str, p: object) -> dict | None:
    if not isinstance(p, Mapping) or not isinstance(p.get("artefact"), str) or not p["artefact"]:
        return None
    w, h = p.get("w"), p.get("h")
    ok = lambda v: isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 8192
    title = p.get("title") if isinstance(p.get("title"), str) and p.get("title") else None
    return {"title": title, "titled": True, "version": p.get("version"),
            "served": served_name(table, p.get("version")),
            "width": w if ok(w) else None, "height": h if ok(h) else None}


def _valid_prologue(p: object) -> bool:
    """The previous results server's "well-formed" test (same rule as the release
    block; a surface may not import blocks.*): narration and ending are strings,
    `lines` a list of objects each with a string `role` and `text`."""
    if not isinstance(p, Mapping):
        return False
    if not isinstance(p.get("narration"), str) or not isinstance(p.get("ending"), str):
        return False
    lines = p.get("lines")
    return isinstance(lines, list) and all(
        isinstance(ln, Mapping) and isinstance(ln.get("role"), str) and isinstance(ln.get("text"), str)
        for ln in lines)


def entries(intents: Sequence[ViewIntent]) -> list[dict]:
    latest: dict[str, Mapping] = {}
    for i in intents:
        if i.block != "release" or i.kind != "artefact" or not i.id.startswith("release:"):
            continue
        r = i.payload.get("released") if isinstance(i.payload, Mapping) else None
        if isinstance(r, Mapping) and r.get("table") == i.id[len("release:"):]:
            latest[r["table"]] = r
    out = []
    for nn in sorted(latest):
        r = latest[nn]
        p = r.get("prologue")
        if r.get("withdrawn_at") is not None or not TABLE_RE.match(nn) or not _valid_prologue(p):
            continue
        out.append({"table": nn, "version": r.get("version"), "language": r.get("language"),
                    "narration": p.get("narration", ""), "lines": list(p.get("lines") or []),
                    "ending": p.get("ending", ""), "poster": _poster(nn, r.get("poster")),
                    "graph": r.get("graph") or {"terms": [], "themes": [], "persons": []}})
    return out


def phase_reached(intents: Sequence[ViewIntent], from_id: str) -> bool:
    bar = next((i.payload for i in intents if i.id == "phase:bar"), None)
    if not isinstance(bar, Mapping):
        return False
    ids = [p.get("id") for p in bar.get("phases") or [] if isinstance(p, Mapping)]
    cur = bar.get("current")
    return cur in ids and from_id in ids and ids.index(cur) >= ids.index(from_id)
