"""Issue #329 / #336: a rendered surface really uses Archivo (the default look), checked in the browser.

    python3 -m pytest -q surfaces/design/tests/test_fonts_browser.py

Hermetic: Chromium loads the room display's static files from a local static
server (no API, no network); the assertions read the browser's own computed
font and font-loading state, not the stylesheet text.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

from surfaces.contract.check import _StaticServerThread  # noqa: E402

SURFACE_DIR = Path(__file__).resolve().parents[2] / "room_display"


def is_font_url(url: str) -> bool:
    return "/fonts/" in url


def inspect_fonts(surface_dir: Path) -> dict:
    """Open the surface in Chromium; return computed font, load state and failed font requests.

    Only requests under `/fonts/` count: the static server has no API, so the
    page's own `EventSource` to `/events` may or may not be reported as failed,
    depending on timing, and says nothing about fonts.
    """
    server = _StaticServerThread(surface_dir)
    base = server.start()
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(headless=True)
            except Exception as exc:  # no browser installed on this machine
                pytest.skip(f"chromium not available: {exc}")
            try:
                page = browser.new_page()
                failed: list[str] = []
                page.on("requestfailed", lambda req: failed.append(req.url) if is_font_url(req.url) or req.resource_type == "font" else None)
                page.on("response", lambda r: failed.append(r.url) if r.status >= 400 and (is_font_url(r.url) or r.request.resource_type == "font") else None)
                page.goto(f"{base}/index.html", wait_until="load")
                computed = page.evaluate("getComputedStyle(document.body).fontFamily")
                loaded = page.evaluate("""async () => {
                    const settle = (p) => p.catch(() => null);
                    await Promise.all([400, 500, 600].map(w => settle(document.fonts.load(`${w} 16px "Archivo"`))));
                    await settle(document.fonts.load('400 16px "Fira Mono"'));
                    return {
                        sans: document.fonts.check('16px "Archivo"'),
                        mono: document.fonts.check('16px "Fira Mono"'),
                        statuses: [...document.fonts].map(f => `${f.family} ${f.weight} ${f.status}`),
                    };
                }""")
                return {"computed": computed, "loaded": loaded, "failed": failed}
            finally:
                browser.close()
    finally:
        server.stop()


def test_room_display_renders_in_archivo_by_default():
    result = inspect_fonts(SURFACE_DIR)
    assert result["computed"].strip('"').startswith("Archivo"), result["computed"]
    loaded = result["loaded"]
    assert loaded["sans"] and loaded["mono"], loaded
    # Each weight ships a latin and a latin-ext file; the ext one stays unloaded
    # unless the page uses those glyphs, so require one loaded face per weight.
    for face in ("Archivo 400", "Archivo 500", "Archivo 600", "Fira Mono 400"):
        assert f"{face} loaded" in loaded["statuses"], (face, loaded)
    assert not result["failed"], result["failed"]


def test_a_missing_font_file_still_fails(tmp_path):
    """Mutation: a font URL answering 404 must be reported, not swallowed."""
    copy = tmp_path / "room_display"
    shutil.copytree(SURFACE_DIR, copy)
    (copy / "fonts" / "archivo-600-latin.woff2").unlink()
    result = inspect_fonts(copy)
    assert any(u.endswith("archivo-600-latin.woff2") for u in result["failed"]), result


def test_non_font_failures_are_ignored():
    assert not is_font_url("http://127.0.0.1:1/events")
    assert is_font_url("http://127.0.0.1:1/fonts/fira-sans-400.woff2")


def test_data_theme_light_renders_the_old_light_look_and_default_is_dark():
    """Acceptance (#336): the same surface is dark by default and light under data-theme="light"."""
    server = _StaticServerThread(SURFACE_DIR)
    base = server.start()
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(headless=True)
            except Exception as exc:
                pytest.skip(f"chromium not available: {exc}")
            try:
                page = browser.new_page()
                page.goto(f"{base}/index.html", wait_until="load")
                read = "(n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim()"
                page.evaluate("document.documentElement.removeAttribute('data-theme')")
                assert page.evaluate(read, "--ct-surface").lower() == "#12101a"
                assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(18, 16, 26)"
                page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
                assert page.evaluate(read, "--ct-surface").lower() == "#f3f1ea"
                assert page.evaluate(read, "--ct-accent").lower() == "#4a3abf"
                assert page.evaluate(read, "--ct-font-sans").startswith('"Fira Sans"')
            finally:
                browser.close()
    finally:
        server.stop()
