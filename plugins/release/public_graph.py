# CoThinker — plugins/release/public_graph.py: the public thought-map graph of a release
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`public_graph(raw)`: the terms one table collected and the themes it grouped them
into, filtered for a public page (issue #381, ADR 0034). Port of the data part of
the previous implementation's results graph: labels cleaned and capped, a label
holding a seat placeholder dropped, deduplicated by casefold, at most 60 terms,
seats only as anonymous `P1`..`P5`. `raw` is `{"words": <capture-terms confirmed
list>, "themes": <graph:wall-themes payload or None>}`. Not an import of
`plugins/graph/results.py`: a block never imports another block."""
from __future__ import annotations

import hashlib
import re
from typing import Mapping

PLACEHOLDER_RE = re.compile(r"\bP\d+\b")
SEAT_RE = re.compile(r"^P([1-5])$")
MAX_TERMS = 60
MAX_LABEL = 48


def _label(x: object) -> str | None:
    if not isinstance(x, str):
        return None
    s = " ".join(x.split())
    if not s or PLACEHOLDER_RE.search(s):
        return None
    return s[:MAX_LABEL]


def _term_id(label: str) -> str:
    return "t:" + hashlib.sha1(label.casefold().encode()).hexdigest()[:10]


def _seats(raw: object) -> list[str]:
    items = raw if isinstance(raw, list) else []
    return sorted({p for p in items if isinstance(p, str) and SEAT_RE.match(p)},
                  key=lambda p: int(p[1:]))


def public_graph(raw: Mapping | None) -> dict:
    raw = raw if isinstance(raw, Mapping) else {}
    words = raw.get("words") if isinstance(raw.get("words"), list) else []
    terms: list[dict] = []
    seen: set[str] = set()
    for w in words:
        if not isinstance(w, Mapping):
            continue
        label = _label(w.get("word"))
        if label is None or label.casefold() in seen:
            continue
        seen.add(label.casefold())
        mentions = w.get("mentions")
        weight = mentions if isinstance(mentions, int) and not isinstance(mentions, bool) and mentions > 0 else 1
        terms.append({"id": _term_id(label), "label": label, "weight": weight,
                      "persons": _seats(w.get("persons"))})
        if len(terms) >= MAX_TERMS:
            break
    by_key = {t["id"]: t["id"] for t in terms}
    by_key.update({t["label"].casefold(): t["id"] for t in terms})
    payload = raw.get("themes") if isinstance(raw.get("themes"), Mapping) else {}
    themes: list[dict] = []
    for i, th in enumerate(payload.get("themes") if isinstance(payload.get("themes"), list) else []):
        if not isinstance(th, Mapping):
            continue
        name = _label(th.get("name"))
        if name is None:
            continue
        ids: list[str] = []
        for m in th.get("term_ids") if isinstance(th.get("term_ids"), list) else []:
            tid = by_key.get(m) if isinstance(m, str) else None
            tid = tid or (by_key.get(m.strip().casefold()) if isinstance(m, str) else None)
            if tid is not None and tid not in ids:
                ids.append(tid)
        themes.append({"id": f"th{i}", "name": name, "term_ids": ids})
    persons = sorted({p for t in terms for p in t["persons"]}, key=lambda p: int(p[1:]))
    return {"terms": terms, "themes": themes, "persons": persons}
