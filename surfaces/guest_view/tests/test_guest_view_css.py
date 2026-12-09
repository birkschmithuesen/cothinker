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
    assert not re.search(r"(?<![-\w])(white|black|gray|grey)(?![-\w])", CODE)  # not `white-space`


def test_no_font_literals():
    for fam in re.findall(r"font-family\s*:\s*([^;]+);", CODE):
        assert "var(--ct-font-" in fam, fam
    assert "sans-serif" not in CODE


def test_no_pixel_or_rem_literals_for_type_and_spacing():
    for prop in ("font-size", "padding", "margin", "gap", "border-radius"):
        for value in re.findall(rf"(?<![-\w]){prop}\s*:\s*([^;]+);", CODE):
            assert not re.search(r"\d(px|rem|em)\b", value), (prop, value)


def test_carousel_track_snaps_on_one_row():
    block = _rule(".rg-js .rg-track")
    assert "scroll-snap-type: x mandatory" in block and "overflow-x: auto" in block


def test_prologue_page_hides_the_repeated_kicker_heading_and_caption():
    for sel in (".rg-prologue .app-story-kicker", ".rg-prologue .app-story-heading", ".rg-prologue .app-card-cap"):
        assert "display: none" in _rule(sel), sel


def test_single_mode_shows_the_story_and_hides_the_back_button():
    assert "display: block" in _rule('#entries[data-mode="single"] .app-story')
    assert "display: none" in _rule('#entries[data-mode="single"] .app-back')


def test_role_label_is_accent_and_capitals():
    assert "var(--ct-accent)" in _rule(".rg-prologue .app-role")
    assert "text-transform: uppercase" in _rule(".app-role")


def test_six_theme_hues_and_five_seat_colours_come_from_tokens():
    for k in range(6):
        assert "var(--ct-" in _rule(f".tg-c{k}"), k
    for k in range(1, 6):
        assert "var(--ct-" in _rule(f".tg-seat-{k}"), k


def test_poster_image_is_never_cropped():
    block = _rule('.rg-prologue #entries[data-mode="single"] .app-poster-img')
    assert "object-fit: cover" not in block
    assert "object-fit: contain" in block


def test_landing_rules_are_scoped():
    assert re.search(r"body\.lp\s+footer", CODE)


def test_every_emitted_class_the_original_styled_has_a_rule():
    for sel in (".tg-seat", ".tg-seat-icon", ".tg-person", ".tg-edge-person", "body.lp .nw", "body.lp .kicker",
                "body.lp .sub", "body.lp .text", ".rg-slide", ".rg-link", ".rg-dot", ".rg-arrow", ".tg-frame",
                ".tg-hint", ".tg-hub", ".tg-edge-hub", ".app-ending", ".app-actions", ".app-verbatim"):
        _rule(sel)


def test_no_leftover_of_the_removed_grid():
    assert "guest-view" not in CODE and "app-open" not in CODE and "minmax(" not in CODE
