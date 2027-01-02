# CoThinker — plugins/research/questions.py: research question proposal (issue #81)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Proposes up to `MAX_ANFRAGEN` research questions. The model is shown only
the piece's frame and its interview topics -- `build_user_text` is the one
place the prompt is assembled, and it has no transcript text or name to
leak, because none is ever passed to it."""
from __future__ import annotations

import json
from typing import Mapping, Sequence

MAX_ANFRAGEN = 3

SYSTEM = (
    "You propose research questions for a documentary piece. You are given only "
    "the piece's frame (place, time) and its interview topics -- never any "
    "transcript text and never a name. Propose short, concrete questions that a "
    "web search could help answer, each one sharpening the frame or one of the "
    "topics. Answer with JSON only: "
    '{"questions": ["...", "..."]}'
)


def build_user_text(frame: Mapping, topics: Sequence[str], language: str) -> str:
    return json.dumps({
        "language": language,
        "frame": dict(frame or {}),
        "topics": [str(t) for t in (topics or [])],
    }, ensure_ascii=False)


def parse_reply(raw: str) -> list[str]:
    """The reply's question strings, leniently: text around the JSON object
    is ignored, anything malformed yields no question."""
    s = (raw or "").strip()
    start, end = s.find("{"), s.rfind("}")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(s[start:end + 1])
    except ValueError:
        return []
    rows = data.get("questions") if isinstance(data, dict) else None
    return [row.strip() for row in (rows if isinstance(rows, list) else ())
            if isinstance(row, str) and row.strip()]


def propose(llm, frame: Mapping, topics: Sequence[str], language: str,
           limit: int = MAX_ANFRAGEN) -> list[str]:
    """Asks `llm` once, from `frame` and `topics` only. At most `limit`
    questions."""
    reply = llm.complete(SYSTEM, build_user_text(frame, topics, language))
    return parse_reply(reply)[:limit]
