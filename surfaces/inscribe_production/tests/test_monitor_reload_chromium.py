# CoThinker — InScribe production monitor: the original's soft reload
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: like the original build's reload script, the monitor swaps
<body> only when the fetched page changed, and keeps the scroll position.

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_reload_chromium.py
"""
from __future__ import annotations

import time

from surfaces.inscribe_production import dashboard

NOW = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))


def _serve(make_host, monkeypatch, clock, groups=1):
    from surfaces.contract.check import _ServerThread
    monkeypatch.setattr(dashboard, "MONITOR_RELOAD_MS", 300)
    host = make_host()
    for n in range(groups):
        host.start_group(f"group-{n}", f"tok-{n}", language="en")
    server = _ServerThread(dashboard.create_app(host, clock=lambda: clock[0]))
    return server, server.start()


def test_an_unchanged_page_is_not_swapped(chromium, make_host, monkeypatch):
    server, base = _serve(make_host, monkeypatch, [NOW])
    page = chromium.new_page(viewport={"width": 1280, "height": 800})
    try:
        page.goto(f"{base}/dashboard/operator-token")
        page.evaluate("() => { document.querySelector('.monitor-card').dataset.probe = '1'; }")
        page.wait_for_timeout(1200)
        assert page.evaluate("() => document.querySelector('.monitor-card').dataset.probe") == "1"
    finally:
        page.close()
        server.stop()


def test_a_changed_page_keeps_scroll_and_the_open_log(chromium, make_host, monkeypatch):
    clock = [NOW]
    server, base = _serve(make_host, monkeypatch, clock, groups=8)
    page = chromium.new_page(viewport={"width": 390, "height": 600})
    try:
        page.goto(f"{base}/dashboard/operator-token")
        page.click("details.monitor-log > summary")
        page.evaluate("() => window.scrollTo(0, 400)")
        clock[0] = NOW + 60
        page.wait_for_function("() => document.querySelector('h1').textContent.includes('14:06')", timeout=5000)
        assert page.evaluate("() => window.scrollY") == 400
        assert page.evaluate("() => document.querySelector('details.monitor-log').open")
    finally:
        page.close()
        server.stop()
