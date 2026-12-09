# CoThinker — design gate: the sign-off render opens each page at its own viewport (issue #308)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`page_viewport()` is unit-tested in test_design_gate_viewport.py; this pins that
`render_states()` really hands that size to the browser. Headless Chromium is not a test
dependency, so a fake browser records `new_page(viewport=...)`. The viewport is also what
cropped the wall headline in the old 1280x800 render: the per-page viewport is the fix for
that clip, not any change to the headline code."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from shared import instance as instance_mod
from surfaces.external_display.layout import load_layout
from tools.design_gate import render_external_display as rx
from tools.design_gate.viewport import page_viewport

REPO = Path(__file__).resolve().parents[1]


class _FakePage:
    def goto(self, url): pass
    def wait_for_timeout(self, ms): pass
    def screenshot(self, path, full_page=False): Path(path).write_bytes(b"png")
    def close(self): pass


class _FakeBrowser:
    def __init__(self):
        self.viewports = []

    def new_page(self, viewport=None):
        self.viewports.append(viewport)
        return _FakePage()


def test_render_states_opens_every_page_at_its_declared_viewport(tmp_path):
    browser = _FakeBrowser()

    @contextmanager
    def factory():
        yield browser

    instance_dir = REPO / "instances" / "example-workshop"
    rx.render_states(tmp_path, instance_dir, states=["wall-0", "floor-0", "wall-graph"],
                     wait_ms=0, browser_factory=factory)
    layout = load_layout(instance_mod.load(instance_dir))
    declared = [page_viewport("wall", layout), page_viewport("floor", layout),
                page_viewport("wall", layout, "graph")]
    assert [(v["width"], v["height"]) for v in browser.viewports] == declared
    # the old fixed viewport must not come back for the pages that have their own canvas
    assert (1280, 800) not in declared[:2]


def test_render_states_with_variants_writes_the_sheet_layout(tmp_path):
    browser = _FakeBrowser()

    @contextmanager
    def factory():
        yield browser

    paths = rx.render_states(tmp_path, REPO / "instances" / "example-workshop",
                             states=["wall-3-ask", "floor-3-ask", "room-3-ask"], wait_ms=0,
                             browser_factory=factory, variants=["full", "panorama"])
    assert [p.relative_to(tmp_path).as_posix() for p in paths] == [
        "wall/3-ask__full.png", "wall/3-ask__panorama.png", "floor/3-ask__full.png",
        "room/3-ask__full.png"]
