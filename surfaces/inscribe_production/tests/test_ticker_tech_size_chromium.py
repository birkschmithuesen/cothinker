# CoThinker — InScribe production ticker: the tech light label's size
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: as in the original build, the tech light's label ("Tech:
suspicion (1)") has the same font size as the entry text next to it.

python3 -m pytest -q surfaces/inscribe_production/tests/test_ticker_tech_size_chromium.py
"""
from __future__ import annotations

import time

from shared.surface import ViewIntent
from surfaces.inscribe_production import dashboard

NOW = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))
SIZES = """() => [...document.querySelectorAll('.ticker-new, .ticker-old')].map(entry => [
    getComputedStyle(entry.querySelector('.ticker-content li')).fontSize,
    getComputedStyle(entry.querySelector('.ticker-tech summary')).fontSize])"""


def test_the_tech_label_has_the_size_of_the_entry_text(chromium, make_host):
    from surfaces.contract.check import _ServerThread
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    for n, minutes in enumerate((2, 12), 1):
        group.runtime.intents.put(ViewIntent(
            id=f"note:{n}", block="demo", kind="prompt", audience="operator",
            payload={"text": "a line", "at": NOW - minutes * 60, "tech": "⚠ mic silent"}))
    server = _ServerThread(dashboard.create_app(host, clock=lambda: NOW))
    base = server.start()
    page = chromium.new_page(viewport={"width": 390, "height": 800})
    try:
        page.goto(f"{base}/dashboard/operator-token/ticker")
        sizes = page.evaluate(SIZES)
        assert len(sizes) == 2
        assert all(line == label for line, label in sizes), sizes
    finally:
        page.close()
        server.stop()
