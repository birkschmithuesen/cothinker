# CoThinker — tests for surfaces/guest_view: the read-only guest results
# view (issue #111)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_guest_view.py

Characterizes the guest view surface (issue #111, issue #111 follow-up):
it renders a poster grid across every table the `release` block (issue
#102) has actually published -- never a withdrawn or not-yet-released
table -- and it exposes no way for a guest to act on anything, ported
from the previous standalone results page, read-only by design.
"""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

from blocks.release.logic import build_release, build_withdrawal
from shared.surface import ViewIntent
from surfaces.guest_view import app

SURFACE_DIR = Path(__file__).resolve().parents[1]
GOLDEN = Path(__file__).parent / "golden"


def _artefact_intent(released):
    return ViewIntent(
        id=f"release:{released['table']}", block="release", kind="artefact", audience="room",
        payload={"target": "lobby-screen", "released": released})


def _load_tables():
    return json.loads((GOLDEN / "tables.input.json").read_text(encoding="utf-8"))


def test_only_published_tables_are_shown():
    assert app.render_page([]) == app.EMPTY_HTML

    released = build_release(
        version="v1", quote="Ada's line holds.", prologue={"narration": "Ben's opening line.", "lines": [], "ending": ""},
        table="01", poster={"artefact": "poster-01.png", "title": "Ada's Line"},
        at_ms=1700000000000)
    live_html = app.render_page([_artefact_intent(released)])
    assert "Ada's line holds." in live_html
    assert "Ben's opening line." in live_html

    withdrawn = build_withdrawal(released, at_ms=1700000000500)
    withdrawn_html = app.render_page([_artefact_intent(withdrawn)])
    assert withdrawn_html == app.EMPTY_HTML
    assert "Ada's line holds." not in withdrawn_html


def test_withdrawing_one_table_leaves_other_tables_on_the_index():
    first = build_release(
        version="v1", quote="Ada's line holds.", prologue={"narration": "Ben's opening line.", "lines": [], "ending": ""},
        table="01", poster={"artefact": "poster-01.png", "title": "Ada's Line"},
        at_ms=1700000000000)
    second = build_release(
        version="v1", quote="Cora's bridge still stands.", prologue={"narration": "Don's closing line.", "lines": [], "ending": ""},
        table="02", poster={"artefact": "poster-02.png", "title": "Cora's Bridge"},
        at_ms=1700000010000)
    withdrawn_first = build_withdrawal(first, at_ms=1700000020000)

    html = app.render_page([_artefact_intent(first), _artefact_intent(second),
                             _artefact_intent(withdrawn_first)])
    assert "Ada's line holds." not in html
    assert "Cora's bridge still stands." in html


def test_index_page_matches_golden():
    tables = _load_tables()
    expected = (GOLDEN / "index.expected.html").read_text(encoding="utf-8")
    assert app.render_index(tables) == expected


def test_story_pages_match_golden():
    tables = _load_tables()
    for table in tables:
        expected = (GOLDEN / f"story-{table['table']}.expected.html").read_text(encoding="utf-8")
        assert app.render_story(table) == expected


def test_no_action_endpoint_exists():
    surface = app.GuestViewSurface()
    assert list(surface.actions()) == []
    source = (SURFACE_DIR / "app.py").read_text(encoding="utf-8")
    for verb in ("do_POST", "do_PUT", "do_DELETE", "do_PATCH"):
        assert verb not in source


def test_static_files_listed_and_clean():
    static_dir = SURFACE_DIR / "static"
    files = sorted(
        p.relative_to(static_dir).as_posix() for p in static_dir.rglob("*") if p.is_file())
    assert files == [
        "guest_view.css", "guest_view.js",
        "states/empty.html", "states/index.html",
        "states/poster-01.png", "states/poster-02.png", "states/poster-03.png",
        "states/story-01.html", "states/story-02.html", "states/story-03.html",
    ]
    for rel in files:
        assert Path(rel).suffix in {".css", ".js", ".html", ".png"}, rel
        assert not Path(rel).name.startswith("."), rel

    states_doc = tomllib.loads((SURFACE_DIR / "states.toml").read_text(encoding="utf-8"))
    assert set(states_doc["states"]) == {"empty", "index", "story-01", "story-02", "story-03"}
