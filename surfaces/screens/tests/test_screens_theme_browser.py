"""Rendered theme check for the screens surface (#336): dark by default, light under data-theme="light".

Hermetic: the surface's own static files are served, no contract is needed. All
numbers are read from the rendered page (computed styles, screenshot pixels).
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
Image = pytest.importorskip("PIL.Image")
from playwright.sync_api import sync_playwright  # noqa: E402

from surfaces.contract.check import _StaticServerThread  # noqa: E402

SURFACE_DIR = Path(__file__).resolve().parent.parent
MIN_CONTRAST = 4.5

# An agent page that sets no background and no colour of its own.
UNSTYLED_AGENT_PAGE = "<h1>Agenda</h1><p>Plain agent text without any styling of its own.</p>"


def _rgb(css: str) -> tuple[float, float, float]:
    nums = re.findall(r"[\d.]+", css)
    return float(nums[0]), float(nums[1]), float(nums[2])


def _luminance(rgb: tuple[float, float, float]) -> float:
    def channel(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.fixture(scope="module")
def page():
    server = _StaticServerThread(SURFACE_DIR)
    base = server.start()
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(headless=True)
            except Exception as exc:
                pytest.skip(f"chromium not available: {exc}")
            try:
                pg = browser.new_page(viewport={"width": 1440, "height": 900})
                pg.goto(f"{base}/index.html", wait_until="load")
                pg.evaluate(
                    """() => {
                        document.getElementById('screen-name').textContent = '1';
                        document.getElementById('screen-hint').textContent = 'Waiting for an order';
                        document.getElementById('fullscreen-button').textContent = 'Fullscreen';
                    }"""
                )
                yield pg
            finally:
                browser.close()
    finally:
        server.stop()


def _set_theme(pg, theme: str | None) -> None:
    if theme is None:
        pg.evaluate("document.documentElement.removeAttribute('data-theme')")
    else:
        pg.evaluate("(t) => document.documentElement.setAttribute('data-theme', t)", theme)


def _colors(pg, selector: str) -> tuple[tuple, tuple]:
    fg, bg = pg.evaluate(
        "(s) => { const c = getComputedStyle(document.querySelector(s)); return [c.color, c.backgroundColor]; }",
        selector,
    )
    return _rgb(fg), _rgb(bg)


def test_page_is_dark_by_default_and_light_under_data_theme_light(page):
    _set_theme(page, None)
    bg, fg = (_rgb(page.evaluate(f"getComputedStyle(document.body).{p}")) for p in ("backgroundColor", "color"))
    assert _luminance(bg) < _luminance(fg), f"default must be dark: bg={bg} text={fg}"
    _set_theme(page, "light")
    bg, fg = (_rgb(page.evaluate(f"getComputedStyle(document.body).{p}")) for p in ("backgroundColor", "color"))
    assert _luminance(bg) > _luminance(fg), f"light theme must be light: bg={bg} text={fg}"
    _set_theme(page, None)


@pytest.mark.parametrize("theme", [None, "light"])
def test_heading_hint_and_button_are_readable(page, theme):
    _set_theme(page, theme)
    page_bg = _rgb(page.evaluate("getComputedStyle(document.body).backgroundColor"))
    for selector in ("#screen-name", "#screen-hint"):
        fg, _ = _colors(page, selector)
        assert _contrast(fg, page_bg) >= MIN_CONTRAST, f"{selector} theme={theme}: {_contrast(fg, page_bg):.2f}"
    fg, bg = _colors(page, "#fullscreen-button")
    assert _contrast(fg, bg) >= MIN_CONTRAST, f"button theme={theme}: {_contrast(fg, bg):.2f}"
    _set_theme(page, None)


@pytest.mark.parametrize("theme", [None, "light"])
def test_unstyled_agent_page_is_readable_in_the_iframe(page, theme):
    """Agent HTML without its own colours keeps default (black) text, so the canvas behind it must be light."""
    _set_theme(page, theme)
    page.evaluate(
        """(html) => {
            const f = document.getElementById('content');
            f.srcdoc = html;
            f.hidden = false;
            document.getElementById('waiting').hidden = true;
        }""",
        UNSTYLED_AGENT_PAGE,
    )
    page.wait_for_timeout(300)
    png = page.screenshot(clip={"x": 0, "y": 0, "width": 700, "height": 200})
    image = Image.open(io.BytesIO(png)).convert("RGB")
    raw = image.tobytes()
    pixels = list(zip(raw[0::3], raw[1::3], raw[2::3]))
    backdrop = max(set(pixels), key=pixels.count)
    darkest = min(pixels, key=_luminance)
    assert _contrast(backdrop, darkest) >= MIN_CONTRAST, (
        f"theme={theme}: backdrop={backdrop} text={darkest} contrast={_contrast(backdrop, darkest):.2f}"
    )
    page.evaluate(
        "() => { document.getElementById('content').hidden = true; document.getElementById('waiting').hidden = false; }"
    )
    _set_theme(page, None)
