"""Every guest view state renders from fixture data (issue #381 acceptance)."""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from surfaces.guest_view import build_states

HERE = Path(__file__).resolve().parents[1]
DEFINING = {
    "landing": ['<body class="lp">'],
    "overview-empty": ['<p class="rg-empty">'],
    "overview-one": ['class="rg-slide"'],
    "overview-pending": ['class="rg-placeholder"', 'class="rg-nav"'],
    "overview-all": ['class="rg-img"', 'class="rg-dot"'],
    "root-overview": ['<body class="rg-gallery">'],
    "prologue-pending": ['class="app-poster-placeholder"'],
    "prologue": ['rg-titled', 'class="app-role"', 'class="app-ending"'],
    "graph": ['tg-theme', 'tg-person'],
    "graph-no-themes": ['tg-term'],
    "graph-empty": ['tg-empty'],
}
ABSENT = {"overview-one": ["rg-nav"], "graph-no-themes": ["tg-theme"], "overview-all": ["rg-placeholder"]}


def test_states_toml_lists_every_state():
    doc = tomllib.loads((HERE / "states.toml").read_text(encoding="utf-8"))
    assert doc["states"] == list(DEFINING)
    assert [row["id"] for row in doc["state"]] == list(DEFINING)


def test_states_table_matches_the_defining_list():
    assert list(build_states.STATES) == list(DEFINING)


@pytest.mark.parametrize("state", list(DEFINING))
def test_state_renders_with_its_defining_elements(state):
    html = build_states.render_state(state)
    for needle in DEFINING[state]:
        assert needle in html, needle
    for needle in ABSENT.get(state, []):
        assert needle not in html, needle


def test_overview_counts():
    assert build_states.render_state("overview-one").count('class="rg-slide"') == 1
    pending = build_states.render_state("overview-pending")
    assert pending.count('class="rg-placeholder"') == 3 and "rg-img" not in pending
    full = build_states.render_state("overview-all")
    assert full.count('class="rg-img"') == 3 and full.count('class="rg-dot"') == 3


@pytest.mark.parametrize("state", list(DEFINING))
def test_committed_state_page_equals_a_fresh_build(state):
    committed = (HERE / "static" / "states" / state / "index.html").read_text(encoding="utf-8")
    assert committed == build_states.relativize(state, build_states.render_state(state))
