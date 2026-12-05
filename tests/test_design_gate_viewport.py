# CoThinker — design gate: render viewport per surface page (issue #308)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The sign-off render sizes its viewport to the page it shows. A floor page of 800x800 drawn
into the old fixed 1280x800 viewport filled only ~62 % of the picture (#82 contact sheet)."""
from __future__ import annotations

from pathlib import Path

from shared import instance as instance_mod
from surfaces.external_display.layout import default_layout, load_layout
from tools.design_gate.viewport import page_viewport

REPO = Path(__file__).resolve().parents[1]


def test_floor_viewport_is_the_floor_canvas_not_a_fixed_1280x800():
    width, height = page_viewport("floor", default_layout())
    floor = default_layout().page_geometry()["floor"]
    assert (width, height) == (round(floor["width_m"] * 100), round(floor["depth_m"] * 100))
    assert (width, height) != (1280, 800)


def test_floor_viewport_follows_the_instance_floor():
    layout = load_layout(instance_mod.load(REPO / "instances" / "example-workshop"))
    assert page_viewport("floor", layout) == (1500, 840)


def test_wall_viewport_is_the_whole_panorama():
    assert page_viewport("wall", default_layout()) == (3200, 400)


def test_projection_views_get_a_screen_not_the_panorama():
    assert page_viewport("wall", default_layout(), "graph") == (1280, 800)
