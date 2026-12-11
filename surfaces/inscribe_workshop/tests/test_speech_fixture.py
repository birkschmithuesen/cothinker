from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared import instance as instance_mod
from surfaces.inscribe_workshop import speech_fixture
from surfaces.inscribe_workshop.speech_fixture import parse

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"
KEYS = {"q3-turn1", "q3-turn2", "q3-turn3", "q3-turn4", "q3-turn5", "q3-turn3-partial",
        "q5-discussion", "prologue-writing"}


class _Table:
    def __init__(self, log):
        self.log = log

    def handle_block_output(self, payload):
        self.log.append(("block_output", payload["from"]))


class _Room:
    def __init__(self):
        self.log = []

    def feed_final(self, nn, final):
        self.log.append(("final", nn, final["speaker"], final["text"]))

    def inject(self, intent, nn=None):
        self.log.append(("intent", nn, intent.id, intent.block))

    def table(self, nn):
        return _Table(self.log)


def test_play_sends_each_entry_through_its_entry_point_in_order():
    fx = parse({"k": [{"table": "01", "final": {"speaker": "P2", "text": "a lantern"}},
                      {"table": "01", "intent": {"id": "words-confirmed", "block": "capture-terms",
                                                 "payload": {"confirmed": []}}},
                      {"table": "01", "block_output": {"from": "capture-bullets", "kind": "bullet"}}]})
    room = _Room()
    fx.play(room, "k")
    assert room.log == [("final", "01", "P2", "a lantern"),
                        ("intent", "01", "words-confirmed", "capture-terms"),
                        ("block_output", "capture-bullets")]


@pytest.mark.parametrize("bad", [
    [], {"k": {}}, {"k": [{"final": {"speaker": "P1", "text": "x"}}]},          # no table
    {"k": [{"table": "01"}]},                                                   # no entry point
    {"k": [{"table": "01", "final": {"text": "x"}}]},                           # final without speaker
    {"k": [{"table": "01", "intent": {"payload": {}}}]},                        # intent without id
    {"k": [{"table": "01", "final": {"speaker": "P1", "text": "x"}, "intent": {"id": "a", "payload": {}}}]},
])
def test_parse_refuses_malformed_fixtures(bad):
    with pytest.raises(ValueError):
        parse(bad)


def test_an_unknown_key_raises_at_play():
    with pytest.raises(ValueError):
        parse({"k": []}).play(_Room(), "missing")


def test_the_example_instance_ships_every_key_the_states_use():
    fx = speech_fixture.load(instance_mod.load(EXAMPLE))
    assert fx is not None and KEYS <= set(fx.entries)


def test_an_instance_without_the_file_has_none(tmp_path):
    class _Inst:
        root = tmp_path
    assert speech_fixture.load(_Inst()) is None
    assert speech_fixture.load(None) is None


def test_example_fixture_is_valid_json_with_invented_tables_only():
    data = json.loads((EXAMPLE / "fixtures" / "workshop-speech.json").read_text(encoding="utf-8"))
    tables = {e["table"] for entries in data.values() for e in entries}
    assert tables <= {"01", "02", "03"}
