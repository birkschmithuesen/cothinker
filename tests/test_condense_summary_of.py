# CoThinker — condense phase-summary: `summary_of` ends the summary with the phase
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_condense_summary_of.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.condense import CondensePlugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent
from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.templates import load_template

TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "templates" / "inscribe" / "template.toml"
REPLY = json.dumps({"decisions": ["Start with the bakery"], "discarded": [], "open_points": []})


class FakeLlm:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        return self.replies.pop(0)


def _block(llm, emitted, **config):
    block = CondensePlugin()
    block.start(PluginContext(instance=None, session_dir=None, state=None, agent=None, llm=llm,
                             language="en", clock=lambda: 0.0, emit=emitted.append,
                             artefact=lambda n, t: None),
                {"mode": "phase-summary", **config})
    return block


def _seg(text):
    return CoreEvent("segment", {"id": 1, "text": text})


def _phase(frm, to):
    return CoreEvent("phase", {"from": frm, "to": to, "cause": "test"})


def test_summary_is_written_when_the_group_leaves_summary_of():
    llm, emitted = FakeLlm(REPLY), []
    block = _block(llm, emitted, summary_of="interviews")
    block.on_event(_phase("questions", "interviews"))
    block.on_event(_seg("Ana: we start with the bakery"))
    out = block.on_event(_phase("interviews", "frame"))
    assert len(llm.calls) == 1
    assert [i.id for i in emitted] == ["condense:phase-summary"]
    assert out[0].payload["condensed"]["mode"] == "phase-summary"
    assert "Start with the bakery" in out[0].payload["condensed"]["text"]


def test_segment_after_leaving_summary_of_is_not_summarised():
    llm, emitted = FakeLlm(REPLY), []
    block = _block(llm, emitted, summary_of="interviews")
    block.on_event(_phase("interviews", "frame"))        # nothing buffered: no call
    assert llm.calls == [] and emitted == []
    block.on_event(_seg("Ben: a later remark in the frame phase"))
    assert block.on_event(CoreEvent("action", {"intent_id": "desk:evaluate"})) == ()
    assert block.on_event(CoreEvent("tick", {"at": 999.0})) == ()
    assert llm.calls == [] and emitted == []


def test_without_summary_of_a_phase_event_changes_nothing():
    llm, emitted = FakeLlm(REPLY), []
    block = _block(llm, emitted)
    block.on_event(_seg("Ana: something said"))
    assert block.on_event(_phase("interviews", "frame")) == ()
    assert llm.calls == []
    assert len(block.on_event(CoreEvent("action", {"intent_id": "desk:evaluate"}))) == 1


def test_real_runtime_summarises_on_advance_out_of_interviews(tmp_path):
    llm = FakeLlm(REPLY)
    template = load_template(TEMPLATE_PATH, format="production")
    rt = SessionRuntime(RuntimeConfig(template=template, session_dir=tmp_path / "session",
                                      group_dir=tmp_path / "group", language="en",
                                      llm_for=lambda block_id: llm, log=lambda m: None))
    rt.start()
    assert rt.advance("interviews", "test")
    rt.dispatch("segment", {"id": 1, "text": "Ana: we start with the bakery"})
    assert "condense:phase-summary" not in [i.id for i in rt.intents.current()]
    assert llm.calls == []
    assert rt.advance("frame", "test")
    assert len(llm.calls) == 1
    assert "condense:phase-summary" in [i.id for i in rt.intents.current()]
    rt.dispatch("segment", {"id": 2, "text": "Ben: said in the frame phase"})
    rt.tick()
    assert len(llm.calls) == 1
