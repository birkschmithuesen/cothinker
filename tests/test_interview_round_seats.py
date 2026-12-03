# CoThinker — tests of blocks/interview_round (seats mode)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The interview round in seats mode, pinned by golden files: each case under
`tests/golden/interview_round/` has an `.input.json` (a table's config and the
steps people took) and an `.expected.json` (what the previous one-day
application sent to the phones for those steps). The block gets the same steps
as core events and must emit the same payloads as view intents.

    python3 -m pytest -q tests/test_interview_round_seats.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from blocks.interview_round import InterviewRoundBlock, make_block
from blocks.interview_round.seats import best_pairs, describe, spread_start_seats
from shared.blocks import BlockContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).resolve().parent / "golden" / "interview_round"
INTENT_TYPES = ("turn", "questions", "seats", "start_lock", "picked")


def _load(name: str) -> tuple[dict, dict]:
    return (json.loads((GOLDEN / f"{name}.input.json").read_text(encoding="utf-8")),
            json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8")))


TABLE = json.loads((GOLDEN / "table.json").read_text(encoding="utf-8"))


class Run:
    """One block fed the steps of one case; collects what it emits per step."""

    def __init__(self, tmp_path: Path, case: dict) -> None:
        self.clock = [1000.0]
        self.intents: list = []
        self.events: list = []
        cfg = case.get("config", {})
        self.types = tuple(case.get("types", INTENT_TYPES))
        self.recording = bool(case.get("from_start"))
        config = {"mode": "seats", "ring_size": 5, "start_seat": cfg.get("start_seat", 1),
                  "laps": cfg.get("laps", 20), "start_from_desk": cfg.get("start_from_desk", False),
                  "roles": TABLE["roles"], "icons": TABLE["icons"],
                  "questions": TABLE["questions_" + case.get("deck", "sets")], "language": "en"}
        self.ctx = BlockContext(instance=None, session_dir=tmp_path,
                                state=StateStore(tmp_path / "interview-round"), agent=None, llm=None,
                                language="en", clock=lambda: self.clock[0], emit=self.intents.append,
                                artefact=lambda name, text: None)
        self.block: InterviewRoundBlock = make_block()
        self.block.start(self.ctx, config)
        self.rows: list = []
        self.answer_ends: list = []
        self.turn_outputs: list = []
        self.interview_started = None

    def _send(self, ev: CoreEvent) -> None:
        for out in self.block.on_event(ev) or ():
            self._note(out)

    def _note(self, out: CoreEvent) -> None:
        assert out.kind == "block_output"
        p = out.payload
        self.events.append(p)
        if "turn" in p:
            self.turn_outputs.append(p["turn"])
        elif "final" in p:
            f = p["final"]
            self.rows.append({"person": f["person"], "text": f["text"],
                              "between_turns": f["between_turns"]})
        elif "answer_end" in p:
            a = p["answer_end"]
            self.answer_ends.append({k: a[k] for k in ("question_id", "asker", "interviewee", "reason",
                                                       "n_finals", "n_words")})
        elif "interview_clock" in p:
            self.interview_started = p["interview_clock"]["started_at"]

    def _action(self, intent_id: str, payload: dict, kind: str = "tap") -> None:
        self._send(CoreEvent("action", {"intent_id": intent_id, "kind": kind, "person": None,
                                        "payload": payload, "at": self.clock[0]}))

    def step(self, st: list) -> dict:
        op, args = st[0], st[1:]
        before = len(self.intents)
        before_events = len(self.events)
        result = None
        if op in ("hello", "gone"):
            self._action("seat:presence", {"seat": args[0], "connected": op == "hello"}, "edit")
        elif op == "enter":
            self.recording = True
            self._send(CoreEvent("phase", {"to": "3", "at": self.clock[0]}))
        elif op in ("start", "done", "reset"):
            self._action("turn:control", {"op": op})
        elif op == "speak":
            self._action("turn:control", {"op": "speak", "seat": args[0]})
        elif op == "pass":
            self._action("turn:control", {"op": "pass"})
            result = next(e["pass_turn"] for e in self.events[before_events:] if "pass_turn" in e)
        elif op == "rewind":
            if args[0]:
                self._send(CoreEvent("phase", {"to": "2", "at": self.clock[0]}))
            else:
                self._action("turn:control", {"op": "rewind"})
        elif op == "pick":
            r = self._round()
            self._action("questions:round", {"op": "pick", "question_id": r["question_id"],
                                             "option_id": r["options"][args[0]]["id"]})
        elif op == "swipe":
            self._action("questions:round", {"op": "swipe", "question_id": self._round()["question_id"]})
        elif op == "stt":
            _kind, text, label, _a, _b = args
            self._send(CoreEvent("utterance", {"speaker": label, "text": text, "fragment": True}))
        elif op == "rows":
            result = {"rows": list(self.rows), "answer_ends": list(self.answer_ends)}
        elif op == "tick":
            self.clock[0] += args[0]
        elif op == "freeze":
            self._send(CoreEvent("block_output", {"from": "intro", "intro_done": {"at": self.clock[0]}}))
        elif op == "clock":
            result = {"interview_started": self.interview_started}
        else:
            raise AssertionError(f"unknown op {op}")
        emitted = []
        if self.recording:
            emitted = [{"type": i.id, "payload": json.loads(json.dumps(i.payload))}
                       for i in self.intents[before:] if i.id in self.types]
        out = {"op": list(st), "emitted": emitted}
        if result is not None:
            out["result"] = result
        return out

    def _round(self) -> dict:
        last = [i for i in self.intents if i.id == "questions"][-1]
        return last.payload

    def run(self, steps: list) -> list:
        return [self.step(s) for s in steps]


def _check_golden(tmp_path: Path, name: str) -> dict:
    """Runs every case of `name` and compares step by step; returns the runs."""
    inputs, expected = _load(name)
    runs = {}
    for case in inputs["cases"]:
        run = Run(tmp_path / case["name"], case)
        got = run.run(case["steps"])
        want = expected["cases"][case["name"]]["steps"]
        assert len(got) == len(want), case["name"]
        for i, (g, w) in enumerate(zip(got, want)):
            assert g == w, f"{name}/{case['name']} step {i} {w['op']}"
        runs[case["name"]] = run
    return runs


def test_turn_order_matches_golden(tmp_path):
    runs = _check_golden(tmp_path, "turn_order")
    # the mic holder output: the turn owner when a turn starts, nobody when it ends
    outputs = runs["full_table"].turn_outputs
    assert [o["person"] for o in outputs[:5]] == ["P1", None, "P2", None, "P3"]
    assert all(isinstance(o["at"], float) for o in outputs)
    # the interview ends after laps x ring turns, and nobody holds the mic then
    last = runs["last_turn"]
    assert any(e.get("interview_ended", {}).get("reason") == "turns" for e in last.events)
    assert last.turn_outputs[-1]["person"] is None
    # only the seats mode exists
    bare = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "bare"), agent=None,
                        llm=None, language="en", clock=lambda: 0.0, emit=lambda i: None,
                        artefact=lambda n, t: None)
    with pytest.raises(ValueError):
        make_block().start(bare, {"mode": "recording", "questions": TABLE["questions_sets"]})


def test_question_deck_matches_golden(tmp_path):
    runs = _check_golden(tmp_path, "question_deck")
    questions = [i.payload for i in runs["roles_deck"].intents if i.id == "questions"]
    assert all(len(q["options"]) == 2 for q in questions)          # one role card plus one generic
    sets = [i.payload for i in runs["sets_deck"].intents if i.id == "questions"]
    assert {q["theme"] for q in sets} == {"morning", "evening"}    # the second set follows the first lap
    assert sets[-1]["question_id"] == "q-10"


def test_pass_turn(tmp_path):
    runs = _check_golden(tmp_path, "pass_turn")
    gaps = [s for s in runs["with_gaps"].events if "pass_turn" in s]
    assert [(e["pass_turn"]["from_seat"], e["pass_turn"]["to_seat"]) for e in gaps] == [
        (2, 4), (4, 5), (5, 2), (2, 4)]
    # once the interview is over a pass hands nothing on
    over = runs["interview_ends_on_last_pass"]
    over.step(["pass"])
    assert over.events[-1]["pass_turn"] == {"ok": False, "error": "interview_over"}


def test_turn_done_flush(tmp_path):
    runs = _check_golden(tmp_path, "turn_done_flush")
    assert runs["done_flushes_open_utterance"].rows[0]["between_turns"] is False
    # a final between turns (nobody has a phone, so the next turn waits) is kept raw
    # and never fed to the flow
    run = Run(tmp_path / "between", {"deck": "sets"})
    run.run([["hello", 1], ["enter"], ["gone", 1], ["done"]])
    run.step(["stt", "final", "a late word", "P1", 0.0, 1.0])
    run._send(CoreEvent("utterance", {"speaker": "P1", "text": "from the gap", "fragment": False}))
    assert run.rows[-1] == {"person": "P1", "text": "a late word from the gap", "between_turns": True}
    assert not run.block._turns.flow.answer_open()


def test_start_lock_and_seats_match_golden(tmp_path):
    _check_golden(tmp_path, "start_lock_seats")
    inputs, expected = _load("start_seats_spread")
    for case in inputs["cases"]:
        positions = {nn: (tuple(p) if p is not None else None) for nn, p in case["tables"].items()}
        tables = list(case["tables"])
        want = expected["cases"][case["name"]]
        seats = spread_start_seats(tables, case["n_roles"], positions)
        assert seats == want["seats"], case["name"]
        points = {nn: p for nn, p in positions.items() if p is not None}
        assert [list(p) for p in best_pairs(points, len(points) - case["n_roles"])] == want["pairs"]
        assert describe(tables, seats, positions) == want["describe"]
    # a table picks its start seat from the room positions when the config gives none
    case = inputs["cases"][0]
    block = make_block()
    ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "x"), agent=None,
                       llm=None, language="en", clock=lambda: 0.0, emit=lambda i: None,
                       artefact=lambda n, t: None)
    block.start(ctx, {"mode": "seats", "ring_size": 5, "table": "04", "positions": case["tables"],
                      "roles": TABLE["roles"], "questions": TABLE["questions_sets"]})
    assert block._turns.cfg.start_seat == expected["cases"][case["name"]]["seats"]["04"]


def test_rewind_and_reset(tmp_path):
    runs = _check_golden(tmp_path, "rewind_reset")
    # clearing = archiving: the rewound state is written first to a file of its own
    rewound = runs["rewind_to_interview_start"]
    archived = sorted((tmp_path / "rewind_to_interview_start" / "interview-round").glob("interview.reset-*.json"))
    assert len(archived) == 1
    snap = json.loads(archived[0].read_text(encoding="utf-8"))
    assert snap["turn_no"] == 3 and snap["flow_phase"] == "interview"
    assert rewound.block._turns.turn_no == 2     # the rewound interview counted from zero again
    # cue 4 is only a room overlay: the interview keeps running through it and still rewinds
    run = Run(tmp_path / "overlay", {"deck": "sets"})
    turns = run.block._turns

    def phase(to: str) -> None:
        run._send(CoreEvent("phase", {"to": to, "at": run.clock[0]}))

    run.run([["hello", 1], ["hello", 2], ["enter"]])
    phase("4")
    assert turns.in_cue and not turns.ended and turns.turn_no == 1
    run.step(["done"])
    assert turns.turn_no == 2 and turns.turn_state == "answering"
    phase("2")
    assert turns.turn_no == 0 and not turns.in_cue
    # it ends on 5, and a step back through 4 into 3 does not reopen it
    phase("3")
    assert turns.in_cue
    phase("5")
    assert turns.ended and not turns.in_cue
    seen = len(run.intents)
    phase("4")
    phase("3")
    assert turns.ended and not turns.in_cue and len(run.intents) == seen
    # the longer way back 4, 3, 2, 3 neither reopens nor rewinds nor emits either
    phase("2")
    phase("3")
    assert turns.ended and not turns.in_cue and len(run.intents) == seen


def test_interview_clock_starts_from_intro_end(tmp_path):
    runs = _check_golden(tmp_path, "interview_clock")
    # the clock is set once, by whichever of the first turn or the intro end comes first
    for run in runs.values():
        clocks = [e["interview_clock"] for e in run.events if "interview_clock" in e]
        assert clocks == [{"started_at": 1000.0}]


def test_connected_ring_matches_golden(tmp_path):
    runs = _check_golden(tmp_path, "connected_ring")
    ring = [i.payload for i in runs["asker_disconnects"].intents if i.id == "turn"]
    # the ring skips the seats that are gone
    answerers = [p["person"] for p in ring if p["state"] == "answering"]
    assert "P3" in answerers and answerers.index("P3") < answerers.index("P4")
