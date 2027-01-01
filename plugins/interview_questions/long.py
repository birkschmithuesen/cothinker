# CoThinker — interview-questions: long-format question logic
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Long-format question logic (plan task E.2.14): suggesting questions per
discussion term, evaluating a final question set (own vs. suggested), and
building the interview guide text.

Ported from the archive's `fragen_ki.py` (per-term question count, the
isolated suggestion call), `fragen_auswertung.py` (`aus_daten`, the
own/ai count) and `leitfaden.py` (`aus_feldern`/`bausteine`, the guide
text). The soft-question/"Kern" line (`fragen_weich`) is not ported: the
archive's last recorded instance state has that check off
(`[fragen_weich] aktiv = false`), so there is nothing active to port, and
porting it unused and untested would be out of this card's acceptance.

`suggest_questions_for_terms` calls the model with a user text built from
ONLY the terms and the per-term count (`build_suggestion_user`) -- no own
question of the group's ever goes into that call, the same structural
isolation the archive's `_nutzertext` relies on (context isolation by
code, not by prompt).
"""
from __future__ import annotations

from pathlib import Path
from typing import Mapping, Optional, Sequence

from plugins.interview_questions._llm import call_json

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "suggest_questions.en.md"
SUGGEST_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")

SUGGEST_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["questions"],
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["term", "question"],
                "properties": {
                    "term": {"type": "string"},
                    "question": {"type": "string"},
                },
            },
        },
    },
}

DEFAULT_SUGGEST_MODEL = "claude-opus-5-5"
DEFAULT_SUGGEST_MAX_TOKENS = 4000
DEFAULT_SUGGEST_EFFORT = "low"
DEFAULT_OWN_MINIMUM = 5   # the archive's last instance state: [fragen] eigene_min = 5

#: Ported from `fragen_ki.fragen_je_begriff`: a target for the GESAMTZAHL
#: of suggested questions, spread over however many terms there are -- one
#: term gets more, many terms get less each.
TOTAL_TARGET = 12
MIN_PER_TERM = 2
MAX_PER_TERM = 8


def questions_per_term(n_terms: int) -> int:
    """How many questions to suggest for each of `n_terms` terms."""
    if n_terms <= 0:
        return 0
    n = round(TOTAL_TARGET / n_terms)
    return max(MIN_PER_TERM, min(MAX_PER_TERM, n))


def build_suggestion_user(terms: Sequence[str], per_term: int) -> str:
    """The isolated user text: ONLY the terms and the per-term count."""
    listed = "\n".join(f"- {t}" for t in terms)
    return f"Terms:\n{listed}\n\nQuestions per term: {per_term}"


def call_suggest_questions(client, model_id: str, terms: Sequence[str], per_term: Optional[int] = None, *,
                           system: str = SUGGEST_PROMPT, max_tokens: int = DEFAULT_SUGGEST_MAX_TOKENS,
                           effort: Optional[str] = DEFAULT_SUGGEST_EFFORT) -> tuple:
    """(suggested [{"term", "question"}, ...], latency_s or None, outcome)."""
    n = per_term if per_term is not None else questions_per_term(len(terms))
    user = build_suggestion_user(terms, n)
    obj, latency_s, outcome = call_json(client, model_id, system, user, SUGGEST_SCHEMA,
                                        "suggest_questions", max_tokens=max_tokens, effort=effort)
    if outcome != "ok":
        return [], latency_s, outcome
    raw_items = obj.get("questions")
    if not isinstance(raw_items, list):
        return [], latency_s, "format"
    items = []
    for item in raw_items:
        if not isinstance(item, Mapping):
            continue
        term, question = item.get("term"), item.get("question")
        if isinstance(term, str) and isinstance(question, str) and term.strip() and question.strip():
            items.append({"term": term.strip(), "question": question.strip()})
    return items, latency_s, "ok"


def suggest_questions_for_terms(client, model_id: str, terms: Sequence[str],
                                per_term: Optional[int] = None, **kwargs) -> list:
    """The suggested `{"term", "question"}` pairs, or `[]` on any failure
    (bad call, bad format, or an answer with nothing usable in it) -- the
    one call-site this module's callers need (same shape as
    `own_question.own_question_card`)."""
    items, _latency_s, outcome = call_suggest_questions(client, model_id, terms, per_term, **kwargs)
    return items if outcome == "ok" else []


def enough_own_questions(own_count: int, minimum: int) -> bool:
    """Ported from the archive's `_genug_eigene` (`knoepfe/fragen.py`): a
    configured minimum of 0 or less always passes -- unconfigured, nothing
    changes from before `own_minimum` existed."""
    if minimum <= 0:
        return True
    return own_count >= minimum


def evaluate_questions(questions: Sequence[Mapping]) -> dict:
    """Ported from the archive's `fragen_auswertung.aus_daten`: how many of
    the final questions are `own` vs. `ai`, in total and per term.

    A question whose `origin` is neither `"own"` nor `"ai"` counts
    nowhere -- the archive's "the A/B comparison did not run for this
    question" case, not a third category. A counting question with no
    `term` goes into `total` only, not into any `by_term` entry (the
    archive's rule for a line without a recognisable term prefix)."""
    total = {"own": 0, "ai": 0}
    by_term: dict[str, dict[str, int]] = {}
    for q in questions:
        origin = q.get("origin")
        if origin not in ("own", "ai"):
            continue
        total[origin] += 1
        term = q.get("term")
        if term:
            entry = by_term.setdefault(term, {"own": 0, "ai": 0})
            entry[origin] += 1
    return {"total": total, "by_term": by_term}


HEADING_OPENING = "How you start:"
HEADING_QUESTIONS = "Your questions:"
HEADING_CLOSING = "How you close:"
TEXT_NO_GUIDE_YET = "No guide yet -- the question list is still empty."


def build_guide(questions: Sequence[Mapping], opening: Optional[str] = None,
                closing: Optional[str] = None) -> str:
    """The interview guide as markdown text -- ported from the archive's
    `leitfaden.aus_feldern`/`bausteine`: an opening, the numbered
    questions, a closing. Opening and closing are each optional on their
    own (a group with no closing text yet still gets its questions); with
    no questions at all there is no guide (`TEXT_NO_GUIDE_YET`) -- the
    questions are the guide's skeleton, same as in the archive."""
    if not questions:
        return TEXT_NO_GUIDE_YET
    parts = []
    if opening:
        parts.append(f"## {HEADING_OPENING}\n{opening}")
    lines = [f"## {HEADING_QUESTIONS}"]
    for i, q in enumerate(questions, start=1):
        lines.append(f"{i}. {q['text']}")
    parts.append("\n".join(lines))
    if closing:
        parts.append(f"## {HEADING_CLOSING}\n{closing}")
    return "\n\n".join(parts)
