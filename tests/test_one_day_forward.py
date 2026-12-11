"""Table block intents the wall draws reach the wall board (issue #344, spec §4.1)."""
from __future__ import annotations

import contextlib

from shared.surface import ViewIntent
from surfaces.external_display import room_source


def _vi(id_: str, kind: str = "status", audience: str = "room", payload=None) -> ViewIntent:
    return ViewIntent(id=id_, block="b", kind=kind, audience=audience, payload=payload or {"x": 1})


def test_forward_maps_the_three_ids_and_nothing_else():
    assert room_source.forward("01", _vi("graph:wall-themes", "graph")).id == "themes:01"
    assert room_source.forward("01", _vi("poster:01", "artefact")).id == "poster:01"
    assert room_source.forward("02", _vi("feedback-round:status")).id == "feedback:02"
    assert room_source.forward("01", _vi("poster:02", "artefact")) is None   # another table's
    assert room_source.forward("01", _vi("sort:pairs")) is None
    assert room_source.forward("01", _vi("graph:wall-themes", "graph", "person:P1")) is None
    kept = room_source.forward("01", _vi("graph:wall-themes", "graph", payload={"themes": []}))
    assert (kept.kind, kept.audience, kept.payload) == ("graph", "room", {"themes": []})


class _Board:
    def __init__(self, intents):
        self._intents = intents

    def current(self):
        return list(self._intents)


class _Runtime:
    def __init__(self, intents):
        self.intents = _Board(intents)
        self._lock = contextlib.nullcontext()


class _Seats:
    roles: dict = {}

    def seats_payload(self, **kw):
        return {"connected": [], "mic": []}


class _Wire:
    step = None
    past_role_finding = False


class _Table:
    def __init__(self, intents):
        self.runtime = _Runtime(intents)
        self.seats = _Seats()
        self.wire = _Wire()


class _Room:
    base_url = None
    small_tables = False

    def __init__(self, tables):
        self.room_runtime = _Runtime([])
        self.tables = tables

    def token_for(self, nn):
        return "t"

    def short_token(self, nn):
        return "T"


def test_room_intents_carry_forwarded_table_intents():
    room = _Room({"01": _Table([_vi("graph:wall-themes", "graph"), _vi("sort:pairs")]),
                  "02": _Table([_vi("poster:02", "artefact")])})
    ids = [i.id for i in room_source.room_intents(room)]
    assert "themes:01" in ids and "poster:02" in ids
    assert "sort:pairs" not in ids and "graph:wall-themes" not in ids


def _terms(room, nn="01"):
    got = [i for i in room_source.room_intents(room) if i.id == f"terms:{nn}"]
    return got[0].payload["terms"] if got else None


def _confirmed(words):
    return _vi("words-confirmed", payload={"confirmed": words})


_THEMES = _vi("graph:wall-themes", "graph", payload={"input_ids": ["lake", "bridge"]})


def test_confirmed_words_win_over_the_theme_input_ids_with_persons_and_mentions():
    words = [{"word": "river", "mentions": 3, "persons": ["P1", "P2"], "confirmed": True},
             {"word": "shore", "mentions": 5, "persons": ["P3"], "confirmed": True}]
    room = _Room({"01": _Table([_THEMES, _confirmed(words)])})
    assert _terms(room) == [{"term": "river", "persons": ["P1", "P2"], "mentions": 3},
                            {"term": "shore", "persons": ["P3"], "mentions": 5}]


def test_a_confirmed_word_without_mentions_counts_once_and_bad_persons_are_dropped():
    room = _Room({"01": _Table([_confirmed([{"word": "river", "persons": ["P1", 7, None]},
                                            {"word": "shore", "mentions": "many"}])])})
    assert _terms(room) == [{"term": "river", "persons": ["P1"], "mentions": 1},
                            {"term": "shore", "persons": [], "mentions": 1}]


def test_malformed_confirmed_payloads_fall_back_to_the_theme_input_ids():
    fallback = [{"term": "lake", "persons": [], "mentions": 1},
                {"term": "bridge", "persons": [], "mentions": 1}]
    for bad in ({"confirmed": "river"}, {"confirmed": None}, {"other": 1},
                {"confirmed": []},
                {"confirmed": [{"word": 5}, {"word": "  "}, "river", {"mentions": 2}]}):
        room = _Room({"01": _Table([_vi("words-confirmed", payload=bad), _THEMES])})
        assert _terms(room) == fallback, bad


def test_malformed_confirmed_words_are_skipped_but_valid_ones_stay():
    room = _Room({"01": _Table([_confirmed([{"word": 5}, {"word": " "}, "x",
                                            {"word": "river", "mentions": 2, "persons": ["P1"]}]),
                                _THEMES])})
    assert _terms(room) == [{"term": "river", "persons": ["P1"], "mentions": 2}]


def test_no_terms_intent_without_confirmed_words_or_theme_ids():
    room = _Room({"01": _Table([_vi("words-confirmed", payload={"confirmed": [{"word": 5}]})])})
    assert _terms(room) is None


def test_the_running_turn_lights_its_speaker():
    turn = _vi("turn", payload={"state": "answering", "person": "P2"})
    room = _Room({"01": _Table([turn])})
    table = next(i for i in room_source.room_intents(room) if i.id == "table:01")
    # mutant killed: no `speaking` (no lit person on the wall)
    assert table.payload["speaking"] == "P2"
    idle = _Room({"01": _Table([_vi("turn", payload={"state": "ready", "person": "P2"})])})
    table = next(i for i in room_source.room_intents(idle) if i.id == "table:01")
    assert "speaking" not in table.payload
    assert room_source.table_speaker([_vi("turn", audience="person:P2",
                                          payload={"state": "answering", "person": "P2"})]) is None
