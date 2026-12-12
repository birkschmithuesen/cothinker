# surfaces/inscribe_production/tests/test_display_face.py
# CoThinker — InScribe production surface: the display face on the group pages (ADR 0036)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_display_face.py

The group page and the guide must ship the Unbounded `@font-face` and
`--ct-font-display`, and the files they name must be served next to the page.
"""
from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module

TOKEN = "tok-a"
PAGES = ["/", "/guide"]


@pytest.fixture
def client(make_host):
    host = make_host()
    host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host))


def _font_names(body: str) -> list[str]:
    return sorted(set(re.findall(r'url\(["\']?fonts/([a-z0-9-]+\.woff2)["\']?\)', body)))


@pytest.mark.parametrize("path", PAGES)
def test_page_ships_the_unbounded_face_and_the_display_token(client, path):
    r = client.get(f"/g/{TOKEN}{path}")
    assert r.status_code == 200
    assert re.search(r"@font-face\s*\{[^}]*font-family:\s*[\"']?Unbounded", r.text)
    assert re.search(r"--ct-font-display:[^;]*Unbounded", r.text)


@pytest.mark.parametrize("path", PAGES)
def test_fonts_named_by_the_page_resolve_under_the_group_route(client, path):
    names = _font_names(client.get(f"/g/{TOKEN}{path}").text)
    assert names
    for name in names:
        r = client.get(f"/g/{TOKEN}/fonts/{name}")
        assert r.status_code == 200, name
        assert r.content


def test_font_route_refuses_traversal_and_unknown_names(client):
    assert client.get(f"/g/{TOKEN}/fonts/..%2Fapp.py").status_code == 404
    assert client.get(f"/g/{TOKEN}/fonts/missing.woff2").status_code == 404
