# CoThinker — interview-questions: own-question sweep 2 (prompt x context grid)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The second sweep: one (prompt, context) cell on one turn, replying with
`canonicalize()`'s own card/own/none shape rather than sweep 1's bare
"asked"/"question". Ported from the archive's
`workshop/own_question_sweep2.py` (plan task E.3.12).

Contexts: "rolling" calls after every checkpoint and stops at the first
non-none prediction; "turn_done"/"turn_done_cards" hand in exactly one
call, at the turn's last checkpoint. The cards reach the MODEL only where
`cards_in_context` says so, but `canonicalize` always maps with them.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from plugins.interview_questions._llm import call_json
from plugins.interview_questions.own_question_match import CONFIDENCE_THRESHOLD, Prediction, canonicalize

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
PROMPT_KEYS = ("conservative", "numbered", "negative")
CONTEXTS = ("rolling", "turn_done", "turn_done_cards")
CELLS: List[Tuple[str, str]] = [(p, c) for p in PROMPT_KEYS for c in CONTEXTS
                                if not (p == "numbered" and c == "turn_done")]
PROMPTS: Dict[str, str] = {k: (PROMPTS_DIR / f"own_question_s4e_{k}.en.md").read_text(encoding="utf-8")
                           for k in PROMPT_KEYS}
SCHEMA = {
    "type": "object",
    "properties": {"choice": {"type": "string"}, "question": {"type": "string"},
                   "confidence": {"type": "number"}},
    "required": ["choice", "question", "confidence"],
    "additionalProperties": False,
}


def cards_in_context(prompt_key: str, context: str) -> bool:
    return prompt_key == "numbered" or context == "turn_done_cards"


def build_user(transcript: str, cards: Sequence[str]) -> str:
    if not cards:
        return f"(No cards listed for this turn.)\n\nTranscript:\n{transcript}"
    listed = "\n".join(f"{i}. {c}" for i, c in enumerate(cards, 1))
    return f"Cards shown to the asker:\n{listed}\n\nTranscript:\n{transcript}"


class _UsageCapturingClient:
    def __init__(self, inner) -> None:
        self.inner = inner
        self.last_usage: dict = {}

    def chat(self, *a, **kw):
        reply = self.inner.chat(*a, **kw)
        self.last_usage = dict(getattr(reply, "usage", None) or {})
        return reply


def run_turn(client, model_id: str, prompt_key: str, context: str, cards: Sequence[str],
            calls: Sequence[dict], *, confidence_threshold: float = CONFIDENCE_THRESHOLD) -> dict:
    wrapped = _UsageCapturingClient(client)
    shown = list(cards) if cards_in_context(prompt_key, context) else []
    usage: dict = {}
    made = malformed = errors = 0
    for cp in calls:
        made += 1
        wrapped.last_usage = {}               # a failed call must not re-add the previous usage
        parsed, latency_s, outcome = call_json(wrapped, model_id, PROMPTS[prompt_key], build_user(cp["text"], shown),
                                               SCHEMA, "own_question")
        for k, v in wrapped.last_usage.items():
            if isinstance(v, (int, float)):
                usage[k] = usage.get(k, 0) + v
        pred = canonicalize(parsed, cards, confidence_threshold=confidence_threshold)
        if outcome == "error":                # transport/API failure, not a malformed reply
            errors += 1
        else:
            malformed += int(pred.malformed)
        if pred.kind != "none":
            return {"prediction": pred, "display_ms": cp["t_wall"] + (latency_s or 0.0) * 1000.0,
                    "calls_made": made, "malformed": malformed, "errors": errors, "usage": usage}
    return {"prediction": Prediction("none"), "display_ms": None, "calls_made": made,
            "malformed": malformed, "errors": errors, "usage": usage}
