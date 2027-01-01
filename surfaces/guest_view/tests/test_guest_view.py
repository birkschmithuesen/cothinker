# CoThinker — tests for surfaces/guest_view: the read-only guest results
# view (issue #111)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/guest_view/tests/test_guest_view.py

Characterizes the guest view surface: it renders the results overview across
every table the `release` block has actually published -- never a withdrawn or
not-yet-released table -- and it exposes no way for a guest to act on anything,
read-only by design.
"""
from __future__ import annotations

import tomllib
from pathlib import Path

from plugins.release.logic import build_release, build_withdrawal
from shared.surface import ViewIntent
from surfaces.guest_view import app

SURFACE_DIR = Path(__file__).resolve().parents[1]


def _artefact_intent(released):
    return ViewIntent(
        id=f"release:{released['table']}", block="release", kind="artefact", audience="room",
        payload={"target": "lobby-screen", "released": released})


def test_only_published_tables_are_shown():
    surface = app.GuestViewSurface()
    assert "rg-slide" not in surface.render([])

    released = build_release(
        version="v1", quote="Ada's line holds.", prologue={"narration": "Ben's opening line.", "lines": [], "ending": ""},
        table="01", poster={"artefact": "poster-01.png", "title": "Ada's Line"},
        at_ms=1700000000000)
    live_html = surface.render([_artefact_intent(released)])
    assert "Ada&#x27;s Line" in live_html

    withdrawn = build_withdrawal(released, at_ms=1700000000500)
    withdrawn_html = surface.render([_artefact_intent(withdrawn)])
    assert "rg-slide" not in withdrawn_html
    assert "Ada&#x27;s Line" not in withdrawn_html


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

    html = app.GuestViewSurface().render([_artefact_intent(first), _artefact_intent(second),
                             _artefact_intent(withdrawn_first)])
    assert "Ada&#x27;s Line" not in html
    assert "Cora&#x27;s Bridge" in html


def test_render_is_the_overview():
    records = [build_release(
        version="v1", quote=None, prologue={"narration": "n", "lines": [], "ending": ""},
        table=nn, poster={"artefact": f"poster-{nn}.png", "title": f"T{nn}"}, at_ms=1700000000000)
        for nn in ("01", "02", "03")]
    html = app.GuestViewSurface().render([_artefact_intent(r) for r in records])
    assert "rg-gallery" in html
    assert html.count('class="rg-slide"') == 3


def test_no_action_endpoint_exists():
    surface = app.GuestViewSurface()
    assert list(surface.actions()) == []
    source = (SURFACE_DIR / "app.py").read_text(encoding="utf-8")
    for verb in ("do_POST", "do_PUT", "do_DELETE", "do_PATCH"):
        assert verb not in source
    for verb in ("post", "put", "delete", "patch"):
        assert f"@router.{verb}" not in source


def test_static_files_listed_and_clean():
    static_dir = SURFACE_DIR / "static"
    files = sorted(
        p.relative_to(static_dir).as_posix() for p in static_dir.rglob("*") if p.is_file())
    states = ["landing", "overview-empty", "overview-one", "overview-pending", "overview-all", "root-overview",
              "prologue-pending", "prologue", "graph", "graph-no-themes", "graph-empty"]
    assert files == sorted(["guest_view.css", "results-graph.js", "results.js"]
                           + [f"states/{s}/index.html" for s in states]
                           + [f"states/poster-0{n}.png" for n in (1, 2, 3)])
    for rel in files:
        assert Path(rel).suffix in {".css", ".js", ".html", ".png"}, rel
        assert not Path(rel).name.startswith("."), rel

    states_doc = tomllib.loads((SURFACE_DIR / "states.toml").read_text(encoding="utf-8"))
    assert set(states_doc["states"]) == set(states)
