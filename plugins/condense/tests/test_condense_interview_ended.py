# CoThinker — condense: an interview is written up as soon as it ends
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q plugins/condense/tests/test_condense_interview_ended.py"""
from __future__ import annotations

import json

from plugins.condense import CondensePlugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

SUMMARY = "The interviewee described the work at the harbour and the long nights there."


class Llm:
    def __init__(self):
        self.calls = 0

    def complete(self, system, user, *, timeout_s=60):
        self.calls += 1
        first = json.loads(user)["segments"][0]["text"]
        return json.dumps({"summary": SUMMARY, "findings": [
            {"topic": "work", "short": f"work {self.calls}", "quote": " ".join(first.split()[:5])}]})


def _block(tmp_path, llm):
    emitted, traced = [], []
    ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"),
                       agent=None, llm=llm, language="en", clock=lambda: 0.0,
                       emit=emitted.append, artefact=lambda n, t: None,
                       trace=lambda event, fields: traced.append(event))
    block = CondensePlugin()
    block.start(ctx, {"mode": "interview"})
    return block, emitted, traced


def _ended(iv_id, name, *texts):
    return CoreEvent("block_output", {"from": "interview-round", "interview_ended": {
        "id": iv_id, "name": name, "segments": [{"speaker": None, "text": t} for t in texts]}})


def test_interview_ended_is_written_up_at_once(tmp_path):
    block, emitted, _ = _block(tmp_path, Llm())
    out = block.on_event(_ended("iv-1", "Interview 1", "We open the harbour gate at five every morning."))
    payload = emitted[-1].payload
    assert emitted[-1].id == "condense:interview"
    assert payload["mode"] == "interview" and payload["summary"] == SUMMARY
    assert payload["findings"] == [{"topic": "work", "short": "work 1", "quote": "We open the harbour gate"}]
    assert payload["interview"] == {"id": "iv-1", "name": "Interview 1"}
    assert [i["id"] for i in payload["interviews"]] == ["iv-1"]
    assert out[0].payload["condensed"]["interview"] == {"id": "iv-1", "name": "Interview 1"}


def test_interviews_accumulate_and_the_existing_keys_show_the_latest(tmp_path):
    block, emitted, _ = _block(tmp_path, Llm())
    block.on_event(_ended("iv-1", "Interview 1", "We open the harbour gate at five every morning."))
    block.on_event(_ended("iv-2", "Interview 2", "Most of the night is waiting for the ships to come."))
    payload = emitted[-1].payload
    assert [(i["id"], i["name"]) for i in payload["interviews"]] == [
        ("iv-1", "Interview 1"), ("iv-2", "Interview 2")]
    assert payload["findings"][0]["short"] == "work 2"
    assert payload["interview"]["id"] == "iv-2"


def test_an_empty_interview_is_not_written_up(tmp_path):
    llm = Llm()
    block, emitted, _ = _block(tmp_path, llm)
    assert block.on_event(_ended("iv-1", "Interview 1")) == ()
    assert emitted == [] and llm.calls == 0


def test_without_a_model_it_traces_and_writes_nothing(tmp_path):
    block, emitted, traced = _block(tmp_path, None)
    traced.clear()                      # start() already traces once; look at the interview only
    assert block.on_event(_ended("iv-1", "Interview 1", "Some words said here today.")) == ()
    assert emitted == [] and traced == ["condense_no_llm"]


def test_the_tick_path_appends_an_unnamed_write_up(tmp_path):
    block, emitted, _ = _block(tmp_path, Llm())
    block.on_event(CoreEvent("segment", {"id": 1, "text": "We open the harbour gate at five every morning."}))
    block.on_event(CoreEvent("action", {"intent_id": "desk:evaluate"}))
    payload = emitted[-1].payload
    assert payload["interviews"][0]["id"] is None and payload["interview"] == {"id": None, "name": None}
