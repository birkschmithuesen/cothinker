"""`setup_state` (the design-gate launcher's state set-up) for the phone states that need a
logged-in table: the other four seats connected with their microphone allowed
and -- for the interview cue -- the first turn started once the driver's own phone
is attached (a phone that connects after the turn started is not sent it again)."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from shared import instance as instance_mod
from shared.templates import load_template
from surfaces.inscribe_workshop.__main__ import STATES, TEMPLATE_FORMAT, TEMPLATE_NAME, setup_state
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[1]
TABLES = ["01", "02", "03"]
SETUP = tomllib.loads(STATES.read_text(encoding="utf-8"))["setup"]


def _room(tmp_path):
    template = load_template(REPO / "templates" / TEMPLATE_NAME / "template.toml", TEMPLATE_FORMAT)
    room = Room(template=template, run_dir=tmp_path, tables=TABLES,
                instance=instance_mod.load(REPO / "instances" / "example-workshop"),
                token="t", base_url="http://x", log=lambda line: None)
    room.start()
    return room, template


@pytest.mark.parametrize("state", ["phone-0b", "phone-1", "phone-1b", "phone-3"])
def test_the_other_four_seats_are_logged_in_with_their_mic_allowed(tmp_path, state):
    room, template = _room(tmp_path)
    try:
        setup_state(room, template, SETUP[state], TABLES, "http://x")
        seats = room.table("01").seats_payload()
        assert seats["connected"] == [2, 3, 4, 5]
        assert seats["mic"] == [None, "allowed", "allowed", "allowed", "allowed"]
    finally:
        room.stop()


def test_phone_zero_and_the_other_tables_stay_untouched(tmp_path):
    room, template = _room(tmp_path)
    try:
        setup_state(room, template, SETUP["phone-0"], TABLES, "http://x")
        assert room.table("01").seats_payload()["connected"] == []
        # `others = "connected"` seats one table; `"held"` (every checkpoint state) seats them all
        setup_state(room, template, {"phase": "1", "seat": 1, "others": "connected"}, TABLES,
                    "http://x")
        assert room.table("02").seats_payload()["connected"] == []
    finally:
        room.stop()


def _phone(room, got):
    """The driver's own phone: seat 1, recording what the table sends it."""
    table = room.table("01")
    conn = Connection(lambda line: (got.append(json.loads(line)), True)[1])
    table.connect(conn)
    table.on_text(conn, json.dumps({"type": "hello", "seat": 1, "device": "d"}))
    return conn


def test_the_driver_phone_is_attached_before_the_cue_moves(tmp_path):
    room, template = _room(tmp_path)
    seen: list = []

    def attach(url: str) -> None:
        assert "/table/01/" in url and "seat=1" in url
        seen.append((room.current_phase(), room.table("01").seats_payload()["connected"]))

    try:
        setup_state(room, template, SETUP["phone-1"], TABLES, "http://x", attach=attach)
        # the other seats are in already, the cue has not moved: a phone on the table from the start
        assert seen == [("0", [2, 3, 4, 5])]
        assert room.current_phase() == "1"
    finally:
        room.stop()


def test_a_state_without_a_seated_table_never_attaches(tmp_path):
    room, template = _room(tmp_path)

    def attach(url: str) -> None:
        raise AssertionError("phone-0 opens its page itself")

    try:
        setup_state(room, template, SETUP["phone-0"], TABLES, "http://x", attach=attach)
    finally:
        room.stop()


def test_the_role_card_reaches_the_attached_phone(tmp_path):
    room, template = _room(tmp_path)
    got: list[dict] = []
    try:
        setup_state(room, template, SETUP["phone-1"], TABLES, "http://x",
                    attach=lambda url: _phone(room, got))
        cards = [m for m in got if m["type"] == "role_finding_card"]
        assert cards and cards[-1]["card"]["given"] == "Ada"
    finally:
        room.stop()


def test_the_interview_turn_starts_after_the_driver_phone_attached(tmp_path):
    room, template = _room(tmp_path)
    got: list[dict] = []
    try:
        setup_state(room, template, {**SETUP["phone-3"], "script": [{"turn": "start"}, {"pick": 1}]},
                    TABLES, "http://x", attach=lambda url: _phone(room, got))
        turns = [m for m in got if m["type"] == "turn"]
        assert turns and turns[-1]["state"] == "answering" and turns[-1]["person"] == "P1"
        questions = [m for m in got if m["type"] == "questions"]
        assert questions and questions[-1]["interviewee"] == "P1" and questions[-1]["options"]
        picked = [m for m in got if m["type"] == "picked"]       # the asker has chosen: P1 answers
        assert picked and picked[-1]["option_id"] == questions[-1]["options"][0]["id"]
    finally:
        room.stop()


def test_each_seat_gets_only_its_own_role_card(tmp_path):
    room, template = _room(tmp_path)
    table = room.table("01")
    logs: dict[int, list] = {1: [], 2: []}
    try:
        for seat in (1, 2):
            conn = Connection(lambda line, s=seat: (logs[s].append(json.loads(line)), True)[1])
            table.connect(conn)
            table.on_text(conn, json.dumps({"type": "hello", "seat": seat, "device": f"d{seat}"}))
        room.advance("0b", "setup")
        room.advance("1", "setup")
        cards = {s: [m["card"]["given"] for m in log if m["type"] == "role_finding_card"]
                 for s, log in logs.items()}
        assert cards == {1: ["Ada"], 2: ["Ben"]}
    finally:
        room.stop()


def test_the_desk_page_is_opened_first_and_its_five_seat_frames_hear_the_turn(tmp_path):
    room, template = _room(tmp_path)
    logs: dict[int, list] = {s: [] for s in range(1, 6)}

    def attach(url: str) -> None:
        assert "/table/01/desk" in url
        assert room.table("01").seats_payload()["connected"] == []      # the frames are the seats
        table = room.table("01")
        for seat in logs:
            conn = Connection(lambda line, s=seat: (logs[s].append(json.loads(line)), True)[1])
            table.connect(conn)
            table.on_text(conn, json.dumps({"type": "hello", "seat": seat, "device": f"f{seat}"}))

    try:
        setup_state(room, template, {**SETUP["desk-3"], "others": "desk",
                                     "script": [{"turn": "start"}, {"pick": 1}]},
                    TABLES, "http://x", attach=attach)
        for seat, log in logs.items():
            assert [m["state"] for m in log if m["type"] == "turn"][-1] == "answering", seat
    finally:
        room.stop()


def test_a_desk_state_before_the_interview_still_opens_the_page_first(tmp_path):
    room, template = _room(tmp_path)
    seen: list = []
    try:
        setup_state(room, template, SETUP["desk-1b"], TABLES, "http://x",
                    attach=lambda url: seen.append(room.current_phase()))
        assert seen == ["0"] and room.current_phase() == "1b"
    finally:
        room.stop()
