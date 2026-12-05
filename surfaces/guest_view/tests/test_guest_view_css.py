# CoThinker — tests for the guest view stylesheet (issue #330)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The guest view stylesheet takes its look from the design tokens only."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

CSS_PATH = Path(__file__).resolve().parents[1] / "static" / "guest_view.css"
CSS = CSS_PATH.read_text(encoding="utf-8")
# Comments carry no style; strip them so prose cannot satisfy or break a check.
CODE = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)


def _rule(selector: str) -> str:
    """The declaration block of the first rule whose selector list contains `selector`."""
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", CODE):
        if selector in [s.strip() for s in m.group(1).split(",")]:
            return m.group(2)
    pytest.fail(f"no rule for {selector}")


def test_every_declared_token_exists():
    tokens = (CSS_PATH.parents[1] / "tokens.css").read_text(encoding="utf-8")
    declared = set(re.findall(r"(--ct-[a-z0-9-]+)\s*:", tokens))
    used = set(re.findall(r"var\((--ct-[a-z0-9-]+)", CODE))
    assert used and used <= declared, used - declared


def test_no_colour_literals():
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", CODE)
    assert not re.search(r"\b(white|black|gray|grey)\b", CODE)


def test_no_font_literals():
    for fam in re.findall(r"font-family\s*:\s*([^;]+);", CODE):
        assert "var(--ct-font-" in fam, fam
    assert "sans-serif" not in CODE


def test_no_pixel_or_rem_literals_for_type_and_spacing():
    for prop in ("font-size", "padding", "margin", "gap", "border-radius"):
        for value in re.findall(rf"(?<![-\w]){prop}\s*:\s*([^;]+);", CODE):
            assert not re.search(r"\d(px|rem|em)\b", value), (prop, value)


def test_index_is_a_responsive_grid_not_a_clipped_row():
    block = _rule('#entries[data-mode="list"]')
    assert "display: grid" in block
    assert "auto-fill" in block or "auto-fit" in block
    assert "minmax(" in block
    assert "overflow-x" not in block
    assert "scroll-snap" not in CODE


def test_index_grid_caps_card_width_for_poster_resolution():
    # Real posters are 768 px wide; at 3x a card may be at most 256 css px
    # (16rem) wide, or the browser upscales the image (issue #330).
    block = _rule('#entries[data-mode="list"]')
    m = re.search(r"minmax\(\s*min\(\s*100%\s*,\s*([\d.]+)rem\s*\)\s*,\s*([^)]+)\)", block)
    assert m, "track minimum must be min(100%, Xrem)"
    assert float(m.group(1)) <= 16
    upper = re.fullmatch(r"\s*([\d.]+)rem\s*", m.group(2))
    assert upper, "track maximum must be a rem cap, not 1fr"
    assert float(upper.group(1)) <= 16
    assert "justify-content: start" in block


def test_back_button_is_a_touch_target():
    m = re.search(r"min-height\s*:\s*(\d+)px", _rule(".app-back"))
    assert m and int(m.group(1)) >= 44


def test_header_and_grid_share_one_column():
    assert re.search(r"--guest-view-width\s*:\s*[^;]+;", _rule(":root"))
    for sel in (".app-header", ".guest-view"):
        assert re.search(r"max-width\s*:\s*var\(--guest-view-width\)", _rule(sel)), sel
    assert "margin: 0 auto" in _rule(".app-header") or "margin-inline: auto" in _rule(".app-header")


@pytest.mark.parametrize("width,left", [(1280, 128), (390, 16)])
def test_heading_and_first_card_share_a_left_edge_rendered(width, left):
    sync_api = pytest.importorskip("playwright.sync_api")
    page_path = CSS_PATH.parent / "states" / "index.html"
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # browser binary not installed
            pytest.skip(f"no chromium: {exc}")
        try:
            page = browser.new_page(viewport={"width": width, "height": 844})
            page.goto(page_path.as_uri())
            edges = page.evaluate(
                "[document.querySelector('.app-title'),"
                " document.querySelector('.app-entry')]"
                ".map(e => e.getBoundingClientRect().left)"
            )
        finally:
            browser.close()
    assert edges == [left, left]


def test_long_titles_wrap_instead_of_clipping():
    assert "overflow-wrap" in _rule(".app-card-title")


def test_poster_image_is_never_cropped():
    # A poster carries its title as pixels; `cover` into a box of another
    # aspect ratio cut long titles at the edges (issue #330).
    block = _rule(".app-poster-img")
    assert "object-fit: cover" not in block
    assert "object-fit: contain" in block


def test_story_is_a_centred_reading_column():
    block = _rule(".app-story")
    assert "max-width" in block
    assert re.search(r"margin(-inline)?\s*:\s*[^;]*auto", block)


def test_story_typography_uses_the_type_scale():
    for sel in (".app-story-heading", ".app-narration", ".app-quote"):
        assert "var(--ct-size-" in _rule(sel), sel


def test_back_button_is_styled_from_tokens():
    block = _rule(".app-back")
    for prop in ("font-family", "font-size", "color", "border", "border-radius", "padding", "background", "cursor"):
        assert re.search(rf"(?<![-\w]){prop}\s*:", block), prop
    assert "var(--ct-font-sans)" in block
    assert ".app-back:hover" in CODE
    assert ".app-back:focus-visible" in CODE


def test_story_overlay_scrolls_and_does_not_clip():
    block = _rule('#entries[data-mode="list"] .app-entry.app-open')
    assert "overflow-y: auto" in block
