# CoThinker — end-to-end test of the InScribe Workshop surface over twelve cues
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""An invented room (`fixtures/inscribe_workshop/room.json`: two tables of three
seats) goes through all twelve cues of the workshop format against the real
surface: the real `Room`, the real template, the real blocks and the real desk.
The operator's desk controls and the seats' phone taps are sent as the
messages the pages send; speech arrives as the finals the speech engine
would deliver. Nothing here calls a model or an image service: where a block
would ask one, the result it would have got is data in the fixture and enters
the room as that block's own intent or output.

python3 -m pytest -q tests/test_inscribe_workshop_e2e.py
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from unittest import mock

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from shared import instance as shared_instance  # noqa: E402
from shared.surface import ViewIntent  # noqa: E402
from shared.templates import load_template  # noqa: E402
from surfaces.inscribe_workshop import wire  # noqa: E402
from surfaces.inscribe_workshop.app import create_app  # noqa: E402
from surfaces.inscribe_workshop.room import Connection, Room, Table  # noqa: E402

FIXTURE = json.loads((REPO / "tests" / "fixtures" / "inscribe_workshop" / "room.json")
                     .read_text(encoding="utf-8"))
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"
INSTANCE = REPO / "instances" / "example-workshop"
CUES = [c["cue"] for c in FIXTURE["cues"]]

# What the surface can send to a phone, one entry per type, with the single
# place that makes it. The first column is the type, the second the producer:
# a `wire.WIRE` rule, a room broadcast, a block-output rule, a seat-private
# prefix, a message the surface builds from its own state, or the live
# transcript the table relays from a final. 30 types; the desk's own two
# (`desk_state`, `desk_control_result`) come on top and go to desk sockets only.
PHONE_TYPES = {
    "step": "WIRE", "goodbye": "WIRE", "speak_queue": "WIRE", "sort": "WIRE",
    "scene_state": "WIRE", "seat_status": "WIRE", "setting_hint": "WIRE",
    "setting_check": "WIRE", "condense": "WIRE", "turn": "WIRE", "questions": "WIRE",
    "picked": "WIRE", "discussion_eval": "WIRE", "release": "WIRE", "mic_off": "WIRE",
    "feedback_keywords": "WIRE", "feedback_talk_share": "WIRE", "terms": "WIRE",
    "vorstellen": "ROOM_BROADCAST_TYPES", "vorstellen_points": "ROOM_BROADCAST_TYPES",
    "role_names": "ROOM_BROADCAST_TYPES",
    "bullets_live": "BLOCK_OUTPUT",
    "role_finding_card": "SEAT_CARD_PREFIX", "role_prompt": "SEAT_PROMPT_PREFIX",
    "view_state": "SURFACE_TYPES", "seats": "SURFACE_TYPES", "start_lock": "SURFACE_TYPES",
    "room_mode": "SURFACE_TYPES",
    "words": "Table.relay_final", "words_confirmed": "Table.relay_final",
}
DESK_TYPES = {"desk_state": "DESK_WIRE", "desk_control_result": "DESK_WIRE"}


# ------------------------------------------------------------------ the room

class Session:
    """The fixture's room, played from the first cue to the last."""

    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir
        self.template = load_template(TEMPLATE, "workshop")
        self.phase_ids = [p.id for p in self.template.phases]
        self._ticks = FIXTURE["clock_start_s"]
        self.sent: dict[tuple[str, str], list[dict]] = defaultdict(list)   # (table, "seat1"/"desk")
        self.made: dict[str, set[str]] = defaultdict(set)    # phase -> blocks that made an intent/output
        self.finals: dict[str, list[dict]] = defaultdict(list)   # table -> finals, as scripted
        self.results: list[dict] = []                         # every desk_control_result
        self.conns: dict[tuple[str, str], Connection] = {}
        self.room: Room | None = None

    def clock(self) -> float:
        self._ticks += 1.0
        return self._ticks

    def _record_intent(self, original):
        session = self

        def handle(table: Table, intent: ViewIntent) -> None:
            session.made[session.room.current_phase()].add(intent.block)
            return original(table, intent)
        return handle

    def _record_output(self, payload) -> None:
        self.made[self.room.current_phase()].add(str(payload.get("from") or "?"))

    def _socket(self, nn: str, who: str, hello: dict) -> Connection:
        def send(data: str) -> bool:
            self.sent[(nn, who)].append(json.loads(data))
            return True
        conn = Connection(send)
        self.room.table(nn).connect(conn)
        self.room.table(nn).on_text(conn, json.dumps({"type": "hello", **hello}))
        self.conns[(nn, who)] = conn
        return conn

    def desk_results(self) -> list[dict]:
        return [m for (nn, who), msgs in self.sent.items() if who == "desk"
                for m in msgs if m["type"] == "desk_control_result"]

    def play(self) -> "Session":
        with mock.patch.object(Table, "handle_intent", self._record_intent(Table.handle_intent)):
            self.room = Room(template=self.template, run_dir=self.run_dir, tables=FIXTURE["tables"],
                             instance=shared_instance.load(INSTANCE), token="room-token",
                             base_url="http://phone.example", clock=self.clock, log=lambda line: None)
            create_app(self.room)                 # mounts the operator desk on the room
            self.room.start()
            self.room.room_runtime.on_output(self._record_output)
            for table in self.room.tables.values():
                table.runtime.on_output(self._record_output)
            self._seat_everyone()
            for cue in FIXTURE["cues"]:
                self._play_cue(cue)
        return self

    def _seat_everyone(self) -> None:
        for nn in FIXTURE["tables"]:
            for seat in FIXTURE["seats"]:
                self._socket(nn, f"seat{seat}", {"seat": seat, "device": f"device-{nn}-{seat}"})
            self._socket(nn, "desk", {"client": "desk"})

    def _tables(self, name: str) -> list[str]:
        return list(FIXTURE["tables"]) if name == "all" else [name]

    def desk(self, msg: dict, nn: str = "01") -> None:
        self.room.table(nn).on_text(self.conns[(nn, "desk")], json.dumps({"type": "desk_control", **msg}))

    def _play_cue(self, cue: dict) -> None:
        if "enter" in cue:
            self.desk(cue["enter"])
        assert self.room.current_phase() == cue["cue"]
        for entry in cue.get("desk", ()):
            self.desk(entry["msg"], entry["table"])
        for entry in cue.get("phone", ()):
            for nn in self._tables(entry["table"]):
                self._tap(nn, entry)
        for entry in cue.get("utterances", ()):
            self.finals[entry["table"]].append(entry["final"])
            self.room.feed_final(entry["table"], entry["final"])
        for entry in cue.get("backends", ()):
            self._backend_result(entry)

    def _tap(self, nn: str, entry: dict) -> None:
        conn = self.conns[(nn, f"seat{entry['seat']}")]
        msg = entry.get("msg")
        if entry.get("do") == "pick_first_option":
            question = [m for m in self.sent[(nn, "seat1")] if m["type"] == "questions"][-1]
            msg = {"type": "pick", "question_id": question["question_id"],
                   "option_id": question["options"][0]["id"], "t": 2.0, "id": "pick1"}
        self.room.table(nn).on_text(conn, json.dumps(msg))

    def _backend_result(self, entry: dict) -> None:
        """An intent or output a model or image backend's result would have made: it enters
        the room the way the block's own would (`{table}` in an id is the table number)."""
        for nn in (self._tables(entry["table"]) if entry["table"] != "room" else [None]):
            if "intent" in entry:
                intent = {**entry["intent"], "id": entry["intent"]["id"].format(table=nn)}
                self.room.inject(ViewIntent(**intent), nn)
            else:
                self.room.table(nn).handle_block_output(entry["block_output"])
                self.made[self.room.current_phase()].add(entry["block_output"]["from"])

    # -- views over what was sent ------------------------------------------
    def phone_types(self) -> set[str]:
        return {m["type"] for (nn, who), msgs in self.sent.items() if who != "desk" for m in msgs}

    def desk_types(self) -> set[str]:
        return {m["type"] for (nn, who), msgs in self.sent.items() if who == "desk" for m in msgs}


@pytest.fixture
def session(tmp_path):
    played = Session(tmp_path / "run")
    try:
        yield played.play()
    finally:
        if played.room is not None:
            played.room.stop()


# -------------------------------------------------------------------- tests

def test_twelve_cues_run_end_to_end(session):
    assert CUES == session.phase_ids == ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]
    assert session.room.current_phase() == "9"
    by_id = {p.id: p for p in session.template.phases}
    for cue in CUES:
        assert session.made[cue], f"cue {cue}: no intent or output at all"
    # The cues that run blocks which have something to say each heard from one of their blocks.
    # The others (opening, connecting, transition, reset, pause, closing) show the phase bar
    # and the timer, which only reports on a tick.
    for cue in ("1", "1b", "3", "5", "6", "8"):
        assert session.made[cue] & set(by_id[cue].blocks), (cue, session.made[cue])
    for cue in ("0", "2", "4", "7", "9"):
        assert session.made[cue] == {"phase"}, (cue, session.made[cue])
    # the phone of every seat saw the room reach the closing cue
    for nn in FIXTURE["tables"]:
        for seat in FIXTURE["seats"]:
            goodbyes = [m for m in session.sent[(nn, f"seat{seat}")] if m["type"] == "goodbye"]
            assert goodbyes[-1]["active"] is True
    assert all(r["ok"] for r in session.desk_results()), session.desk_results()


def test_every_message_type_has_one_rule_and_was_sent(session):
    # 30 phone types, not 31: nothing in the surface or the docs names a thirty-first,
    # and every sendable type is counted below from the surface's own tables.
    assert len(PHONE_TYPES) == 30 and len(DESK_TYPES) == 2
    producers: dict[str, list[str]] = defaultdict(list)
    for rule in wire.WIRE:
        producers[rule.type].append("WIRE")
    for typ in wire.ROOM_BROADCAST_TYPES.values():
        producers[typ].append("ROOM_BROADCAST_TYPES")
    for _from, _kind, typ, _rule in wire.BLOCK_OUTPUT:
        producers[typ].append("BLOCK_OUTPUT")
    producers["role_finding_card"].append("SEAT_CARD_PREFIX")
    producers["role_prompt"].append("SEAT_PROMPT_PREFIX")
    for typ in wire.SURFACE_TYPES:
        producers[typ].append("SURFACE_TYPES")
    producers["words"].append("Table.relay_final")          # the live transcript is relayed in
    producers["words_confirmed"].append("Table.relay_final")   # `Table.relay_final`, not by a rule
    assert {t: ps for t, ps in producers.items() if len(ps) != 1} == {}
    assert {t: ps[0] for t, ps in producers.items()} == PHONE_TYPES
    for rule in wire.DESK_WIRE:
        assert DESK_TYPES[rule.type] == "DESK_WIRE"
    assert {r.type for r in wire.DESK_WIRE} == set(DESK_TYPES)

    assert set(PHONE_TYPES) - session.phone_types() == set()
    assert session.phone_types() - set(PHONE_TYPES) == set()    # nothing sent that has no rule
    assert set(DESK_TYPES) <= session.desk_types()


def test_raw_transcripts_equal_input(session):
    assert sum(len(v) for v in session.finals.values()) == 11
    for nn in FIXTURE["tables"]:
        raw = (session.run_dir / "tables" / nn / "raw.jsonl").read_text(encoding="utf-8")
        assert raw == "".join(json.dumps(f, ensure_ascii=False) + "\n" for f in session.finals[nn])
        assert [json.loads(line) for line in raw.splitlines()] == session.finals[nn]
    # a table that heard nothing wrote no transcript
    assert not list((session.run_dir / "room").glob("raw.jsonl"))


def test_every_cue_change_recorded_and_reversible(session):
    room, nn_all = session.room, FIXTURE["tables"]
    runtimes = [room.room_runtime] + [room.table(nn).runtime for nn in nn_all]
    forward = [c for c in CUES if c != "0"]
    for runtime in runtimes:
        history = runtime.phases.history()
        assert [(h.from_id, h.to_id) for h in history] == list(zip(CUES, forward))
        assert all(h.cause == "operator" for h in history)
    # the same changes are on disk, one row each, room and every table alike
    for run in [session.run_dir / "room"] + [session.run_dir / "tables" / nn for nn in nn_all]:
        rows = [json.loads(line) for line in
                (run / ".blocks" / "phase-history.jsonl").read_text(encoding="utf-8").splitlines()]
        assert [(r["from"], r["to"]) for r in rows] == list(zip(CUES, forward))

    def tap(action: str, tag: str) -> dict:
        session.desk({"action": action, "id": tag})
        result = session.sent[("01", "desk")][-1]
        assert result["type"] == "desk_control_result" and result["ok"] is True, result
        return result

    def everywhere(expected: str) -> None:
        assert room.current_phase() == expected
        assert {room.table(nn).runtime.phases.current().id for nn in nn_all} == {expected}

    # the desk's back step walks the cues back one at a time, each step recorded as a change
    for step, expected in enumerate(reversed(CUES[:-1]), start=1):
        before = len(room.room_runtime.phases.history())
        tap("cue_back", f"back{step}")
        everywhere(expected)
        assert len(room.room_runtime.phases.history()) == before + 1
    assert len(room.room_runtime.phases.history()) == 2 * (len(CUES) - 1)

    # a desk undo reverses the last change room-wide and is recorded itself; undoing the undo
    # brings the cue back
    tap("cue_advance", "again")
    everywhere("0b")
    tap("undo", "undo1")
    everywhere("0")
    last = room.room_runtime.phases.history()[-1]
    assert (last.from_id, last.to_id) == ("0b", "0") and "undo" in last.cause
    tap("undo", "undo2")
    everywhere("0b")
    assert len(room.room_runtime.phases.history()) == 2 * (len(CUES) - 1) + 3


def test_no_workshop_import_left_except_the_stt_client():
    previous = "workshop"          # the previous one-day package; this repo has no module of that name
    allowed = {"shared/speechmatics.py"}
    tracked = subprocess.run(["git", "ls-files", "-z", "--", "*.py"], cwd=REPO, check=True,
                             capture_output=True, text=True).stdout.split("\0")
    found: set[str] = set()
    for rel in filter(None, tracked):
        path = REPO / rel
        if not path.is_file():
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            elif (isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant)
                  and isinstance(node.args[0].value, str)
                  and ((isinstance(node.func, ast.Attribute) and node.func.attr == "import_module")
                       or (isinstance(node.func, ast.Name) and node.func.id == "__import__"))):
                names = [node.args[0].value]
            if any(n == previous or n.startswith(previous + ".") for n in names):
                found.add(rel)
    assert found <= allowed, sorted(found - allowed)
