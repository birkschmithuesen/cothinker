# CoThinker — InScribe production surface: a second phone sees the open interview
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""An interview started on another phone: this phone's page says it is not
recording and offers to record here (issue #358, the original's
`3__chat_interview__recording-on`).

python3 -m pytest -q surfaces/inscribe_production/tests/test_foreign_phone_chromium.py
"""
from __future__ import annotations

import json
import urllib.request

from surfaces.inscribe_production import page
# The pause test's server: a group on the real interview-round block with its
# own speech engine, so `chat/state` reports the interview another phone
# started. Only the fixture is imported (pytest finds it by name), no test.
from surfaces.inscribe_production.tests.test_interview_pause_chromium import group_server  # noqa: F401

WAIT = 15000


def _start_interview_elsewhere(group_server) -> None:
    request = urllib.request.Request(
        f"{group_server.group_url}chat/interview", data=json.dumps({"an": True}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=5) as answer:
        assert answer.status == 202


def test_a_second_phone_sees_the_open_interview(chromium, group_server):  # noqa: F811
    group_server.goto_phase("interviews")
    _start_interview_elsewhere(group_server)
    text = page.page_text("en")["js_chat"]
    context = chromium.new_context(permissions=["microphone"])
    browser_page = context.new_page()
    try:
        browser_page.goto(group_server.group_url)
        browser_page.wait_for_function(
            "t => document.querySelector('#interview').textContent.trim() === t",
            arg=text["interview_fremd"], timeout=WAIT)
        assert browser_page.locator("#interview").get_attribute("data-fremd") == "1"
        assert browser_page.locator("#interview-pause").inner_text().strip() == text["interview_hier"]
    finally:
        context.close()
