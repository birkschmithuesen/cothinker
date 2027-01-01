# CoThinker — tests for the condense block's one-day modes (LLM faked, no network)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_condense_one_day.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.condense import CondensePlugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent

from tests.test_block_condense import DE_TEXT, SEGMENTS, FakeLlm as MinutesFakeLlm, reply

GOLDEN = Path(__file__).parent / "golden" / "condense"


class FakeLlm:
    """Answers from a list of replies, records every call. Popping past the
    end of `replies` raises -- a mode that must never call the model (e.g.
    "feedback") is caught by giving it zero replies."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        return self.replies.pop(0)


def _ctx(llm, clock, emitted):
    return PluginContext(instance=None, session_dir=None, state=None, agent=None, llm=llm,
                        language="en", clock=clock, emit=emitted.append,
                        artefact=lambda n, t: None)


def _run_steps(block, steps, clock):
    outputs = []
    for step in steps:
        if "at" in step:
            clock[0] = step["at"]
        if step["kind"] == "segment":
            ev = CoreEvent("segment", {"id": step["at"], "text": step["text"], "speaker": step.get("speaker")})
        elif step["kind"] == "tick":
            ev = CoreEvent("tick", {"at": clock[0]})
        elif step["kind"] == "action":
            ev = CoreEvent("action", {"intent_id": step["intent_id"], "kind": "tap",
                                      "person": None, "payload": {}, "at": clock[0]})
        else:
            raise ValueError(f"unknown step kind {step['kind']!r}")
        outputs.append(block.on_event(ev))
    return outputs


def _load(name: str) -> dict:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


def test_discussion_eval_matches_golden():
    data = _load("discussion-basic.json")
    llm = FakeLlm(*data["llm_replies"])
    clock = [0.0]
    emitted = []
    block = CondensePlugin()
    block.start(_ctx(llm, lambda: clock[0], emitted), {"mode": "discussion",
                "sweep_every_s": data["sweep_every_s"]})
    outputs = _run_steps(block, data["steps"], clock)
    assert len(llm.calls) == data["llm_call_count"]
    final_points = [o.payload["condensed"]["points"] for out in outputs for o in out][-1]
    assert final_points == data["expected_rows"]
    assert emitted[-1].payload["points"] == data["expected_rows"]


def test_sweep_runs_on_schedule_from_ticks():
    llm = FakeLlm('{"ops": [{"w": "what", "op": "new", "answer": "a play", "replaces": null}], "terms": []}')
    clock = [0.0]
    emitted = []
    block = CondensePlugin()
    block.start(_ctx(llm, lambda: clock[0], emitted), {"mode": "discussion", "sweep_every_s": 30})
    block.on_event(CoreEvent("segment", {"id": 1, "text": "It is a play.", "speaker": "Ada"}))
    assert block.on_event(CoreEvent("tick", {"at": 10})) == ()     # 10s < 30s: not due yet
    assert llm.calls == [] and emitted == []
    assert block.on_event(CoreEvent("tick", {"at": 20})) == ()     # 20s < 30s: still not due
    assert llm.calls == [] and emitted == []
    out = block.on_event(CoreEvent("tick", {"at": 35}))            # 35s >= 30s: due
    assert len(llm.calls) == 1 and len(emitted) == 1
    assert out[0].payload["condensed"]["mode"] == "discussion"
    # the schedule restarts from the sweep that just ran, not from t=0
    assert block.on_event(CoreEvent("tick", {"at": 50})) == ()     # 50-35=15s < 30s: not due
    assert llm.calls == [] or len(llm.calls) == 1


def test_desk_evaluate_now_runs_immediately():
    llm = FakeLlm('{"ops": [{"w": "where", "op": "new", "answer": "a theatre", "replaces": null}], "terms": []}')
    clock = [0.0]
    emitted = []
    block = CondensePlugin()
    block.start(_ctx(llm, lambda: clock[0], emitted), {"mode": "discussion", "sweep_every_s": 30})
    block.on_event(CoreEvent("segment", {"id": 1, "text": "It is a theatre.", "speaker": "Ada"}))
    clock[0] = 5.0                                      # long before the 30s schedule would fire
    out = block.on_event(CoreEvent("action", {"intent_id": "desk:evaluate", "kind": "tap",
                                              "person": None, "payload": {}, "at": 5.0}))
    assert len(llm.calls) == 1 and len(emitted) == 1
    assert out[0].payload["condensed"]["mode"] == "discussion"
    where = [r for r in out[0].payload["condensed"]["points"] if r["w"] == "where"][0]
    assert where["open"] == ["a theatre"]
    # an action with no buffered turns is a no-op: no second call
    assert block.on_event(CoreEvent("action", {"intent_id": "desk:evaluate", "kind": "tap",
                                               "person": None, "payload": {}, "at": 6.0})) == ()
    assert len(llm.calls) == 1


def test_feedback_points_match_golden():
    data = _load("feedback-basic.json")
    llm = FakeLlm()                                     # feedback mode never calls the model
    clock = [0.0]
    emitted = []
    block = CondensePlugin()
    block.start(_ctx(llm, lambda: clock[0], emitted), {"mode": "feedback",
                "sweep_every_s": data["sweep_every_s"]})
    outputs = _run_steps(block, data["steps"], clock)
    assert llm.calls == []
    final_points = [o.payload["condensed"]["points"] for out in outputs for o in out][-1]
    assert final_points == data["expected_points"]
    assert emitted[-1].payload["points"] == data["expected_points"]


def test_minutes_mode_unchanged():
    """One representative case from tests/test_block_condense.py's own golden,
    run through the same three-mode CondenseBlock, to prove the mode branch
    did not disturb the default ("minutes") behaviour."""
    idle = MinutesFakeLlm(reply(("t1", DE_TEXT, [])))
    emitted = []
    ctx = PluginContext(instance=None, session_dir=None, state=None, agent=None, llm=idle,
                       language="de", clock=lambda: 0.0, emit=emitted.append,
                       artefact=lambda n, t: None)
    block = CondensePlugin()
    block.start(ctx, {"prompt": "prompts/condense.{lang}.md"})
    block.on_event(CoreEvent("block_output", {"topic": {"id": "t1", "title": "Budget"}}))
    for s in SEGMENTS:
        block.on_event(CoreEvent("segment", {"id": s["id"], "text": s["text"]}))
    out = block.on_event(CoreEvent("block_output", {"topic": {"id": "t1", "closed": True}}))
    assert len(idle.calls) == 1
    assert out[0].payload == {"from": "condense", "condensed": {
        "topic_id": "t1", "text": DE_TEXT, "quotes": [], "not_condensed": []}}
    assert emitted[0].payload["text"] == DE_TEXT
