# CoThinker — plugins/quote_station/flow.py: pure rules of the station flow (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Crew names (design spec Q24), contribution ids (S§4.9), question config."""
from __future__ import annotations

import unicodedata
from typing import Mapping, Sequence

PHASES = ("choose", "name", "speak", "poster", "done")
CREW_MAX_CHARS = 24


def crew_name(text: str, max_chars: int) -> str:
    """The trimmed crew name, or ValueError with the reason token."""
    name = (text or "").strip()
    if not name:
        raise ValueError("empty")
    if any(unicodedata.category(ch).startswith("C") for ch in name):
        raise ValueError("control_character")
    if len(name) > max_chars:
        raise ValueError("too_long")
    return name


def contribution_id(clock_s: float, n: int) -> str:
    return f"c-{int(clock_s * 1000)}-{n}"


def check_questions(questions: Sequence[Mapping]) -> list[dict]:
    if not isinstance(questions, (list, tuple)) or not questions:
        raise ValueError("at least one question is needed")
    out, seen = [], set()
    for q in questions:
        qid, text = (q or {}).get("id"), (q or {}).get("text")
        if not isinstance(qid, str) or not qid.strip() or not isinstance(text, str) or not text.strip():
            raise ValueError("every question needs a non-empty `id` and `text`")
        if qid in seen:
            raise ValueError(f"duplicate question id {qid!r}")
        seen.add(qid)
        out.append({"id": qid, "text": text.strip()})
    return out
