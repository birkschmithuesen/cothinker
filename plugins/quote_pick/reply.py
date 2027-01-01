# CoThinker — plugins/quote_pick/reply.py: prompt in, candidates out
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The model's side of the quote pick: the prompt it gets and the reply shape
it must give. The criteria are configuration (template default, instance
override), never code; this module only formats them."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

PROMPTS = Path(__file__).resolve().parent / "prompts"

REPLY_SCHEMA = {
    "type": "object",
    "properties": {"candidates": {"type": "array", "items": {
        "type": "object",
        "properties": {"text": {"type": "string"},
                       "relevance": {"type": "integer", "minimum": 1, "maximum": 5}},
        "required": ["text", "relevance"],
        "additionalProperties": False}}},
    "required": ["candidates"],
    "additionalProperties": False,
}


def parse_reply(raw: str) -> list[tuple[str, int]]:
    data = json.loads(raw)
    candidates = data.get("candidates") if isinstance(data, dict) else None
    if not isinstance(candidates, list):
        raise ValueError("reply carries no candidates list")
    out: list[tuple[str, int]] = []
    for c in candidates:
        rel = c.get("relevance") if isinstance(c, dict) else None
        if isinstance(c, dict) and isinstance(c.get("text"), str) and isinstance(rel, int) \
                and not isinstance(rel, bool):
            out.append((c["text"], max(1, min(5, rel))))
    return out


def system_prompt(language: str, criteria: Sequence[str], *, min_words: int, max_words: int) -> str:
    path = PROMPTS / f"pick.{language}.md"
    if not path.is_file():
        path = PROMPTS / "pick.en.md"
    return path.read_text(encoding="utf-8").format(
        criteria="\n".join(f"- {c}" for c in criteria), min_words=min_words, max_words=max_words)


def user_prompt(question: str, transcript: str) -> str:
    return json.dumps({"question": question, "transcript": transcript}, ensure_ascii=False)
