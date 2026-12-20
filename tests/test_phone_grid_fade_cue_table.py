"""The phone's `grid_fade` flag on the layout cue-table path (issue #389).

An instance whose layout cue table marks the transition at the `grid_hidden` milestone with a
label other than `room.timeTravel` (the example workshop: cue 2, `room.crossing`) must still
tell the phone to ride the grid: on the live `room_mode` event, in `room.room_mode()` and in
the hello replay. A transition elsewhere (cue 4, `room.envision`) must not carry the flag.
"""
from __future__ import annotations

import json
from pathlib import Path

from shared.instance import load as load_instance
from shared.templates import load_template
from surfaces.external_display.layout import load_layout
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"
EXAMPLE = REPO / "instances" / "example-workshop"
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def _room(tmp_path) -> Room:
    room = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path, tables=("01",),
                instance=load_instance(EXAMPLE), token="tok",
                base_url="https://phone.example.org", clock=lambda: 1700000000.0,
                log=lambda line: None)
    room.start()
    return room


def _to(room: Room, cue: str) -> None:
    for step in PHASES[1:PHASES.index(cue) + 1]:
        room.advance(step, "operator")


def _phone(room: Room) -> list[dict]:
    got: list[dict] = []
    conn = Connection(lambda data: got.append(json.loads(data)) or True)
    table = room.table("01")
    table.connect(conn)
    return got


def _hello(room: Room) -> list[dict]:
    got: list[dict] = []
    conn = Connection(lambda data: got.append(json.loads(data)) or True)
    table = room.table("01")
    table.connect(conn)
    table.on_text(conn, json.dumps({"type": "hello", "seat": 1}))
    return got


def _modes(msgs: list[dict]) -> list[dict]:
    return [m for m in msgs if m["type"] == "room_mode"]


def test_the_layout_marks_a_non_time_travel_label_at_the_grid_hidden_milestone():
    layout = load_layout(load_instance(EXAMPLE))
    cue = layout.cue_for(layout.milestone("grid_hidden"))
    assert cue["room_mode"]["label_key"] == "room.crossing"      # the premise of #389


def test_the_cue_table_grid_milestone_carries_grid_fade_live_in_room_mode_and_on_hello(tmp_path):
    room = _room(tmp_path)
    _to(room, "1b")
    live = _phone(room)
    room.advance("2", "operator")
    sent = _modes(live)[-1]
    assert (sent["mode"], sent["label_key"]) == ("transition", "room.crossing")
    assert sent["grid_fade"] is True
    assert room.room_mode()["grid_fade"] is True
    again = _modes(_hello(room))[-1]                              # hello / reconnect replay
    assert (again["label_key"], again["grid_fade"]) == ("room.crossing", True)
    room.stop()


def test_a_cue_table_transition_off_the_grid_milestone_carries_no_grid_fade(tmp_path):
    room = _room(tmp_path)
    _to(room, "3")
    live = _phone(room)
    room.advance("4", "operator")
    sent = _modes(live)[-1]
    assert (sent["mode"], sent["label_key"]) == ("transition", "room.envision")
    assert "grid_fade" not in sent
    assert "grid_fade" not in room.room_mode()
    assert "grid_fade" not in _modes(_hello(room))[-1]
    room.stop()
