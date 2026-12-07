from __future__ import annotations

from shared.surface import ViewIntent
from surfaces.inscribe_workshop import wire
from surfaces.inscribe_workshop.wire import TableWire

PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def _vi(id_, kind, payload):
    return ViewIntent(id=id_, block="x", kind=kind, audience="room", payload=payload)


def _wire(nn="01", at="5"):
    w = TableWire(nn, PHASES, start_from_desk=False)
    w.on_intent(_vi("phase:bar", "status", {"current": at, "phases": [{"id": p} for p in PHASES]}))
    return w


ROW = {"w": "who", "status": "standing", "bold": ["a keeper"], "struck": [], "open": [],
       "replaced": []}


def _types(msgs):
    return {t: p for t, p in msgs}


def test_discussion_eval_from_condense_discussion():
    got = _types(_wire().on_intent(_vi("condense:discussion", "artefact",
                                       {"mode": "discussion", "points": [ROW, "junk"]})))
    assert got["discussion_eval"] == {"rows": [ROW], "busy": False}


def test_poster_gives_release_and_mic_off():
    got = _types(_wire(at="6").on_intent(_vi("poster:01", "artefact", {
        "artefact": "poster-01.png", "title": "The Lake", "w": 900, "h": 1200, "version": 2})))
    assert got["release"] == {"state": "released", "mode": "auto", "version": 2, "quote": None,
                              "released_at": 2}
    assert got["mic_off"] == {"title": "The Lake", "title_status": "ok"}
    untitled = _types(_wire(at="6").on_intent(_vi("poster:01", "artefact", {"artefact": "p.png"})))
    assert untitled["mic_off"] == {"title": "", "title_status": "none"}
    assert _wire(at="6").on_intent(_vi("poster:01", "artefact", {"title": "no file"})) == []


def test_feedback_keywords():
    got = _types(_wire(at="8").on_intent(_vi("feedback-round:status", "status", {
        "active": True, "round": 1, "seats": {}, "keywords": ["lantern", 3, "map"]})))
    assert got["feedback_keywords"] == {"items": ["lantern", "map"]}


def test_talk_share_keeps_this_tables_seats_only():
    payload = {"seconds": {"01:P1": 42.04, "01:P2": 18, "02:P1": 5, "bad": 1, "01:Px": 2},
               "average_seconds": 21.66, "participants": 3}
    got = _types(_wire("01", "8").on_intent(_vi("talk:feedback", "status", payload)))
    assert got["feedback_talk_share"] == {"seats": {"1": 42.0, "2": 18.0},
                                          "average_seconds": 21.7, "participants": 3}


def test_new_types_are_unique_and_known_to_no_surface_type():
    types = [r.type for r in wire.WIRE]
    for t in ("discussion_eval", "release", "mic_off", "feedback_keywords", "feedback_talk_share"):
        assert types.count(t) == 1
