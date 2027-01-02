# CoThinker — plugins/feedback_round: the feedback-round block (issue #93)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_feedback_round.py"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.feedback_round import FeedbackRoundPlugin, make_plugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

REPO = Path(__file__).resolve().parents[1]
GOLDEN = REPO / "tests" / "golden" / "feedback_round"


def make_ctx(tmp_path, emitted):
    return PluginContext(instance=None, session_dir=Path(tmp_path),
                        state=StateStore(Path(tmp_path) / "feedback-round"), agent=None, llm=None,
                        language="en", clock=lambda: 0.0,
                        emit=emitted.append, artefact=lambda name, text: None)


def _event(raw: dict) -> CoreEvent:
    return CoreEvent(raw["kind"], raw["payload"])


def _replay(block, events):
    block_outputs = []
    for raw in events:
        out = block.on_event(_event(raw))
        for ev in out:
            assert ev.kind == "block_output"
            block_outputs.append(dict(ev.payload))
    return block_outputs


def test_feedback_recording_matches_golden(tmp_path):
    case = json.loads((GOLDEN / "feedback_cue.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / "feedback_cue.expected.json").read_text(encoding="utf-8"))

    block = make_plugin()
    emitted = []
    block.start(make_ctx(tmp_path, emitted), case.get("config", {}))
    block_outputs = _replay(block, case["events"])

    assert block_outputs == expected["block_outputs"]
    assert [dict(i.payload) for i in emitted] == expected["statuses"]


def test_final_utterance_routed_to_feedback(tmp_path):
    block = FeedbackRoundPlugin()
    emitted = []
    block.start(make_ctx(tmp_path, emitted), {})
    block.on_event(CoreEvent("phase", {"from": None, "to": "8", "cause": "operator", "at": 0.0}))

    out = block.on_event(CoreEvent("utterance", {"speaker": "Ada", "text": "The mountains stay quiet"}))

    assert len(out) == 1
    assert out[0].kind == "block_output"
    assert out[0].payload["from"] == block.id
    assert out[0].payload["feedback"] == {"text_ref": "feedback-round:1", "seat": "Ada"}


def test_feedback_mode_ends_on_phase_change(tmp_path):
    block = FeedbackRoundPlugin()
    emitted = []
    block.start(make_ctx(tmp_path, emitted), {})
    block.on_event(CoreEvent("phase", {"from": None, "to": "8", "cause": "operator", "at": 0.0}))
    block.on_event(CoreEvent("phase", {"from": "8", "to": "9", "cause": "operator", "at": 10.0}))

    out = block.on_event(CoreEvent("utterance", {"speaker": "Ada", "text": "a late word"}))

    assert out == ()
    assert emitted[-1].payload["active"] is False


def test_keywords_reset_on_new_round(tmp_path):
    block = FeedbackRoundPlugin()
    emitted = []
    block.start(make_ctx(tmp_path, emitted), {})
    block.on_event(CoreEvent("phase", {"from": None, "to": "8", "cause": "operator", "at": 0.0}))

    block.on_event(CoreEvent("utterance", {"speaker": "Ada", "text": "The mountains stay quiet"}))
    assert emitted[-1].payload["keywords"] == ["mountains", "stay", "quiet"]

    block.on_event(CoreEvent("action", {"intent_id": "feedback-round:round", "kind": "tap",
                                        "person": "operator", "payload": {"op": "new"}, "at": 5.0}))
    assert emitted[-1].payload["keywords"] == []
    assert emitted[-1].payload["seats"] == {}

    block.on_event(CoreEvent("utterance", {"speaker": "Ben", "text": "The valley opened wide"}))
    assert emitted[-1].payload["keywords"] == ["valley", "opened", "wide"]
