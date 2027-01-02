# CoThinker — interview-questions: own-question extraction sweep (prompt x context x trigger)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The rolling extraction sweep: which checkpoints of a turn's growing
transcript get called, in which context form and trigger, and what the
model returns. Ported from the archive's `workshop/own_question_sweep.py`
(plan task E.3.12).

A "checkpoint" is one snapshot of a turn's transcript so far, with its own
elapsed time since the turn started (`{"transcript_so_far", "elapsed_s"}`);
building that list from live `utterance` events is the block's own job
(`own_question.py`), not this module's.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Sequence

from plugins.interview_questions._llm import call_json

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
PROMPT_V1 = (PROMPTS_DIR / "own_question_sweep_v1.en.md").read_text(encoding="utf-8")
PROMPT_V2 = (PROMPTS_DIR / "own_question_sweep_v2.en.md").read_text(encoding="utf-8")
PROMPT_V3 = (PROMPTS_DIR / "own_question_sweep_v3.en.md").read_text(encoding="utf-8")
PROMPTS: Dict[str, str] = {"v1": PROMPT_V1, "v2": PROMPT_V2, "v3": PROMPT_V3}

CONTEXT_FORMS = ("rolling", "window15")
TRIGGERS = ("each_final", "end_of_utterance")
DEFAULT_WINDOW_S = 15.0
DEFAULT_CONFIDENCE_THRESHOLD = 0.7

EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "asked": {"type": "boolean"},
        "question": {"type": "string"},
        "confidence": {"type": "number"},
    },
    "required": ["asked", "question", "confidence"],
    "additionalProperties": False,
}


def pool_for_context(checkpoints: Sequence[dict], context_form: str,
                     window_s: float = DEFAULT_WINDOW_S) -> List[dict]:
    """The sub-list of `checkpoints` a given context form is even allowed
    to look at -- "rolling" is unrestricted, "window15" drops anything the
    turn only revealed after `window_s`."""
    if context_form == "rolling":
        return list(checkpoints)
    if context_form == "window15":
        return [cp for cp in checkpoints if cp["elapsed_s"] <= window_s]
    raise ValueError(f"unknown context form {context_form!r}")


def checkpoints_to_call(checkpoints: Sequence[dict], context_form: str, trigger: str,
                        window_s: float = DEFAULT_WINDOW_S) -> List[dict]:
    """The ordered checkpoints `run_extraction` should actually call the
    model on for one (context_form, trigger) combination. "each_final"
    hands back the whole pool (the caller stops early at the first
    confident hit); "end_of_utterance" hands back only the pool's last
    entry, i.e. exactly one call, at whatever point the context form's
    own restriction allows."""
    pool = pool_for_context(checkpoints, context_form, window_s)
    if not pool:
        return []
    if trigger == "end_of_utterance":
        return [pool[-1]]
    if trigger == "each_final":
        return pool
    raise ValueError(f"unknown trigger {trigger!r}")


def build_user(transcript_so_far: str, prompt_key: str, questions_shown: Sequence[str]) -> str:
    """v1/v2 take the bare transcript. v3 additionally lists the round's
    shown candidate cards as negative/positive context -- with no
    candidates to show, v3 degrades to the same bare transcript the other
    two variants always get."""
    if prompt_key == "v3" and questions_shown:
        candidates = "\n".join(f"- {q}" for q in questions_shown)
        return f"Available questions this round:\n{candidates}\n\nTranscript:\n{transcript_so_far}"
    return transcript_so_far


class _UsageCapturingClient:
    """Wraps any `.chat()`-shaped client so the token usage on its
    `ChatReply` -- a field `call_json`'s own (obj, latency_s, outcome)
    contract has no room for -- survives long enough for `run_extraction`
    to read it back."""

    def __init__(self, inner) -> None:
        self.inner = inner
        self.last_usage: dict = {}

    def chat(self, *a, **kw):
        reply = self.inner.chat(*a, **kw)
        self.last_usage = dict(getattr(reply, "usage", None) or {})
        return reply


def _add_usage(total: dict, usage) -> None:
    for k, v in (usage or {}).items():
        if isinstance(v, (int, float)):
            total[k] = total.get(k, 0) + v


def run_extraction(client, model_id: str, prompt_key: str, checkpoints: Sequence[dict],
                   questions_shown: Sequence[str], *,
                   confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD) -> dict:
    """Calls the model at each of `checkpoints` in order, stopping at the
    first confident hit. `usage` sums every call made this turn, hit or
    not -- a miss still costs tokens."""
    wrapped = _UsageCapturingClient(client)
    prompt_text = PROMPTS[prompt_key]
    calls_made = 0
    usage_total: dict = {}
    for cp in checkpoints:
        calls_made += 1
        user = build_user(cp["transcript_so_far"], prompt_key, questions_shown)
        parsed, latency_s, outcome = call_json(wrapped, model_id, prompt_text, user, EXTRACT_SCHEMA, "extract")
        _add_usage(usage_total, wrapped.last_usage)
        if parsed and parsed.get("asked") and parsed.get("confidence", 0.0) >= confidence_threshold:
            return {"extracted": parsed.get("question") or None, "confidence": parsed.get("confidence"),
                   "hit_elapsed_s": cp["elapsed_s"], "hit_latency_s": latency_s, "calls_made": calls_made,
                   "outcome": outcome, "usage": usage_total}
    return {"extracted": None, "confidence": None, "hit_elapsed_s": None, "hit_latency_s": None,
           "calls_made": calls_made, "outcome": "no_confident_hit" if checkpoints else "no_checkpoints",
           "usage": usage_total}
