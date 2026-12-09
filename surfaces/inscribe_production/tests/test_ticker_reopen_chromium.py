# CoThinker — InScribe production ticker: an opened entry survives a reload
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: the age in an older entry's summary changes every minute;
an entry the operator opened stays open after the soft reload.

python3 -m pytest -q surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py
"""
from __future__ import annotations

import time

from shared.surface import ViewIntent
from surfaces.inscribe_production import dashboard

NOW = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))
KEY = 'details[data-key="group-a/note:1"]'


def test_an_opened_entry_stays_open_when_its_age_changes(chromium, make_host, monkeypatch):
    from surfaces.contract.check import _ServerThread
    monkeypatch.setattr(dashboard, "TICKER_RELOAD_MS", 300)
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    for note_id, minutes in (("note:1", 9), ("note:2", 4)):
        group.runtime.intents.put(ViewIntent(id=note_id, block="demo", kind="prompt", audience="operator",
                                             payload={"text": note_id, "at": NOW - minutes * 60}))
    clock = [NOW]
    server = _ServerThread(dashboard.create_app(host, clock=lambda: clock[0]))
    base = server.start()
    page = chromium.new_page(viewport={"width": 1280, "height": 800})
    try:
        page.goto(f"{base}/dashboard/operator-token/ticker")
        page.click(f"{KEY} > summary")
        assert page.evaluate(f"() => document.querySelector('{KEY}').open")
        clock[0] = NOW + 120
        page.wait_for_function(
            f"() => document.querySelector('{KEY} > summary').textContent.includes('11 min ago')",
            timeout=5000)
        assert page.evaluate(f"() => document.querySelector('{KEY}').open")
    finally:
        page.close()
        server.stop()
