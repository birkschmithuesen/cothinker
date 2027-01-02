# CoThinker — plugins/setting_round/answer.py: one slot's model answer
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Builds the model prompt for one closed slot and parses its reply into a
`round.AnswerResult`. Pure: no network, no retry, no thread — the block
(`plugins/setting_round/__init__.py`) submits the prompt through `ctx.agent`
(`shared/lane_port.py`) and hands this module only the reply text.

Nothing of the group's talk reaches the model except `slot_text` (what was
said during the closed slot's own window) and `context` (a condensed
summary of the discussion so far, supplied by another block's
`block_output` — this module and the block around it never read a raw
transcript).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Tuple

from .round import AnswerResult, trim

SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": ["string", "null"]},
        "revise": {"type": "array", "items": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "answer": {"type": "string"}},
            "required": ["id", "answer"], "additionalProperties": False}},
    },
    "required": ["answer", "revise"],
    "additionalProperties": False,
}

_PROMPT_PATH = Path(__file__).parent / "prompts" / "answer_system.md"


def system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def build_user_message(qid: str, question_text: str, overview: List[dict],
                       slot_text: str, context: str) -> str:
    lines = [f"Current question: {qid}: {question_text}", "", "Status of all questions:"]
    for q in overview:
        lines.append(f"- {q['id']}: {q['text']} -> {q['answer'] or 'open'}")
    lines += ["", "What the group said during this slot:",
             slot_text or "(no speech recognized)",
             "", "Context of the discussion before (for understanding references only):",
             context or "(no context)"]
    return "\n".join(lines)


def _extract_json(text: str) -> object:
    """A model reply is usually bare JSON; strip a surrounding ```/```json
    fence if the model added one anyway."""
    body = text.strip()
    if body.startswith("```"):
        body = body.strip("`")
        if body.lower().startswith("json"):
            body = body[4:]
    return json.loads(body)


def parse_reply(text: str, *, answer_max_chars: int) -> AnswerResult:
    """Any failure or malformed reply: `AnswerResult(ok=False)` (the block
    then logs the question as `open_reason: model_failed`)."""
    try:
        obj = _extract_json(text)
        if not isinstance(obj, dict):
            raise ValueError("reply is not a JSON object")
        answer = obj.get("answer")
        if answer is not None and not isinstance(answer, str):
            raise ValueError("answer is not a string or null")
        revise_raw = obj.get("revise")
        if not isinstance(revise_raw, list):
            raise ValueError("revise is not a list")
        revise: List[Tuple[str, str]] = []
        for r in revise_raw:
            if not (isinstance(r, dict) and isinstance(r.get("id"), str)
                    and isinstance(r.get("answer"), str)):
                raise ValueError("a revise entry is malformed")
            revise.append((r["id"], r["answer"]))
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return AnswerResult(ok=False)
    trimmed_answer = trim(answer, answer_max_chars) if answer else None
    trimmed_revise = tuple((rid, trim(ra, answer_max_chars)) for rid, ra in revise if ra)
    return AnswerResult(ok=True, answer=trimmed_answer, revise=trimmed_revise)
