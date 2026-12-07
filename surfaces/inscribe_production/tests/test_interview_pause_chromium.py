# CoThinker — InScribe production surface: pause and continue are client-only
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_interview_pause_chromium.py"""
from __future__ import annotations

import pytest

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture
from surfaces.inscribe_production.audio import AudioHub
from surfaces.inscribe_production.design_gate import FixtureEngine
from surfaces.inscribe_production.tests.conftest import TOKEN, GroupServer

WAIT = 15000


@pytest.fixture
def group_server(make_host):
    """A group on the real interview-round block: the server reports the mode,
    so the phone's closing command is posted instead of dropped as overtaken."""
    from surfaces.contract.check import _ServerThread

    host = make_host(load=fixture.fixture_loader(), llm_for=lambda package: fixture.FixtureLlm())
    group = host.start_group("group-a", TOKEN, language="en")
    # An engine of our own: the default hub reads SPEECHMATICS_API_KEY and answers the
    # phone's upload with a 500 without it, which would hold the closing command back.
    hub = AudioHub(host, engine_factory=lambda speakers: FixtureEngine(), log=lambda m: None)
    server = _ServerThread(app_module.create_app(host, audio_hub=hub, stream_idle_s=0.1, stream_tick_s=0.01))
    yield GroupServer(server.start(), host, group)
    server.stop()


def test_start_pause_continue_stop(chromium, group_server):
    group_server.goto_phase("interviews")
    context = chromium.new_context(permissions=["microphone"])
    page = context.new_page()
    posts = []
    trail = []                                             # every chat request and answer, for a failure message
    page.on("request", lambda r: posts.append(r.url) if r.method == "POST" and r.url.endswith("/chat/interview") else None)
    page.on("request", lambda r: trail.append(f"{r.method} {r.url.rsplit('/', 1)[-1]}") if "/chat/" in r.url else None)
    page.on("response", lambda r: trail.append(f"  -> {r.status} {r.url.rsplit('/', 1)[-1]}") if "/chat/" in r.url else None)

    def why() -> str:
        button = page.evaluate("JSON.stringify(document.querySelector('#interview').dataset)")
        return f"button {button}; chat requests:\n" + "\n".join(trail)

    try:
        page.goto(group_server.group_url)
        page.locator("#interview").wait_for(state="visible", timeout=WAIT)
        assert page.locator("#interview").text_content().strip().endswith("Start interview")
        page.click("#interview")
        page.wait_for_selector('#interview[data-laeuft="1"]', timeout=WAIT)
        for _ in range(WAIT // 100):                       # the start command is queued, then posted
            if posts:
                break
            page.wait_for_timeout(100)
        started = len(posts)
        assert started == 1, why()
        page.click("#interview-pause")
        page.wait_for_selector('#interview[data-pausiert="1"]', timeout=WAIT)
        page.click("#interview-pause")                     # the same button continues
        page.wait_for_selector('#interview[data-pausiert="0"]', timeout=WAIT)
        assert len(posts) == started, why()                # pause and continue post nothing
        page.click("#interview-beenden")
        page.wait_for_function("document.querySelector('#interview').dataset.laeuft !== '1'", timeout=WAIT)
        for _ in range(WAIT // 100):                       # the stop command is queued, then posted
            if len(posts) > started:
                break
            page.wait_for_timeout(100)
        assert len(posts) >= started + 1, why()
    finally:
        context.close()
