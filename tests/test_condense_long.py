# CoThinker — tests for the condense block's long-format modes (LLM faked, no network)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_condense_long.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.condense.interview import condense_interview
from plugins.condense.phase_summary import summarize_discussion, summarize_phase
from shared.language_guard import detect_language

GOLDEN = Path(__file__).parent / "golden" / "condense"


class FakeLlm:
    """Answers from a list of replies, records every call."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        return self.replies.pop(0)


def _load(name: str) -> dict:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


def _findings_as_dicts(findings) -> list:
    return [{"topic": f.topic, "short": f.short, "quote": f.quote} for f in findings]


def test_interview_condensation_matches_golden():
    data = _load("interview-basic.input.json")
    expected = _load("interview-basic.expected.json")
    llm = FakeLlm(*data["llm_replies"])
    res = condense_interview(data["segments"], data["language"], llm)
    assert len(llm.calls) == 1
    assert res.summary == expected["summary"]
    assert _findings_as_dicts(res.findings) == expected["findings"]


def test_fragment_quotes_under_four_words_are_dropped():
    segments = [{"id": 1, "text":
                 "Ben: I work as a gardener taking care of the public park near the river."}]
    summary = "Ben talks about his work as a gardener."

    # The retry improves on the fragment: the longer, equally verbatim
    # quote replaces it entirely (verdichter.py's _bewertung/retry
    # comparison picks the strictly better attempt).
    reply_fragment = json.dumps({"summary": summary, "findings": [
        {"topic": "work", "short": "gardener", "quote": "a gardener"}]})
    reply_improved = json.dumps({"summary": summary, "findings": [
        {"topic": "work", "short": "gardener",
         "quote": "a gardener taking care of the public park near the river"}]})
    llm = FakeLlm(reply_fragment, reply_improved)
    res = condense_interview(segments, "en", llm)
    assert len(llm.calls) == 2
    assert len(res.findings) == 1
    assert res.findings[0].quote == "a gardener taking care of the public park near the river"

    # The retry does NOT improve (same fragment again): the comparison is
    # not a strict improvement, so the first attempt's fragment is
    # accepted anyway -- it still passed the verbatim check.
    llm = FakeLlm(reply_fragment, reply_fragment)
    res = condense_interview(segments, "en", llm)
    assert len(llm.calls) == 2
    assert len(res.findings) == 1
    assert res.findings[0].quote == "a gardener"


def test_hallucinated_quote_is_dropped():
    segments = [{"id": 1, "text": "Ben: I remember baking bread with my grandmother."}]
    logged = []
    reply = json.dumps({"summary": "Ben remembers baking bread with his grandmother.",
                        "findings": [
                            {"topic": "childhood", "short": "baking bread",
                             "quote": "baking bread with my grandmother"},
                            {"topic": "invented", "short": "invented thing",
                             "quote": "climbing mountains in Peru"},
                        ]})
    llm = FakeLlm(reply, reply)       # no improvement on retry (passed < total)
    res = condense_interview(segments, "en", llm, log=logged.append)
    assert len(llm.calls) == 2
    assert [f.topic for f in res.findings] == ["childhood"]
    assert res.findings[0].quote == "baking bread with my grandmother"
    assert "condense_quote_dropped" in logged


def test_phase_summary_matches_golden():
    data = _load("phase-summary-basic.input.json")
    expected = _load("phase-summary-basic.expected.json")
    llm = FakeLlm(*data["llm_replies"])
    text = summarize_phase(data["segments"], "en", llm, data["heading"])
    assert len(llm.calls) == 1
    assert text == expected["text"]


def test_discussion_summary_matches_golden():
    data = _load("discussion-summary-basic.input.json")
    expected = _load("discussion-summary-basic.expected.json")
    llm = FakeLlm(*data["llm_replies"])
    text = summarize_discussion(data["segments"], "en", llm)
    assert len(llm.calls) == 1
    assert text == expected["text"]


def test_output_language_is_group_language_with_mixed_speech():
    segments = [{"id": 1, "text":
                 "Ben: Meine Grossmutter sagte oft: we need more sugar in the dough, "
                 "und wir haben jeden Sonntag gebacken."}]
    de_summary = ("Ben erzaehlt, dass seine Grossmutter oft sagte, dass sie mehr Zucker "
                 "im Teig brauchen, und dass sie jeden Sonntag gebacken haben.")
    reply = json.dumps({"summary": de_summary, "findings": [
        {"topic": "childhood", "short": "Backen mit der Grossmutter",
         "quote": "we need more sugar in the dough"}]})
    llm = FakeLlm(reply)
    res = condense_interview(segments, "de", llm)
    assert len(llm.calls) == 1          # accepted on the first attempt, no retry
    assert detect_language(res.summary) == "de"
    assert res.findings[0].quote == "we need more sugar in the dough"


# --- lenient shared matching (issue #42): case / whitespace / typography ----
# Condense keeps a quote that differs from the source only in case, spacing
# or typographic quotes/dashes. One test per call site, so reverting any one
# of them to a raw `q in t` turns exactly that test red.

def test_interview_score_accepts_quote_differing_in_case_and_spacing():
    segments = [{"id": 1, "text":
                 "Ben: We should plan the budget early, before the summer."}]
    reply = json.dumps({"summary": "Ben wants early budget planning.", "findings": [
        {"topic": "budget", "short": "plan early",
         "quote": "WE  SHOULD plan the budget early"}]})
    llm = FakeLlm(reply)          # a second call would raise IndexError
    res = condense_interview(segments, "en", llm)
    assert len(llm.calls) == 1    # _score counted it as verbatim: no retry
    assert [f.quote for f in res.findings] == ["WE  SHOULD plan the budget early"]


def test_phase_summary_keeps_quote_differing_in_case_and_typography():
    from plugins.condense.phase_summary import _filter_quotes
    texts = ["Ben: It’s a big step, we should plan the budget early."]
    line = 'Ben stresses planning: "IT\'S A BIG STEP, we should  plan the budget early".'
    assert _filter_quotes(line, texts) == line
    # typographic apostrophe/quotes on the quote side, plain in the source
    texts2 = ["Ben: it's a big step, we should plan the budget early."]
    line2 = 'Ben stresses planning: "It’s a big step, we should plan the budget early".'
    assert _filter_quotes(line2, texts2) == line2
