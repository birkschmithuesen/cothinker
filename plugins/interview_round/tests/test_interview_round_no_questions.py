# CoThinker — tests of plugins/interview_round without question data
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A block configured without `questions` still starts: turns and seats work,
there is simply no question round.

    python3 -m pytest -q plugins/interview_round/tests
"""
from __future__ import annotations

from plugins.interview_round import make_plugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore


def _start(tmp_path, intents):
    ctx = PluginContext(instance=None, session_dir=tmp_path,
                       state=StateStore(tmp_path / "interview-round"), agent=None, llm=None,
                       language="en", clock=lambda: 1000.0, emit=intents.append,
                       artefact=lambda name, text: None)
    block = make_plugin()
    block.start(ctx, {"mode": "seats", "ring_size": 3})
    return block


def _action(block, intent_id, payload):
    return block.on_event(CoreEvent("action", {"intent_id": intent_id, "kind": "tap", "person": None,
                                               "payload": payload, "at": 1000.0}))


def test_block_without_questions_emits_turn_and_seats(tmp_path):
    intents: list = []
    block = _start(tmp_path, intents)
    for seat in (1, 2):
        _action(block, "seat:presence", {"seat": seat, "connected": True})
    block.on_event(CoreEvent("phase", {"to": "3", "at": 1000.0}))
    _action(block, "turn:control", {"op": "start"})
    ids = [i.id for i in intents]
    assert "seats" in ids and "turn" in ids
    assert "questions" not in ids
