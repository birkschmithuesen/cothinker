# CoThinker — the station reference page in headless Chromium (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/quote_wall/tests/test_station_chromium.py

The page runs against the contract's fixture mode (chain H's models) on one
origin, as the host serves it (`/pages/station/`). Actions are captured by
Playwright route interception; the microphone is replaced by the page's test
seam `window.__stationOpenMic`."""
from __future__ import annotations

import asyncio
import re
import threading
import time
from pathlib import Path

import pytest
from fastapi.staticfiles import StaticFiles

from surfaces.contract.app import create_app
from surfaces.contract.check import _ServerThread
from surfaces.contract.fixtures import Frame
from surfaces.contract.fixtures.quote_wall import build_frames
from surfaces.contract.player import ScenarioPlayer
from surfaces.contract.quote_wall import QuoteWallIntent

STATIC = Path(__file__).resolve().parents[1] / "static"
FORBIDDEN = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|font-family:\s*+(?!var\()"
    r"|(?<![\w.-])(?!1px\b)\d*\.?\d+(?:px|rem|em|pt|vh|vw)\b")
FAKE_MIC = """
window.__stationOpenMic = async (onPcm) => {
  const timer = setInterval(() => onPcm(new Uint8Array(3200).buffer), 100);
  window.__micOpen = true;
  return { stop() { clearInterval(timer); } };
};
"""

_frames = build_frames()
IDLE = _frames[0].snapshot.quote_wall.station
NAME = IDLE.model_copy(update={"phase": "name", "question_id": "q1"})
SPEAK = NAME.model_copy(update={"phase": "speak", "crew": "BLUE"})
POSTER = _frames[2].snapshot.quote_wall.station


class GatedPlayer(ScenarioPlayer):
    """Plays the first frame at once and every later frame only after `gate` is set,
    so a test releases a frame on a real condition instead of after a wall-clock delay."""

    def __init__(self, frames, initial_snapshot, gate: threading.Event):
        super().__init__(frames, initial_snapshot)
        self._gate = gate

    async def run(self) -> None:
        for i, frame in enumerate(self._frames):
            if i:
                await asyncio.to_thread(self._gate.wait)
            self.snapshot = frame.snapshot
            for intent in frame.view_intents:
                await self._publish(intent)


def literals(css: str) -> list[str]:
    return [m.group(0) for m in FORBIDDEN.finditer(re.sub(r"/\*.*?\*/", "", css, flags=re.S))]


def frames_with(*stations, delays=None):
    base = _frames[0].snapshot
    out = []
    for i, station in enumerate(stations):
        qw = base.quote_wall.model_copy(update={"station": station})
        out.append(Frame(delay_s=delays[i] if delays else 0.0, snapshot=base.model_copy(update={"quote_wall": qw}),
                         view_intents=[QuoteWallIntent(**qw.model_dump())]))
    return out


@pytest.fixture
def station():
    sync_api = pytest.importorskip("playwright.sync_api")
    servers = []
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"chromium unavailable: {exc}")

        def open_page(frames, gate=None):
            player = GatedPlayer(frames, frames[0].snapshot, gate) if gate else ScenarioPlayer(frames, frames[0].snapshot)
            app = create_app(player)
            app.mount("/pages/station", StaticFiles(directory=STATIC), name="station")
            server = _ServerThread(app)
            servers.append(server)
            base = server.start()
            page = browser.new_page()
            page.add_init_script(FAKE_MIC)
            posted = []

            def capture(route):
                posted.append(route.request.post_data_json)
                route.fulfill(status=202, json={"accepted": True})

            page.route("**/station/actions", capture)
            page.goto(f"{base}/pages/station/station.html?api=/")
            page.wait_for_selector("html[data-phase]")
            return page, posted

        yield open_page
        browser.close()
    for server in servers:
        server.stop()


def wait_posted(posted, timeout_s=5.0):
    end = time.monotonic() + timeout_s
    while not posted and time.monotonic() < end:
        time.sleep(0.05)
    return posted


@pytest.mark.reaches("M-station-choose-question")
def test_choose_shows_one_button_per_question(station):
    page, _ = station(frames_with(IDLE))
    assert page.eval_on_selector_all("#questions button", "bs => bs.map(b => b.dataset.option)") == ["q1", "q2", "q3"]


def test_tapping_a_question_posts_a_choose_action(station):
    page, posted = station(frames_with(IDLE))
    page.click('#questions button[data-option="q2"]')
    assert wait_posted(posted) == [{"kind": "choose", "intent_id": "station:question", "option": "q2"}]


def test_the_keyboard_types_into_the_crew_field(station):
    page, _ = station(frames_with(NAME))
    for key in "BLUE":
        page.click(f'#keyboard button[data-key="{key}"]')
    assert page.input_value("#crew") == "BLUE"


def test_the_crew_field_stops_at_the_limit(station):
    page, _ = station(frames_with(NAME))
    for _ in range(30):
        page.click('#keyboard button[data-key="A"]')
    assert len(page.input_value("#crew")) == 24


@pytest.mark.reaches("M-station-enter-name")
def test_ok_posts_the_crew_name(station):
    page, posted = station(frames_with(NAME))
    for key in "BLUE":
        page.click(f'#keyboard button[data-key="{key}"]')
    page.click("#crew-ok")
    assert wait_posted(posted) == [{"kind": "edit", "intent_id": "station:crew", "text": "BLUE"}]


@pytest.mark.reaches("M-station-ready-to-record")
def test_start_posts_a_record_tap(station):
    page, posted = station(frames_with(SPEAK))
    page.click("#record")
    assert wait_posted(posted) == [{"kind": "tap", "intent_id": "station:record", "target": "record",
                                    "payload": {"op": "start"}}]


@pytest.mark.reaches("M-station-offline-will-send-later")
def test_an_unreachable_audio_socket_shows_offline_will_be_sent_later(station):
    recording = SPEAK.model_copy(update={"recording": True, "contribution_id": "c-1765280300000-2",
                                         "started_at": time.time()})
    gate = threading.Event()
    page, posted = station(frames_with(SPEAK, recording), gate=gate)
    page.click("#record")
    # The server pushes the recording state only once the start tap was posted and the
    # microphone is open, however slow the machine is (a fixed delay raced the click).
    assert wait_posted(posted)[0]["payload"] == {"op": "start"}
    page.wait_for_function("window.__micOpen === true")
    gate.set()
    page.wait_for_selector('html[data-net="offline"]', state="attached", timeout=15000)
    assert page.inner_text("#net") == "Offline: your recording is kept and sent later."


@pytest.mark.reaches("M-station-poster-shown")
def test_the_poster_shows_the_quote(station):
    page, _ = station(frames_with(POSTER))
    assert page.inner_text("#poster blockquote") == "The lake should stay open for everyone."


@pytest.mark.reaches("M-station-paused-quota")
def test_a_paused_station_shows_paused_and_disables_start(station):
    page, _ = station(frames_with(SPEAK.model_copy(update={"paused": True, "paused_reason": "quota"})))
    assert (page.is_visible("#paused"), page.is_disabled("#record")) == (True, True)


def test_station_css_uses_tokens_only():
    assert literals((STATIC / "station.css").read_text(encoding="utf-8")) == []


@pytest.mark.reaches("M-station-recording")
def test_a_recording_station_shows_stop_and_a_countdown(station):
    recording = SPEAK.model_copy(update={"recording": True, "contribution_id": "c-1765280300000-2",
                                         "started_at": time.time()})
    page, _ = station(frames_with(recording))
    page.wait_for_function("document.getElementById('countdown').textContent !== ''")
    assert page.inner_text("#record") == "Stop"


@pytest.mark.reaches("M-station-paused-closed")
def test_a_closed_station_shows_closed_and_disables_start(station):
    page, _ = station(frames_with(SPEAK.model_copy(update={"paused": True, "paused_reason": "closed"})))
    assert (page.inner_text("#paused-text"), page.is_disabled("#record")) == ("The station is closed.", True)


@pytest.mark.reaches("M-station-poster-pending")
def test_a_pending_poster_shows_the_waiting_text(station):
    page, _ = station(frames_with(POSTER.model_copy(update={"poster_state": "pending", "poster": None})))
    assert (page.inner_text("#poster-status"), page.is_hidden("#poster")) == ("Picking your quote …", True)


@pytest.mark.reaches("M-station-poster-none")
def test_a_poster_without_a_quote_says_so(station):
    page, _ = station(frames_with(POSTER.model_copy(update={"poster_state": "no_quote", "poster": None})))
    assert (page.inner_text("#poster-status").startswith("No sentence fit"), page.is_hidden("#poster")) == (True, True)


@pytest.mark.reaches("M-station-done")
def test_the_done_phase_shows_the_thank_you_screen(station):
    page, _ = station(frames_with(POSTER.model_copy(update={"phase": "done"})))
    assert (page.get_attribute("html", "data-phase"), page.is_visible("#next-done")) == ("done", True)
