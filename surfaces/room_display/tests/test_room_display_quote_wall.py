# CoThinker — the room display's quote-wall layout (issue #380)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/room_display/tests/test_room_display_quote_wall.py

Frames come from the contract's fixture scenario `quote_wall` (chain H); the
fixture server replays them once, so every wait targets the final state of
the frames handed in."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from surfaces.contract.fixtures import Frame
from surfaces.contract.fixtures.quote_wall import build_frames

SURFACE_DIR = Path(__file__).resolve().parents[1]
OLD, NEW = "quote-c-1765280000000-1", "quote-c-1765280300000-2"
MARKER = "/* quote-wall layout (issue #380) */"
FORBIDDEN = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|font-family:\s*+(?!var\()"
    r"|(?<![\w.-])(?!1px\b)\d*\.?\d+(?:px|rem|em|pt|vh|vw)\b")


def literals(css: str) -> list[str]:
    return [m.group(0) for m in FORBIDDEN.finditer(re.sub(r"/\*.*?\*/", "", css, flags=re.S))]


def open_wall(contract, surface_url, page, frames, extra=""):
    api = contract(frames)
    page.goto(f"{surface_url}?api={api}/&layout=quote-wall{extra}")
    page.wait_for_selector('html[data-layout="quote-wall"]')


def test_the_wall_layout_shows_only_the_wall(contract, surface_url, page):
    open_wall(contract, surface_url, page, build_frames())
    assert (page.is_visible("#quote-wall"), page.is_visible("header.top"), page.is_visible("aside.left")) == (
        True, False, False)


@pytest.mark.reaches("M-qwall-poster")
def test_a_deactivated_poster_leaves_the_wall(contract, surface_url, page):
    open_wall(contract, surface_url, page, build_frames())
    page.wait_for_selector(f'#quote-wall[data-posters="{NEW}"]', state="attached", timeout=10000)
    assert page.get_attribute("#qw-poster", "data-current") == NEW


@pytest.mark.reaches("M-qwall-carousel")
def test_the_newest_poster_is_shown_first(contract, surface_url, page):
    frames = build_frames()
    open_wall(contract, surface_url, page, [frames[2]])
    page.wait_for_selector(f'#quote-wall[data-posters="{NEW} {OLD}"]', state="attached", timeout=10000)
    assert page.inner_text("#qw-poster blockquote") == "The lake should stay open for everyone."


def test_posters_rotate(contract, surface_url, page):
    open_wall(contract, surface_url, page, [build_frames()[2]], "&rotate_s=1")
    page.wait_for_selector(f'#qw-poster[data-current="{OLD}"]', timeout=10000)


@pytest.mark.reaches("M-qwall-ticker")
def test_the_ticker_shows_the_current_contribution(contract, surface_url, page):
    open_wall(contract, surface_url, page, [build_frames()[1]])
    page.wait_for_function("document.querySelectorAll('#qw-ticker li').length === 2", timeout=10000)
    assert page.inner_text("#qw-ticker li:last-child") == "The lake should stay open for everyone."


@pytest.mark.reaches("M-qwall-station-paused")
def test_a_paused_station_is_shown(contract, surface_url, page):
    open_wall(contract, surface_url, page, build_frames())
    page.wait_for_selector('#quote-wall[data-station="paused"]', state="attached", timeout=10000)
    assert page.inner_text("#qw-station") == "The station is paused."


@pytest.mark.reaches("M-qwall-empty")
def test_without_posters_the_wall_shows_its_empty_text(contract, surface_url, page):
    first = build_frames()[0]
    empty = first.snapshot.model_copy(update={"quote_wall": first.snapshot.quote_wall.model_copy(
        update={"posters": []})})
    open_wall(contract, surface_url, page, [Frame(delay_s=0.0, snapshot=empty, view_intents=[])])
    page.wait_for_selector('[data-empty="quote-wall"]:not([hidden])')
    assert page.is_hidden("#qw-poster")


def test_the_meeting_layout_is_unchanged(contract, surface_url, page):
    api = contract(build_frames())
    with page.expect_console_message(lambda m: m.text == "dropped quote_wall", timeout=10000):
        page.goto(f"{surface_url}?api={api}/")
    assert (page.get_attribute("html", "data-layout"), page.is_hidden("#quote-wall"),
            page.is_visible("aside.left")) == ("meeting", True, True)


def test_the_wall_css_uses_tokens_only():
    css = (SURFACE_DIR / "style.css").read_text(encoding="utf-8")
    assert MARKER in css
    assert literals(css.split(MARKER, 1)[1]) == []
