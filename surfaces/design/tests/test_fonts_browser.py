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


def _watch_font_failures(page) -> list:
    """Collect URLs of font requests that fail; other requests are not our concern."""
    failed: list = []
    page.on("requestfailed", lambda req: failed.append(req.url))
    page.on("response", lambda r: failed.append(r.url) if r.status >= 400 and "/fonts/" in r.url else None)
    return failed


def _with_page(fn):
    server = _StaticServerThread(SURFACE_DIR)
    base = server.start()
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(headless=True)
            except Exception as exc:  # no browser installed on this machine
                pytest.skip(f"chromium not available: {exc}")
            try:
                return fn(browser.new_page(), base)
            finally:
                browser.close()
    finally:
        server.stop()


def test_failed_non_font_request_is_ignored():
    """An aborted /events request (event stream cut off) is not a font failure."""
    def run(page, base):
        failed = _watch_font_failures(page)
        page.route("**/events", lambda route: route.abort())
        page.goto(f"{base}/index.html", wait_until="load")
        page.evaluate("fetch('/events').catch(() => null)")
        page.wait_for_timeout(200)
        return failed

    assert _with_page(run) == []


def test_missing_font_file_is_detected():
    """An @font-face pointing at a missing file under /fonts/ is reported."""
    def run(page, base):
        failed = _watch_font_failures(page)
        page.goto(f"{base}/index.html", wait_until="load")
        page.evaluate("""async () => {
            const face = new FontFace("Missing Test", 'url("/fonts/does-not-exist.woff2")');
            document.fonts.add(face);
            await face.load().catch(() => null);
        }""")
        return failed

    failed = _with_page(run)
    assert any("/fonts/does-not-exist.woff2" in u for u in failed), failed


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
