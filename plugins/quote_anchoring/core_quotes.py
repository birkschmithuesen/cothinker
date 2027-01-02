# CoThinker — plugins/quote_anchoring/core_quotes.py: closed-list quote selection (issue #73)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The model picks quotes from a CLOSED, numbered list of segments; it cannot
invent a source, because nothing invented has a number. Whatever it quotes is
then checked against the text of the segment its number points to
(`shared.text_match.is_verbatim`), and an entry that fails is dropped, never
repaired.

Ported from the previous long-format application's core-quote filter
(`kernzitate.waehle`: numbered closed input, per-entry verification, an upper
bound on the selection); the database and chat wiring around it stays behind.
"""
from __future__ import annotations

import json
from typing import Mapping, Sequence

from shared.text_match import is_verbatim

MAX_QUOTES = 10

SYSTEM = (
    "You select quotes from recorded interviews for one purpose. You are given a "
    "numbered list of segments and a focus. Choose the segments that carry the "
    "focus best. For each, give the segment's number, the quote and a short reason. "
    "The quote must be copied word for word from that one segment: contiguous, no "
    "omissions, no joining of separate parts, no paraphrase. Choose only from the "
    "list. Answer with JSON only: "
    '{"quotes": [{"number": 1, "quote": "...", "why": "..."}]}'
)


def build_user_text(focus: str, entries: Sequence[Mapping], language: str, limit: int) -> str:
    """`entries` are `{"number", "segment_id", "speaker", "text"}`."""
    return json.dumps({
        "language": language,
        "focus": focus,
        "max_quotes": limit,
        "segments": [{"number": e["number"], "speaker": e["speaker"], "text": e["text"]} for e in entries],
    }, ensure_ascii=False)


def parse_reply(raw: str) -> list[dict]:
    """The reply's quote entries, leniently: text around the JSON object is
    ignored, anything malformed yields no entry."""
    s = (raw or "").strip()
    start, end = s.find("{"), s.rfind("}")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(s[start:end + 1])
    except ValueError:
        return []
    rows = data.get("quotes") if isinstance(data, dict) else None
    out = []
    for row in rows if isinstance(rows, list) else ():
        if not isinstance(row, dict):
            continue
        number = row.get("number")
        if isinstance(number, bool) or not isinstance(number, int):
            continue
        out.append({"number": number, "quote": str(row.get("quote") or "").strip(),
                    "why": str(row.get("why") or "").strip()})
    return out


def select_quotes(llm, segments: Sequence[Mapping], focus: str, language: str,
                  limit: int = MAX_QUOTES) -> tuple[list[dict], dict]:
    """Asks `llm` once. `segments` are index segments (`id`, `speaker`, `text`).
    Returns (picks, dropped): each pick is `{"segment_id", "quote", "why"}` and
    verified; `dropped` counts the entries thrown away by reason
    (`unknown_number`, `empty_quote`, `not_verbatim`)."""
    entries = [{"number": n, "segment_id": seg["id"], "speaker": seg["speaker"], "text": seg["text"]}
               for n, seg in enumerate(segments, start=1)]
    by_number = {e["number"]: e for e in entries}
    dropped = {"unknown_number": 0, "empty_quote": 0, "not_verbatim": 0}
    picks = []
    if not entries:
        return picks, dropped
    for row in parse_reply(llm.complete(SYSTEM, build_user_text(focus, entries, language, limit))):
        entry = by_number.get(row["number"])
        if entry is None:
            dropped["unknown_number"] += 1
        elif not row["quote"]:
            dropped["empty_quote"] += 1
        elif not is_verbatim(row["quote"], entry["text"]):
            dropped["not_verbatim"] += 1
        else:
            picks.append({"segment_id": entry["segment_id"], "quote": row["quote"], "why": row["why"]})
    return picks[:limit], dropped
