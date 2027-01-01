# CoThinker — interview-questions block: own-question mode (issue #101)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Golden-file tests for the own-question mode (plan task E.3.12): the
ported card-match/sweep/sweep2 logic against output recorded from the
archive's frozen source on invented input (see the "Golden recording"
procedure in the plan), plus one block-level invariant.

    python3 -m pytest -q tests/test_interview_questions_own.py
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.interview_questions import InterviewQuestionsPlugin, own_question, own_question_match
from plugins.interview_questions import own_question_sweep, own_question_sweep2
from plugins.interview_questions._llm import ChatError
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore
from shared.surface import _AUDIENCE_RE

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "interview_questions"


def _load(name: str) -> tuple[dict, dict]:
    input_ = json.loads((FIXTURES / f"{name}.input.json").read_text(encoding="utf-8"))
    expected = json.loads((FIXTURES / f"{name}.expected.json").read_text(encoding="utf-8"))
    return input_, expected


class _FakeReply:
    def __init__(self, text, usage=None, latency_s=0.01):
        self.text = text
        self.usage = usage or {}
        self.latency_s = latency_s
        self.model = "fake"


class _FakeClient:
    """Replies in order, one per `.chat()` call, from `scripted`."""

    def __init__(self, scripted):
        self._replies = list(scripted)
        self.calls = 0

    def chat(self, model, system, user, schema, **kw):
        self.calls += 1
        item = self._replies[self.calls - 1]
        if item.get("error"):
            raise ChatError(item.get("message", "boom"))
        return _FakeReply(item["text"], item.get("usage"), item.get("latency_s", 0.01))


def test_card_match_matches_golden():
    input_, expected = _load("card_match")
    by_name = {c["name"]: c for c in input_["cases"]}
    for exp in expected["cases"]:
        case = by_name[exp["name"]]
        cards = case["cards"]
        assert own_question_match.card_match(case["card_match"]["text"], cards) == exp["card_match"], exp["name"]
        if case.get("canonicalize") is not None:
            pred = own_question_match.canonicalize(case["canonicalize"]["reply"], cards)
            got = {"kind": pred.kind, "card_index": pred.card_index,
                   "text": pred.text, "malformed": pred.malformed}
            assert got == exp["canonicalize"], exp["name"]


def test_sweep_matches_golden():
    input_, expected = _load("sweep")
    by_name = {c["name"]: c for c in input_["cases"]}
    for exp in expected["cases"]:
        case = by_name[exp["name"]]
        client = _FakeClient(case["llm_replies"])
        result = own_question_sweep.run_extraction(
            client, case["model"], case["prompt_key"], case["checkpoints"], case.get("questions_shown", []))
        assert result == exp["result"], exp["name"]


def test_sweep2_matches_golden():
    input_, expected = _load("sweep2")
    by_name = {c["name"]: c for c in input_["cases"]}
    for exp in expected["cases"]:
        case = by_name[exp["name"]]
        client = _FakeClient(case["llm_replies"])
        result = own_question_sweep2.run_turn(
            client, case["model"], case["prompt_key"], case["context"], case["cards"], case["calls"])
        pred = result["prediction"]
        got = {
            "prediction": {"kind": pred.kind, "card_index": pred.card_index,
                           "text": pred.text, "malformed": pred.malformed},
            "display_ms": result["display_ms"], "calls_made": result["calls_made"],
            "malformed": result["malformed"], "errors": result["errors"], "usage": result["usage"],
        }
        assert got == exp["result"], exp["name"]


def test_own_question_card_matches_golden():
    input_, expected = _load("own_question")
    by_name = {c["name"]: c for c in input_["cases"]}
    for exp in expected["cases"]:
        case = by_name[exp["name"]]
        client = _FakeClient(case["llm_replies"])
        question = own_question.own_question_card(client, case["model"], case["transcript"], case["cards"])
        assert question == exp["question"], exp["name"]


class _CallCountingLLM:
    """A `client.chat()`-shaped stand-in that fails the test outright if
    ever called -- this test's whole point is that it must not be."""

    def __init__(self) -> None:
        self.calls = 0

    def chat(self, *a, **kw):
        self.calls += 1
        raise AssertionError("own-question card asked the model with no turn yet")


def _block_ctx(tmp_path, llm):
    emitted = []
    ctx = PluginContext(instance=None, session_dir=tmp_path,
                       state=StateStore(tmp_path / "interview-questions"), agent=None, llm=llm,
                       language="en", clock=lambda: 0.0, emit=emitted.append,
                       artefact=lambda name, text: None)
    return ctx, emitted


def test_no_question_without_a_turn(tmp_path):
    llm = _CallCountingLLM()
    ctx, emitted = _block_ctx(tmp_path, llm)
    block = InterviewQuestionsPlugin()
    block.start(ctx, {"cue": "3"})

    assert block.on_event(CoreEvent("phase", {"from": None, "to": "3"})) == ()
    assert block.on_event(CoreEvent("action", {
        "intent_id": "interview-questions:card", "kind": "tap", "person": "ada",
        "payload": {"op": "own", "cards": ["How did you meet Ben"]}, "at": 0.0,
    })) == ()
    out = block.on_event(CoreEvent("utterance", {"speaker": "ada", "text": "   "}))

    assert out == ()
    assert emitted == []
    assert llm.calls == 0


def test_question_card_audience_is_valid_for_a_real_table_qualified_person_id(tmp_path):
    """`UserAction.person` from a real phone tap is table-qualified
    (`surfaces/inscribe_workshop/room.py`'s `speak_tap()`: `f"{nn}:P{seat}"`,
    e.g. `"01:P1"`), not a bare id like the other fixtures here use. The
    emitted `ViewIntent.audience` must still match `shared/surface.py`'s
    single-colon audience grammar."""
    client = _FakeClient([{"text": '{"question": "What made you move to this city"}'}])
    clock = [0.0]
    emitted = []
    ctx = PluginContext(instance=None, session_dir=tmp_path,
                       state=StateStore(tmp_path / "interview-questions"), agent=None, llm=client,
                       language="en", clock=lambda: clock[0], emit=emitted.append,
                       artefact=lambda name, text: None)
    block = InterviewQuestionsPlugin()
    block.start(ctx, {"cue": "3"})

    assert block.on_event(CoreEvent("phase", {"from": None, "to": "3"})) == ()
    assert block.on_event(CoreEvent("action", {
        "intent_id": "interview-questions:card", "kind": "tap", "person": "01:P1",
        "payload": {"op": "own", "cards": ["How did you meet Ada"]}, "at": 0.0,
    })) == ()

    clock[0] = 5.0
    block.on_event(CoreEvent("utterance", {
        "speaker": "01:P1", "text": "Ben, what made you move to this city",
    }))

    view_intents = [ve for ve in emitted if getattr(ve, "kind", None) == "prompt"]
    assert len(view_intents) == 1
    assert _AUDIENCE_RE.match(view_intents[0].audience), view_intents[0].audience
    assert view_intents[0].audience == "person:P1"
