# CoThinker — tests for plugins/interview_questions/: the long-format mode
# (issue #82, plan task E.2.14)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Golden-file tests for the long-format question logic (`suggest_questions`,
`evaluate_questions`, `build_guide`), plus three block-level invariants
(own-question minimum, the choice-list offer, `choices_done` finalizing
the set) run through `shared.blocks.BlockHost` together with the real
`choice_list` block -- this is the actual cross-block wiring the long
format depends on, not a stand-in for it.

The `suggest_questions`/evaluation/guide golden fixtures are hand-written
from the interface spec (plan task E.2.14), the same precedent noted in
`tests/test_choice_list.py` for `auswahl.py`: the archive's call shape for
suggestions (`fragen_ki.py`'s free-text `{"antwort": "..."}` reply,
parsed line by line) is not reachable from this worktree and does not
match the structured-JSON call pattern this package already uses
(`own_question.py`); the per-term count itself (`questions_per_term`) is
ported verbatim from the archive's `fragen_je_begriff` and is exercised
directly, not through a golden file.

    python3 -m pytest -q tests/test_interview_questions_long.py
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.choice_list import ChoiceListBlock
from plugins.interview_questions import InterviewQuestionsBlock, long, selection
from plugins.interview_questions._llm import ChatError
from shared.blocks import BlockContext, BlockHost
from shared.modules import CoreEvent, StateStore

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "interview_questions_long"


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


# -- pure-function golden tests ---------------------------------------------

def test_suggested_questions_match_golden():
    input_, expected = _load("suggest_questions")
    by_name = {c["name"]: c for c in input_["cases"]}
    for exp in expected["cases"]:
        case = by_name[exp["name"]]
        client = _FakeClient(case["llm_replies"])
        result = long.suggest_questions_for_terms(client, case["model"], case["terms"], case.get("per_term"))
        assert result == exp["questions"], exp["name"]


def test_question_evaluation_matches_golden():
    input_, expected = _load("evaluation")
    by_name = {c["name"]: c for c in input_["cases"]}
    for exp in expected["cases"]:
        case = by_name[exp["name"]]
        assert long.evaluate_questions(case["questions"]) == exp["result"], exp["name"]


def test_interview_guide_artefact_matches_golden():
    input_, expected = _load("guide")
    by_name = {c["name"]: c for c in input_["cases"]}
    for exp in expected["cases"]:
        case = by_name[exp["name"]]
        guide = long.build_guide(case["questions"], case["opening"], case["closing"])
        assert guide == exp["guide"], exp["name"]


# -- block-level invariants, through the real BlockHost + choice_list -------

def _make_host(tmp_path, llm=None):
    emitted: list = []
    events: list = []
    artefacts: dict = {}

    def ctx_for(block_id):
        return BlockContext(instance=None, session_dir=tmp_path,
                           state=StateStore(tmp_path / block_id), agent=None, llm=llm,
                           language="en", clock=lambda: 0.0, emit=emitted.append,
                           artefact=lambda name, text, store=artefacts: store.__setitem__(name, text))

    iq = InterviewQuestionsBlock()
    cl = ChoiceListBlock()
    host = BlockHost([iq, cl], ctx_for=ctx_for, observe=events.append)
    host.start({"interview-questions": {"mode": "long", "own_minimum": 5}, "choice-list": {}})
    return host, emitted, events, artefacts


def _seed_term(host, title):
    host.dispatch(CoreEvent("block_output", {"topic": {"id": title, "title": title, "since": 0.0,
                                                        "provisional": False}}))


def test_own_questions_minimum_from_config(tmp_path):
    host, emitted, events, artefacts = _make_host(tmp_path)

    too_few = host.call_tool("set_questions", {"questions": ["Q1", "Q2", "Q3", "Q4"]})
    assert too_few["ok"] is False
    assert too_few["error"] == "not_enough_own_questions"
    assert too_few["data"] == {"own_count": 4, "minimum": 5}
    assert not any(e.kind == "block_output" and "questions" in e.payload for e in events)

    enough = host.call_tool("set_questions", {
        "questions": ["Q1", "Q2", "Q3", "Q4", "Q5"],
        "opening": "Hello, do you have a moment?",
        "closing": "Thank you.",
    })
    assert enough["ok"] is True
    assert enough["data"]["count"] == 5

    readiness = [e for e in events if e.kind == "block_output" and "questions" in e.payload]
    assert len(readiness) == 1
    assert readiness[0].payload["questions"] == {
        "count": 5, "opening": "Hello, do you have a moment?", "closing": "Thank you.",
    }
    assert "## Your questions:\n1. Q1\n2. Q2" in artefacts["guide.en.md"]


def test_selection_offered_as_choice_list(tmp_path):
    llm = _FakeClient([
        {"text": json.dumps({"questions": [
            {"term": "Ada", "question": "What made you move to this city?"},
            {"term": "Ben", "question": "What is your favourite memory of this neighbourhood?"},
        ]})},
    ])
    host, emitted, events, artefacts = _make_host(tmp_path, llm=llm)
    _seed_term(host, "Ada")
    _seed_term(host, "Ben")

    host.call_tool("suggest_questions", {"per_term": 1})

    choice_intents = [e for e in emitted if getattr(e, "kind", None) == "choice_list"]
    assert len(choice_intents) == 1
    payload = choice_intents[0].payload
    assert payload["title"] == "Suggested questions"
    headings = [g["heading"] for g in payload["groups"]]
    assert headings == ["Ada", "Ben"]
    assert payload["groups"][0]["rows"][0]["text"] == "What made you move to this city?"
    assert payload["counter"]["total"] == 2


def test_choice_done_sets_questions(tmp_path):
    llm = _FakeClient([
        {"text": json.dumps({"questions": [
            {"term": "Ada", "question": "What made you move to this city?"},
            {"term": "Ben", "question": "What is your favourite memory of this neighbourhood?"},
        ]})},
    ])
    host, emitted, events, artefacts = _make_host(tmp_path, llm=llm)

    own = host.call_tool("set_questions", {
        "questions": ["Own 1", "Own 2", "Own 3", "Own 4", "Own 5"],
        "opening": "Hi there.",
        "closing": "Thanks a lot.",
    })
    assert own["ok"] is True

    _seed_term(host, "Ada")
    _seed_term(host, "Ben")
    host.call_tool("suggest_questions", {"per_term": 1})

    offered = host.call_tool("question_list", {})["data"]
    own_ids = [q["id"] for q in offered["final"]["questions"]]
    ai_ids = ["ai-0", "ai-1"]

    # The combined offer holds BOTH the own items and the new AI
    # suggestions (so the room's minimum of own questions is a property of
    # what it actually keeps, not of what was merely drafted before) --
    # every own item needs its own accept too, same as an AI one.
    for item_id in own_ids:
        host.dispatch(CoreEvent("action", {"intent_id": "choices:questions", "kind": "accept",
                                           "payload": {"item": item_id}}))
    host.dispatch(CoreEvent("action", {"intent_id": "choices:questions", "kind": "accept",
                                       "payload": {"item": ai_ids[0]}}))
    host.dispatch(CoreEvent("action", {"intent_id": "choices:questions", "kind": "edit",
                                       "payload": {"item": ai_ids[1],
                                                   "text": "What memory of this place stays with you?"}}))
    host.dispatch(CoreEvent("action", {"intent_id": "choices:questions", "kind": "choose",
                                       "payload": {"done": True}}))

    final = host.call_tool("question_list", {})["data"]["final"]
    final_ids = {q["id"] for q in final["questions"]}
    assert final_ids == set(own_ids) | {ai_ids[0], ai_ids[1]}
    by_id = {q["id"]: q for q in final["questions"]}
    assert by_id[ai_ids[1]]["text"] == "What memory of this place stays with you?"
    assert by_id[ai_ids[0]]["origin"] == "ai"
    assert by_id[own_ids[0]]["origin"] == "own"
    assert final["opening"] == "Hi there."
    assert final["closing"] == "Thanks a lot."

    readiness = [e for e in events if e.kind == "block_output" and "questions" in e.payload]
    assert readiness[-1].payload["questions"]["count"] == len(own_ids) + 2
    assert "## Your questions:" in artefacts["guide.en.md"]
