# CoThinker — tests for surfaces/guest_view: the read-only guest results
# view (issue #111)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_guest_view.py

Characterizes the guest view surface (issue #111): it renders only what
the `release` block (issue #102) has actually released -- never a
withdrawn or not-yet-released artefact -- and it exposes no way for a
guest to act on anything, ported from the previous standalone results
page, read-only by design.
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
        id="release:results", block="release", kind="artefact", audience="room",
        payload={"target": "lobby-screen", "released": released})


def test_only_released_artefacts_are_shown():
    assert app.render_page([]) == app.EMPTY_HTML

    released = build_release(
        version="v1", quote="Ada's line holds.", prologue="Ben's opening line.",
        at_ms=1700000000000)
    live_html = app.render_page([_artefact_intent(released)])
    assert "Ada's line holds." in live_html
    assert "Ben's opening line." in live_html

    withdrawn = build_withdrawal(released, at_ms=1700000000500)
    withdrawn_html = app.render_page([_artefact_intent(withdrawn)])
    assert withdrawn_html == app.EMPTY_HTML
    assert "Ada's line holds." not in withdrawn_html


def test_results_page_matches_golden():
    released = json.loads((GOLDEN / "results.input.json").read_text(encoding="utf-8"))
    expected = (GOLDEN / "results.expected.html").read_text(encoding="utf-8")
    assert app.render_released(released) == expected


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
    assert files == ["guest_view.css", "states/empty.html", "states/released.html"]
    for rel in files:
        assert Path(rel).suffix in {".css", ".html"}, rel
        assert not Path(rel).name.startswith("."), rel

    states_doc = tomllib.loads((SURFACE_DIR / "states.toml").read_text(encoding="utf-8"))
    assert set(states_doc["states"]) == {"empty", "released"}
