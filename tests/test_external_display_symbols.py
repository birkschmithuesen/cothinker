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
