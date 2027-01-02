# CoThinker — plugins/condense/feedback.py: feedback points from a transcript
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The one-day format's "feedback" mode: a short list of feedback points out
of a table's feedback-round transcript rows.

Ported from the one-day format's own feedback-points module: the
deterministic "rules" backend only (sentence split, filler/short-sentence
drop, normalised-text dedupe, cap at `max_points`) -- no model, no network.
The optional "model" backend (one extraction call through an LLM) is not
ported: the rules backend already meets this card's scope, and a
deterministic fallback is strictly safer.
"""
from __future__ import annotations

import re
from typing import Dict, List, Mapping, Sequence

SENTENCE_SPLIT = re.compile(r"[.!?]+")
TEXT_MAX_CHARS = 80
FILLER_MIN_WORDS = 4


def _cut(text: str, limit: int) -> str:
    """Truncate to `limit` chars at a word boundary."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[:limit + 1]
    cut = head.rfind(" ")
    return head[:cut] if cut > 0 else text[:limit]


def _sentences(text: str) -> List[str]:
    return [s.strip() for s in SENTENCE_SPLIT.split(text or "") if s.strip()]


def _normalize(sentence: str) -> str:
    return " ".join(sentence.split()).lower().rstrip(" .,!?;:-–—\"'")


def extract_points(rows: Sequence[Mapping], *, max_points: int = 8) -> List[Dict[str, object]]:
    """Each `row` is `{"text": str, "person": str | None}`. Returns up to
    `max_points` `{"text": str (<= 80 chars), "person": str | None}`:
    sentence split, filler/short-sentence drop, normalised-text dedupe."""
    seen = set()
    out: List[Dict[str, object]] = []
    for row in rows:
        person = row.get("person")
        for sentence in _sentences(row.get("text") or ""):
            if len(sentence.split()) < FILLER_MIN_WORDS:
                continue                              # filler: too short to be a point
            norm = _normalize(sentence)
            if norm in seen:
                continue                              # near-identical sentence already kept
            seen.add(norm)
            out.append({"text": _cut(sentence, TEXT_MAX_CHARS), "person": person})
            if len(out) >= max_points:
                return out
    return out
