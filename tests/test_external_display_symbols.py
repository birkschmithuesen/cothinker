# CoThinker — surfaces/external_display: object symbols as an instance option
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_external_display_symbols.py

Seat symbols are an instance option: an instance that ships
`content/external-display/icons/icon-object-<n>.svg` plus `content/object_icons.json`
gets them in its seat markers; one without gets plain coloured markers."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from shared.instance import load as load_instance
from surfaces.external_display.app import create_app
from surfaces.external_display.display import ExternalDisplay
from surfaces.external_display.layout import default_layout

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "external_display_symbols"
EXAMPLE = REPO / "instances" / "example-workshop"
TOKEN = "symbols-token"


def _client(root: Path, logged: list) -> TestClient:
    instance = load_instance(root)
    icons = instance.root / "content" / "external-display" / "icons"
    shown = ExternalDisplay(None, default_layout())
    return TestClient(create_app(shown, token=TOKEN, instance=instance, icons_dir=icons,
                                 log=logged.append))


def test_fixture_instance_serves_its_two_symbols():
    client = _client(FIXTURE, [])
    for n in (0, 1):
        reply = client.get(f"/floor/static/icons/icon-object-{n}.svg")
        assert reply.status_code == 200
        assert reply.headers["content-type"] == "image/svg+xml"
        assert "<svg" in reply.text


def test_missing_icon_of_a_shipped_mapping_is_logged_once_at_start():
    logged: list = []
    client = _client(FIXTURE, logged)
    client.get("/floor/static/icons/icon-object-2.svg")
    client.get("/floor/static/icons/icon-object-2.svg")
    assert len(logged) == 1
    assert "icon-object-2.svg" in logged[0]
    assert "icon-object-0.svg" not in logged[0] and "icon-object-1.svg" not in logged[0]


def test_example_instance_stays_plain_and_silent():
    logged: list = []
    client = _client(EXAMPLE, logged)
    assert client.get("/floor/static/icons/icon-object-0.svg").status_code == 404
    assert logged == []


def test_the_mic_badge_icon_is_served_without_an_instance_icon_folder():
    # mutant killed: the wall's and floor's mic badge fetch 404s and draws a broken-image
    # placeholder (the cue 5 port loss of #382: the original shows a green microphone)
    for root in (EXAMPLE, FIXTURE):
        client = _client(root, [])
        for url in ("/wall/static/icon-mic.svg", "/floor/static/icons/icon-mic.svg"):
            reply = client.get(url)
            assert reply.status_code == 200, url
            assert reply.headers["content-type"] == "image/svg+xml"
            assert "<svg" in reply.text
    # the fallback is the mic only: a seat symbol the instance does not ship stays plain
    assert _client(EXAMPLE, []).get("/floor/static/icons/icon-object-0.svg").status_code == 404


def test_an_instance_mic_icon_wins_over_the_shared_one(tmp_path):
    icons = tmp_path / "content" / "external-display" / "icons"
    icons.mkdir(parents=True)
    (icons / "icon-mic.svg").write_text("<svg id='own'/>", encoding="utf-8")
    shown = ExternalDisplay(None, default_layout())
    client = TestClient(create_app(shown, token=TOKEN, icons_dir=icons))
    assert "own" in client.get("/wall/static/icon-mic.svg").text
