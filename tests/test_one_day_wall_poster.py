from __future__ import annotations

from fastapi.testclient import TestClient

from shared.surface import ViewIntent
from surfaces.external_display.app import create_app
from surfaces.external_display.display import ExternalDisplay
from surfaces.external_display.layout import default_layout
from surfaces.external_display.render import WallState, poster_view

PNG = b"\x89PNG\r\n\x1a\nfake"


def _vi(id_, kind, payload):
    return ViewIntent(id=id_, block="x", kind=kind, audience="room", payload=payload)


def test_poster_view_shape_and_fallbacks():
    full = poster_view("01", {"artefact": "poster-01.png", "title": "T", "w": 900, "h": 1200,
                              "version": 2})
    assert full == {"src": "/wall/poster/01?v=2", "w": 900, "h": 1200, "version": 2, "title": "T"}
    bare = poster_view("02", {"artefact": "poster-02.png"})
    assert bare == {"src": "/wall/poster/02?v=1", "w": 3, "h": 4, "version": 1, "title": ""}
    assert poster_view("01", {"title": "no artefact"}) is None
    assert poster_view("01", "junk") is None
    assert poster_view("01", {"artefact": "p.png", "w": -1, "h": True, "version": True})["w"] == 3


def test_group_poster_from_the_intent_and_none_without():
    wall = WallState(default_layout())
    intents = [_vi("table:01", "status", {"prologue": True}), _vi("table:02", "status", {}),
               _vi("poster:01", "artefact", {"artefact": "poster-01.png", "title": "T"})]
    groups = {g["table"]: g for g in wall.update(intents, now_ms=1)["groups"]}
    assert groups["01"]["poster"]["src"] == "/wall/poster/01?v=1"
    assert groups["02"]["poster"] is None


def test_wall_poster_route():
    display = ExternalDisplay(lambda: [], default_layout(),
                              poster_source=lambda nn: PNG if nn == "01" else None)
    client = TestClient(create_app(display, token="tok"))
    ok = client.get("/wall/poster/01?t=tok&v=1")
    assert ok.status_code == 200 and ok.headers["content-type"] == "image/png"
    assert ok.content == PNG
    assert client.get("/wall/poster/02?t=tok").status_code == 404       # no poster yet
    assert client.get("/wall/poster/01?t=bad").status_code == 404
    assert client.get("/wall/poster/ab?t=tok").status_code == 404
    plain = ExternalDisplay(lambda: [], default_layout())
    assert TestClient(create_app(plain, token="tok")).get("/wall/poster/01?t=tok").status_code == 404


def test_wall_poster_route_serves_only_two_digit_table_numbers():
    asked: list[str] = []

    def anything(nn):
        asked.append(nn)
        return PNG
    client = TestClient(create_app(ExternalDisplay(lambda: [], default_layout(),
                                                   poster_source=anything), token="tok"))
    assert client.get("/wall/poster/01?t=tok").status_code == 200
    for bad in ("1", "001", "ab", "1a", "a1"):
        assert client.get(f"/wall/poster/{bad}?t=tok").status_code == 404, bad
    assert asked == ["01"]
