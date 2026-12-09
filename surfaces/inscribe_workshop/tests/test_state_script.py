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
