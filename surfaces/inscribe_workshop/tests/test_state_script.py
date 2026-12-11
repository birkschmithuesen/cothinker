from __future__ import annotations

import pytest

from surfaces.inscribe_workshop.state_script import (Action, check_setup, parse_script,
                                                     run_script)

PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def test_parse_script_reads_every_action_kind():
    raw = [{"intro": 2, "op": "speak"}, {"turn": "start"}, {"pick": 1},
           {"say": "q3-turn1"}, {"speak": 3, "op": "request"}]
    assert parse_script(raw) == [Action("intro", 2, "speak"), Action("turn", "start", None),
                                 Action("pick", 1, None), Action("say", "q3-turn1", None),
                                 Action("speak", 3, "request")]
    assert parse_script(None) == []


@pytest.mark.parametrize("bad", [
    [{"jump": 1}], [{"intro": 6, "op": "speak"}], [{"intro": 1, "op": "shout"}],
    [{"turn": "maybe"}], [{"pick": 0}], [{"say": ""}], [{"speak": 2}],
    [{"turn": "start", "pick": 1}], "turn", [3],
])
def test_parse_script_refuses_unknown_or_malformed_actions(bad):
    # kills the mutant "unknown actions are skipped": a silently skipped action renders a wrong state
    with pytest.raises(ValueError):
        parse_script(bad)


def test_check_setup_refuses_unknown_keys_and_values():
    check_setup({"phase": "5", "seat": 1, "scenario_upto": "4", "others": "held",
                 "mic": "pending", "frames": "off", "checkpoint": "5", "script": []}, PHASES)
    for bad in ({"phase": "5", "seat": 1, "turn": "start"},          # the removed key
                {"phase": "5", "seat": 1, "others": "everyone"},
                {"phase": "5", "seat": 1, "mic": "maybe"},
                {"phase": "5", "seat": 1, "frames": "on"},
                {"phase": "5", "seat": 1, "scenario_upto": "6"},     # after the phase
                {"phase": "5", "seat": 1, "scenario_upto": "x"}):
        with pytest.raises(ValueError):
            check_setup(bad, PHASES)


class _Runtime:
    def __init__(self, calls):
        self.calls = calls

    def get(self, block_id):
        class _Round:
            @staticmethod
            def payload():
                return {"question_id": "q1", "options": [{"id": "o1"}, {"id": "o2"}]}

        class _Flow:
            round = _Round()

        class _Turns:
            flow = _Flow()

        class _Block:
            _turns = _Turns()
        return _Block()


class _Table:
    def __init__(self, calls, step):
        self.runtime = _Runtime(calls)
        self._step = step

    def step(self):
        return self._step


class _Room:
    def __init__(self, step="feedback"):
        self.calls = []
        self._table = _Table(self.calls, step)

    def clock(self):
        return 1.0

    def table(self, nn):
        return self._table

    def vorstellen_tap(self, nn, seat, kind, cause=None):
        self.calls.append(("intro", nn, seat, kind))

    def speak_tap(self, nn, seat, kind, cause=None):
        self.calls.append(("speak", nn, seat, kind))

    def act_table(self, nn, action, cause=None):
        self.calls.append(("act", nn, action.intent_id, dict(action.payload)))


def test_run_script_calls_the_room_entry_points_in_order():
    room = _Room()
    run_script(room, "01", parse_script([{"intro": 1, "op": "speak"}, {"intro": 1, "op": "done"},
                                         {"turn": "start"}, {"pick": 2},
                                         {"speak": 3, "op": "request"}]))
    assert room.calls == [
        ("intro", "01", 1, "vorstellen_speak"), ("intro", "01", 1, "vorstellen_done"),
        ("act", "01", "turn:control", {"op": "start"}),
        ("act", "01", "questions:round", {"op": "pick", "question_id": "q1", "option_id": "o2"}),
        ("speak", "01", 3, "speak_request"),
    ]


def test_a_speak_tap_outside_the_feedback_step_raises():
    # kills the mutant "pass speak taps through": Room.speak_tap only logs and drops them
    with pytest.raises(ValueError):
        run_script(_Room(step="sort"), "01", parse_script([{"speak": 1, "op": "request"}]))


def test_say_without_a_speech_fixture_raises():
    with pytest.raises(ValueError):
        run_script(_Room(), "01", parse_script([{"say": "q3-turn1"}]), speech=None)


def test_say_plays_the_fixture_key():
    played = []

    class _Speech:
        def play(self, room, key):
            played.append(key)
    run_script(_Room(), "01", parse_script([{"say": "q3-turn1"}]), speech=_Speech())
    assert played == ["q3-turn1"]


import json as _json
from pathlib import Path as _Path

from shared import instance as _instance_mod
from shared.templates import load_template as _load_template
from surfaces.inscribe_workshop import __main__ as _launcher
from surfaces.inscribe_workshop.room import Connection as _Conn, Room as _RoomReal

_REPO = _Path(__file__).resolve().parents[3]
_EXAMPLE = _REPO / "instances" / "example-workshop"


def _real_room(tmp_path, tables=("01", "02")):
    tpl = _load_template(_REPO / "templates" / "inscribe" / "template.toml", "workshop")
    room = _RoomReal(template=tpl, run_dir=tmp_path, tables=list(tables),
                     instance=_instance_mod.load(_EXAMPLE), token="t",
                     base_url="http://x", log=lambda line: None)
    room.start()
    return room, tpl


def test_held_seats_every_table_but_the_driver_seat_of_a_phone(tmp_path):
    room, tpl = _real_room(tmp_path)
    try:
        _launcher.setup_state(room, tpl, {"phase": "1", "seat": 1, "others": "held"},
                              ["01", "02"], "http://x")
        assert sorted(room.table("01").seats_payload()["connected"]) == [2, 3, 4, 5]
        assert sorted(room.table("02").seats_payload()["connected"]) == [1, 2, 3, 4, 5]
    finally:
        room.stop()


def test_held_desk_holds_the_driver_seat_too(tmp_path):
    # the reference desk frames show "seat already taken": every seat is held by another phone
    room, tpl = _real_room(tmp_path)
    try:
        url = _launcher.setup_state(room, tpl, {"phase": "1", "seat": 1, "page": "desk",
                                                "others": "held"}, ["01", "02"], "http://x")
        assert sorted(room.table("01").seats_payload()["connected"]) == [1, 2, 3, 4, 5]
        assert "/table/01/desk?t=" in url and "&on=" not in url
    finally:
        room.stop()


def test_frames_off_opens_the_desk_without_seat_frames(tmp_path):
    room, tpl = _real_room(tmp_path)
    try:
        url = _launcher.setup_state(room, tpl, {"phase": "0", "seat": 1, "page": "desk",
                                                "frames": "off"}, ["01"], "http://x")
        assert url.endswith("&on=")
    finally:
        room.stop()


def test_mic_pending_leaves_the_in_process_seats_ungranted(tmp_path):
    room, tpl = _real_room(tmp_path)
    try:
        _launcher.setup_state(room, tpl, {"phase": "0b", "seat": 1, "others": "held",
                                          "mic": "pending"}, ["01"], "http://x")
        payload = room.table("01").seats_payload()
        assert sorted(payload["connected"]) == [2, 3, 4, 5]      # the seats are held ...
        assert payload["mic"][1:] == [None, None, None, None]    # ... and none granted the mic
    finally:
        room.stop()


def _discussion_evals(tmp_path, setup):
    room, tpl = _real_room(tmp_path)
    sent = []
    try:
        def attach(url):
            conn = _Conn(lambda data: sent.append(_json.loads(data)) or True)
            room.table("01").connect(conn)
            room.table("01").on_text(conn, _json.dumps({"type": "hello", "seat": 1, "device": "d"}))
        _launcher.setup_state(room, tpl, setup, ["01"], "http://x", attach=attach)
        return [m for m in sent if m["type"] == "discussion_eval"]
    finally:
        room.stop()


def test_scenario_upto_withholds_the_cues_after_it(tmp_path):
    # kills the mutant "scenario always plays up to the phase": state 5 must not show the W-answers yet
    base = {"phase": "5", "seat": 1, "others": "connected"}
    assert _discussion_evals(tmp_path / "a", base)                       # the fixture's cue 5 shows them
    assert not _discussion_evals(tmp_path / "b", {**base, "scenario_upto": "4"})


def test_the_old_turn_key_is_refused(tmp_path):
    room, tpl = _real_room(tmp_path)
    try:
        with pytest.raises(ValueError):
            _launcher.setup_state(room, tpl, {"phase": "3", "seat": 1, "turn": "start"}, ["01"],
                                  "http://x")
    finally:
        room.stop()


def _turn_after(tmp_path, state: str) -> dict:
    import tomllib
    data = tomllib.loads((_REPO / "surfaces" / "inscribe_workshop" / "states.toml").read_text())
    room, tpl = _real_room(tmp_path, ("01",))
    try:
        _launcher.setup_state(room, tpl, data["setup"][state], ["01"], "http://x")
        return room.table("01").runtime.get("interview-round")._turns.turn_payload()
    finally:
        room.stop()


def test_listen_and_terms_end_on_the_next_turn_that_has_just_started(tmp_path):
    # the reference shows the NEXT speaker already up (turn 5 at `3-listen`, the lap-2 turn of the
    # first seat at `3-terms`), not the last answer still on screen
    listen = _turn_after(tmp_path, "phone-3-listen")
    assert (listen["state"], listen["person"]) == ("answering", "P5")
    terms = _turn_after(tmp_path, "phone-3-terms")
    assert (terms["state"], terms["person"]) == ("answering", "P1")


def test_every_page_of_a_checkpoint_ends_on_the_same_turn(tmp_path):
    # Reason: final review -- desk and god scripts of 3-listen / 3-terms still ended on `done`
    for page in ("desk", "god"):
        listen = _turn_after(tmp_path / page, f"{page}-3-listen")
        assert (listen["state"], listen["person"]) == ("answering", "P5"), page
        terms = _turn_after(tmp_path / page, f"{page}-3-terms")
        assert (terms["state"], terms["person"]) == ("answering", "P1"), page
