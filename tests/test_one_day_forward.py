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
