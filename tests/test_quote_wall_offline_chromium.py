# CoThinker — tests/test_quote_wall_offline_chromium.py: issue #380 acceptance, network drop mid-recording
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_offline_chromium.py

The real host (fixture engine, late_pace 0) behind a real server thread; the
real station page with its microphone replaced by the page's test seam; a
second browser context shows the wall layout. Checks: the group sees
"offline", recording goes on, after reconnect the poster appears, IndexedDB
is empty, and a deactivated poster leaves the wall within 5 s."""
from __future__ import annotations

import json
import sqlite3
import time
import urllib.request
from contextlib import closing

import pytest

from surfaces.contract.check import _ServerThread
from tests.quote_wall_harness import AUTH, FIVE, make_app

FAKE_MIC = """
window.__stationOpenMic = async (onPcm) => {
  const timer = setInterval(() => onPcm(new Uint8Array(3200).buffer), 100);
  return { stop() { clearInterval(timer); } };
};
"""


@pytest.fixture
def setup(tmp_path, monkeypatch):
    sync_api = pytest.importorskip("playwright.sync_api")
    server = _ServerThread(make_app(tmp_path, monkeypatch))
    base = server.start()
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"chromium unavailable: {exc}")
        station_ctx, room_ctx = browser.new_context(), browser.new_context()
        station_ctx.set_default_timeout(20000)
        room_ctx.set_default_timeout(20000)
        station = station_ctx.new_page()
        station.add_init_script(FAKE_MIC)
        station.goto(f"{base}/pages/station/station.html?api=/")
        station.wait_for_selector('html[data-phase="choose"]')
        room = room_ctx.new_page()
        room.goto(f"{base}/pages/room/index.html?api=/&layout=quote-wall")
        yield base, station, station_ctx, room
        browser.close()
    server.stop()


def test_a_network_drop_mid_recording_still_ends_in_a_poster(setup, tmp_path):
    base, station, station_ctx, room = setup
    station.click('#questions button[data-option="q1"]')
    station.wait_for_selector('html[data-phase="name"]')
    for key in "BLUE":
        station.click(f'#keyboard button[data-key="{key}"]')
    station.click("#crew-ok")
    station.wait_for_selector('html[data-phase="speak"]')
    station.click("#record")
    station.wait_for_selector("#record:has-text('Stop')")
    time.sleep(4)
    station_ctx.set_offline(True)
    station.wait_for_selector('html[data-net="offline"]', state="attached", timeout=10000)
    assert station.inner_text("#net") == "Offline: your recording is kept and sent later."
    time.sleep(4)
    station_ctx.set_offline(False)
    station.wait_for_selector("#record:has-text('Stop')", timeout=15000)
    station.click("#record")
    station.wait_for_selector("#poster blockquote:not(:empty)", timeout=60000)
    assert station.evaluate(
        "async () => (await import('/pages/station/offline-buffer.js')).countRecords()") == 0
    # About 4 s of audio was live and about 4 s went through the late path; the
    # live part alone yields two sentences, so a third proves the late audio arrived.
    with closing(sqlite3.connect(tmp_path / "data" / "results.sqlite3")) as db:
        (transcript, late), = db.execute("SELECT transcript, late FROM contributions").fetchall()
    assert late == 1
    assert transcript.count(FIVE) >= 3
    poster_id = room.wait_for_selector("#qw-poster[data-current^='quote-']", timeout=15000).get_attribute(
        "data-current")
    request = urllib.request.Request(f"{base}/curation/api/items/{poster_id}/active", method="POST",
                                     data=json.dumps({"active": False}).encode(),
                                     headers={**AUTH, "Content-Type": "application/json"})
    t0 = time.monotonic()
    urllib.request.urlopen(request, timeout=10).read()
    room.wait_for_function(f"!document.getElementById('quote-wall').dataset.posters.includes('{poster_id}')",
                           timeout=5000)
    assert time.monotonic() - t0 < 5.0
