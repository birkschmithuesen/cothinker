# CoThinker — interview-questions: own-question card phrasing
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Phrases the question an asker put to the answerer in their own words,
once they tapped "ask my own question" instead of reading a printed card.
Ported from the archive's `workshop/own_question.py` (plan task E.3.12);
the table/lane wiring (`OwnQuestionHook`, a
`gateway.lanes.TaskSlot` per table) is the block's own job
(`plugins/interview_questions/__init__.py`), not this module's -- this
module only holds the deterministic part: one model call plus the
code-only quote check that rejects an invented question before it ever
reaches a phone.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

from plugins.interview_questions._llm import call_json
from plugins.interview_questions.own_question_match import same_question

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "own_question_own.en.md"
OWN_QUESTION_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")

# One field, nullable: "no question (yet)" is a valid answer, not a format failure.
OWN_QUESTION_SCHEMA = {"type": "object",
                      "properties": {"question": {"type": ["string", "null"]}},
                      "required": ["question"],
                      "additionalProperties": False}

DEFAULT_OWN_QUESTION_MODEL = "claude-opus-5-5"
DEFAULT_OWN_QUESTION_MAX_TOKENS = 4000
DEFAULT_OWN_QUESTION_EFFORT = "low"
DEFAULT_OWN_QUESTION_INTERVAL_S = 3.0   # how often a round may re-ask while the turn runs
DEFAULT_OWN_QUESTION_DEADLINE_S = 20.0  # unresolved this long after the tap -> no question shown


def build_user(transcript: str, cards: Sequence[str]) -> str:
    """`cards` are negative context only: the model is never asked to pick one."""
    if not cards:
        return f"(No cards listed for this turn.)\n\nTranscript:\n{transcript}"
    listed = "\n".join(f"{i}. {c}" for i, c in enumerate(cards, 1))
    return f"Cards shown to the asker:\n{listed}\n\nTranscript:\n{transcript}"


def quote_check(question: Optional[str], transcript: str) -> bool:
    """Code-only (no LLM) guard: `question` must be supported by
    `transcript`. An empty/None question never passes."""
    if not question:
        return False
    return same_question(question, transcript)


def call_own_question(client, model_id: str, transcript: str, cards: Sequence[str], *,
                      system: str = OWN_QUESTION_PROMPT, max_tokens: int = DEFAULT_OWN_QUESTION_MAX_TOKENS,
                      effort: Optional[str] = DEFAULT_OWN_QUESTION_EFFORT) -> tuple:
    """(question or None, latency_s or None, outcome) -- "ok"/"format"/"error"."""
    user = build_user(transcript, cards)
    obj, latency_s, outcome = call_json(client, model_id, system, user, OWN_QUESTION_SCHEMA,
                                        "eigene_frage", max_tokens=max_tokens, effort=effort)
    if outcome != "ok":
        return None, latency_s, outcome
    question = obj.get("question")
    if question is not None and not isinstance(question, str):
        return None, latency_s, "format"
    if isinstance(question, str):
        question = question.strip() or None
    return question, latency_s, "ok"


def own_question_card(client, model_id: str, transcript: str, cards: Sequence[str], **kwargs) -> Optional[str]:
    """The phrased question if the model answered AND it passes the quote
    check, else None -- the one call-site this module's callers need."""
    question, _latency_s, outcome = call_own_question(client, model_id, transcript, cards, **kwargs)
    if outcome == "ok" and quote_check(question, transcript):
        return question
    return None
