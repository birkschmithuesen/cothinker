# CoThinker — tests of plugins/interview_round (recording mode)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The interview round in recording mode, pinned by golden files: each case
under `plugins/interview_round/tests/golden/recording_*.input.json` has an
`.expected.json` with what the block must emit for those steps.

    python3 -m pytest -q tests/test_interview_round_recording.py
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.interview_round import InterviewRoundPlugin, make_plugin
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).resolve().parents[1] / "plugins" / "interview_round" / "tests" / "golden"


def _load(name: str) -> tuple[dict, dict]:
    return (json.loads((GOLDEN / f"{name}.input.json").read_text(encoding="utf-8")),
            json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8")))


class Run:
    """One recording-mode block fed the steps of one case; collects what it
    emits (view intents and block_output events) per step."""

    def __init__(self, tmp_path: Path) -> None:
        self.clock = [1000.0]
        self.intents: list = []
        self.events: list = []
        self.ctx = PluginContext(instance=None, session_dir=tmp_path,
                                state=StateStore(tmp_path / "interview-round"), agent=None, llm=None,
                                language="en", clock=lambda: self.clock[0], emit=self.intents.append,
                                artefact=lambda name, text: None)
        self.block: InterviewRoundPlugin = make_plugin()
        self.block.start(self.ctx, {"mode": "recording"})

    def _send(self, ev: CoreEvent) -> None:
        for out in self.block.on_event(ev) or ():
            assert out.kind == "block_output"
            self.events.append(out.payload)

    def _action(self, intent_id: str, payload: dict) -> None:
        self._send(CoreEvent("action", {"intent_id": intent_id, "kind": "tap", "person": None,
                                        "payload": payload, "at": self.clock[0]}))

    def step(self, st: list) -> dict:
        op, args = st[0], st[1:]
        before_i, before_e = len(self.intents), len(self.events)
        if op == "start":
            self._action("start_interview", {"name": args[0]} if args and args[0] is not None else {})
        elif op == "end":
            self._action("end_interview", {})
        elif op == "name":
            self._action("name_interview", {"id": args[0], "name": args[1]})
        elif op == "utter":
            speaker, text, fragment = args
            self._send(CoreEvent("utterance", {"speaker": speaker, "text": text, "fragment": fragment}))
        else:
            raise AssertionError(f"unknown op {op}")
        emitted = ([{"kind": "intent", "id": i.id, "payload": json.loads(json.dumps(i.payload))}
                    for i in self.intents[before_i:]]
                   + [{"kind": "event", "payload": json.loads(json.dumps(p))}
                      for p in self.events[before_e:]])
        return {"op": list(st), "emitted": emitted}

    def run(self, steps: list) -> list:
        return [self.step(s) for s in steps]


def _check_golden(tmp_path: Path, name: str) -> dict:
    inputs, expected = _load(name)
    runs = {}
    for case in inputs["cases"]:
        run = Run(tmp_path / case["name"])
        got = run.run(case["steps"])
        want = expected["cases"][case["name"]]["steps"]
        assert len(got) == len(want), case["name"]
        for i, (g, w) in enumerate(zip(got, want)):
            assert g == w, f"{name}/{case['name']} step {i} {w['op']}"
        runs[case["name"]] = run
    return runs


def test_start_end_records_segments_between(tmp_path):
    runs = _check_golden(tmp_path, "recording_basic")
    ended = next(e["interview_ended"] for e in runs["basic"].events if "interview_ended" in e)
    assert [s["speaker"] for s in ended["segments"]] == ["Ada", "Ben"]


def test_end_emits_interview_ended(tmp_path):
    runs = _check_golden(tmp_path, "recording_basic")
    events = runs["idempotent_start_end"].events
    assert [e["interview_ended"]["name"] for e in events if "interview_ended" in e] == ["First"]
    # a second end while not recording is not a change: no further block_output
    assert len(events) == 1


def test_utterances_outside_an_interview_are_not_recorded(tmp_path):
    runs = _check_golden(tmp_path, "recording_basic")
    ended = next(e["interview_ended"] for e in runs["outside"].events if "interview_ended" in e)
    assert ended["segments"] == [{"speaker": "Ada", "text": "now recorded"}]


def test_name_interview(tmp_path):
    runs = _check_golden(tmp_path, "recording_rename")
    ended = next(e["interview_ended"] for e in runs["rename"].events if "interview_ended" in e)
    assert ended["name"] == "Final Name"


def test_seats_mode_unchanged(tmp_path):
    # the default mode is still "seats", and recording-mode actions are
    # ignored there -- adding recording mode must not touch seat behaviour
    table = json.loads((GOLDEN / "table.json").read_text(encoding="utf-8"))
    ctx = PluginContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "seats"),
                       agent=None, llm=None, language="en", clock=lambda: 1000.0, emit=lambda i: None,
                       artefact=lambda n, t: None)
    block = make_plugin()
    block.start(ctx, {"mode": "seats", "ring_size": 5, "roles": table["roles"],
                      "questions": table["questions_sets"]})
    assert block._turns is not None and block._recording is None
    assert block.on_event(CoreEvent("action", {"intent_id": "start_interview", "kind": "tap",
                                               "person": None, "payload": {}, "at": 1000.0})) == []
