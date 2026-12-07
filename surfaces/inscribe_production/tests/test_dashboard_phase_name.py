# CoThinker — InScribe production surface: phase names on the monitor and the page
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_dashboard_phase_name.py"""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import dashboard

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
PHASES = [p for p in TEMPLATE["phases"] if p["format"] == "production"]


@pytest.mark.parametrize("number,phase", list(enumerate(PHASES, 1)), ids=[p["id"] for p in PHASES])
def test_monitor_card_names_the_phase_from_the_template(make_host, number, phase):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.advance(phase["id"], "test")
    body = TestClient(dashboard.create_app(host)).get("/dashboard/operator-token").text
    assert f'<p class="monitor-act">Act {number}/{len(PHASES)} · {phase["titles"]["en"]}</p>' in body


def test_group_page_labels_every_phase_with_its_name(make_host):
    from surfaces.inscribe_production import app as group_app

    host = make_host()
    host.start_group("group-a", "link-a", language="en")
    page = TestClient(group_app.create_app(host)).get("/g/link-a/").text
    for phase in PHASES:
        assert phase["titles"]["en"] in page
