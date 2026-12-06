"""Issue #329: a rendered surface really uses Fira Sans, checked in the browser.

    python3 -m pytest -q surfaces/design/tests/test_fonts_browser.py

Hermetic: Chromium loads the room display's static files from a local static
server (no API, no network); the assertions read the browser's own computed
font and font-loading state, not the stylesheet text.
"""
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

from surfaces.contract.check import _StaticServerThread  # noqa: E402

SURFACE_DIR = Path(__file__).resolve().parents[2] / "room_display"


def test_room_display_renders_in_fira_sans():
    server = _StaticServerThread(SURFACE_DIR)
    base = server.start()
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(headless=True)
            except Exception as exc:  # no browser installed on this machine
                pytest.skip(f"chromium not available: {exc}")
            try:
                page = browser.new_page()
                failed = []
                page.on("requestfailed", lambda req: failed.append(req.url))
                page.on("response", lambda r: failed.append(r.url) if r.status >= 400 and "/fonts/" in r.url else None)
                page.goto(f"{base}/index.html", wait_until="load")
                computed = page.evaluate("getComputedStyle(document.body).fontFamily")
                assert computed.startswith('"Fira Sans"'), computed
                loaded = page.evaluate("""async () => {
                    await Promise.all([400, 500, 600, 700].map(w => document.fonts.load(`${w} 16px "Fira Sans"`)));
                    await document.fonts.load('400 16px "Fira Mono"');
                    return {
                        sans: document.fonts.check('16px "Fira Sans"'),
                        mono: document.fonts.check('16px "Fira Mono"'),
                        statuses: [...document.fonts].map(f => `${f.family} ${f.weight} ${f.status}`),
                    };
                }""")
                assert loaded["sans"] and loaded["mono"], loaded
                assert len(loaded["statuses"]) == 5, loaded
                assert all(s.endswith(" loaded") for s in loaded["statuses"]), loaded
                assert not failed, failed
            finally:
                browser.close()
    finally:
        server.stop()
