"""What seat 1 of table 01 receives on connect at cues 2, 4, 5, 6, 7, 8 of the example
instance's fixture scenario (issue #344): the messages the phone renders into the
interstitial, the W-answers, prologue + poster, and talk time + terms."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared.instance import load as load_instance
from shared.templates import load_template
from surfaces.external_display.display import token_colours
from surfaces.inscribe_workshop.__main__ import setup_state
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "instances" / "example-workshop"
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"
SCENARIO = json.loads((EXAMPLE / "fixtures" / "one-day.json").read_text(encoding="utf-8"))


def _connect(tmp_path, cue: str) -> list[dict]:
    instance = load_instance(EXAMPLE)
    template = load_template(TEMPLATE, "workshop")
    room = Room(template=template, run_dir=tmp_path, tables=("01", "02", "03"), instance=instance,
                token="tok", base_url="https://phone.example.org", log=lambda line: None)
    room.start()
    try:
        setup_state(room, template, {"phase": cue, "seat": 1}, ["01", "02", "03"],
                    "https://phone.example.org")
        got: list[dict] = []
        conn = Connection(lambda data: got.append(json.loads(data)) or True)
        table = room.table("01")
        table.connect(conn)
        table.on_text(conn, json.dumps({"type": "hello", "seat": 1}))
        return got
    finally:
        room.stop()


def _last(msgs, typ):
    found = [m for m in msgs if m["type"] == typ]
    return found[-1] if found else None


COLOURS = token_colours(load_instance(EXAMPLE))


@pytest.mark.parametrize("cue,key,token", [("2", "room.crossing", "transition-1"),
                                           ("4", "room.envision", "transition-2"),
                                           ("7", "room.return", "transition-3")])
def test_transition_interstitial(tmp_path, cue, key, token):
    mode = _last(_connect(tmp_path, cue), "room_mode")
    assert (mode["mode"], mode["label_key"], mode["colour"]) == ("transition", key, COLOURS[token])


def test_cue5_w_answers(tmp_path):
    msgs = _connect(tmp_path, "5")
    assert _last(msgs, "step")["step"] == "sort"
    assert _last(msgs, "room_mode")["mode"] == "work"
    want = SCENARIO["cues"]["5"]["tables"]["01"]["condense:discussion"]["points"]
    assert _last(msgs, "discussion_eval") == {**_last(msgs, "discussion_eval"),
                                              "rows": want, "busy": False}


def test_cue6_prologue_and_poster(tmp_path):
    msgs = _connect(tmp_path, "6")
    assert _last(msgs, "step")["step"] == "prologue"
    scene = _last(msgs, "scene_state")
    assert scene["state"] == "ready" and scene["prologue"]["lines"]
    assert _last(msgs, "release")["state"] == "released"
    assert _last(msgs, "mic_off")["title"] == "The Lake Keeps Its Names"


def test_cue8_talk_time_and_terms(tmp_path):
    msgs = _connect(tmp_path, "8")
    assert _last(msgs, "step")["step"] == "feedback"
    assert _last(msgs, "feedback_keywords")["items"] == ["lantern", "bridge", "quiet"]
    share = _last(msgs, "feedback_talk_share")
    assert share["seats"] == {"1": 42.0, "2": 18.0} and share["average_seconds"] == 30.0
