# CoThinker — InScribe production monitor: times carry the date
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: "As of", the Log's lines and the bot table show date and
time (`[*.monitor] date_time`), as the original build did.

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_times.py
"""
from __future__ import annotations

import dataclasses
import time

from fastapi.testclient import TestClient

from surfaces.inscribe_production import dashboard, page
from surfaces.inscribe_production.progress import GroupProgress

AT = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))


def _progress() -> GroupProgress:
    return GroupProgress(
        group_id="group-a", number=2, total=7, phase_name="Questions", interviews=[],
        terms=[], questions=[],
        phase_changes=[{"from": "terms", "to": "questions", "cause": "test", "at": AT}],
        tool_calls=[{"tool": "note", "block": "demo", "ok": True, "at": AT}],
        bot={"role": "main", "model": None, "last_change": AT}, last_activity=AT)


def _html() -> str:
    return dashboard.monitor_html([_progress()], page.page_text("en")["monitor"], "x")


def test_as_of_carries_date_and_time(make_host):
    host = make_host()
    body = TestClient(dashboard.create_app(host, clock=lambda: AT)).get("/dashboard/operator-token").text
    assert "As of 2026-12-07 14:05" in body


def test_last_activity_in_the_log_carries_the_date():
    html = dashboard.monitor_html([dataclasses.replace(_progress(), last_activity=AT)],
                                  page.page_text("en")["monitor"], "x")
    assert "<span>Last activity: 2026-12-07 14:05</span>" in html


def test_the_bot_table_carries_the_date():
    assert "<td>2026-12-07 14:05</td>" in _html()


def _html_de() -> str:
    return dashboard.monitor_html([_progress()], page.page_text("de")["monitor"], "x", language="de")


def test_german_bot_table_timestamp_has_no_separator():
    assert "<td>07.12.2026 14:05</td>" in _html_de()


def test_german_last_activity_has_no_separator():
    html = dashboard.monitor_html([dataclasses.replace(_progress(), last_activity=AT)],
                                  page.page_text("de")["monitor"], "x", language="de")
    assert "<span>zuletzt: 07.12.2026 14:05</span>" in html
