# CoThinker — design gate: render viewport per surface page (issue #308)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The sign-off render sizes its viewport to the page it shows. A floor page of 800x800 drawn
into the old fixed 1280x800 viewport filled only ~62 % of the picture (#82 contact sheet)."""
from __future__ import annotations

import json
from pathlib import Path

from shared import instance as instance_mod
from surfaces.external_display.layout import Layout, default_layout, load_layout
from tools.design_gate.viewport import page_viewport

REPO = Path(__file__).resolve().parents[1]


def test_floor_viewport_is_the_floor_canvas_not_a_fixed_1280x800():
    width, height = page_viewport("floor", default_layout())
    floor = default_layout().page_geometry()["floor"]
    assert (width, height) == (round(floor["width_m"] * 100), round(floor["depth_m"] * 100))
    assert (width, height) != (1280, 800)


def test_floor_viewport_follows_the_instance_floor():
    layout = load_layout(instance_mod.load(REPO / "instances" / "example-workshop"))
    assert page_viewport("floor", layout) == (3600, 2000)


def test_example_wall_has_the_reference_room_structure():
    layout = load_layout(instance_mod.load(REPO / "instances" / "example-workshop"))
    walls = [(w["name"], w["width"], w["height"]) for w in layout.page_geometry()["walls"]]
    # mutant killed: the 4500 x 400 band (titles and timers a fifth of the reference size)
    assert walls == [("strip", 280, 1000.0), ("front", 1640, 1000.0), ("right", 3600, 1050.0),
                     ("back", 1920, 1000.0), ("left", 3360, 1050.0)]
    assert page_viewport("wall", layout) == (10800, 1050)


def test_wall_viewport_is_the_whole_panorama():
    assert page_viewport("wall", default_layout()) == (3200, 400)


def test_projection_views_get_a_screen_not_the_panorama():
    assert page_viewport("wall", default_layout(), "graph") == (1280, 800)


import pytest

from tools.design_gate.viewport import WALL_WINDOW, variant_viewport, wall_variants


def _example():
    return load_layout(instance_mod.load(REPO / "instances" / "example-workshop"))


def test_full_wall_variant_is_the_reference_window_not_the_panorama():
    # mutant killed: "full" sized like the whole canvas (the 4500 x 400 window of #382)
    assert variant_viewport("wall", "full", _example()) == (1920, 1080, False, "")
    assert WALL_WINDOW == (1920, 1080)


def test_segment_variant_is_that_segment_at_its_own_size():
    # mutant killed: a segment crop opened at the panorama size, or without ?wall=
    layout = _example()
    seg = layout.page_geometry()["walls"][2]
    assert variant_viewport("wall", seg["name"], layout) == (
        round(seg["width"]), round(seg["height"]), False, f"&wall={seg['name']}")


def test_panorama_variant_is_a_full_page_shot_of_the_whole_canvas():
    layout = _example()
    walls = layout.page_geometry()["walls"]
    assert variant_viewport("wall", "panorama", layout) == (
        round(sum(w["width"] for w in walls)), round(max(w["height"] for w in walls)), True, "")


def test_floor_and_room_variants():
    layout = _example()
    assert variant_viewport("floor", "full", layout) == (*page_viewport("floor", layout), False, "")
    assert variant_viewport("room", "full", layout) == (1920, 1080, False, "")


def test_wall_variants_follow_the_layout_order():
    names = [w["name"] for w in _example().page_geometry()["walls"]]
    assert wall_variants(_example()) == ["full", *names, "panorama"]


def test_unknown_variant_is_an_error_not_a_guess():
    with pytest.raises(ValueError):
        variant_viewport("wall", "ceiling", _example())


def test_settle_wait_outlasts_the_longest_motion(monkeypatch, tmp_path):
    # mutant killed: a 3-5 s wait that shoots the cold-load grid mid-fade (measurements §D)
    import inspect
    from tools.design_gate import render_external_display as rx
    assert rx.SETTLE_MS >= 13000
    assert inspect.signature(rx.render_states).parameters["wait_ms"].default == rx.SETTLE_MS
    seen = {}
    monkeypatch.setattr(rx, "render_states",
                        lambda out, inst, states, wait, variants=None: seen.update(wait=wait) or [])
    assert rx.main([str(tmp_path), "--no-sheet"]) == 0
    assert seen["wait"] == rx.SETTLE_MS


def test_a_stated_floor_pixel_size_wins_over_the_rounded_metres():
    # mutant killed: the floor canvas follows round(metres x px/m) (3709 x 2016) although the
    # layout states the original's pixel size (3710 x 2015); every floor sheet then has a
    # different size on the two sides and no diff ratio (#382)
    data = json.loads((REPO / "instances" / "example-workshop" / "content" / "external-display"
                       / "layout.json").read_text(encoding="utf-8"))
    data["px_per_m"] = 233.3
    data["floor"] = {**data["floor"], "width_m": 15.90, "depth_m": 8.64}
    assert page_viewport("floor", Layout.from_dict(data)) == (3709, 2016)
    data["floor"] = {**data["floor"], "width_px": 3710, "depth_px": 2015}
    layout = Layout.from_dict(data)
    assert page_viewport("floor", layout) == (3710, 2015)
    geometry = layout.page_geometry()["floor"]
    assert (geometry["width_px"], geometry["depth_px"]) == (3710, 2015)
