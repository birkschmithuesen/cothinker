# CoThinker — surfaces/external_display: the default room has sane fixed table spots
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_default_room.py

Issue #308: without an instance the floor used the optimiser on an 8x8 m floor, which reached
2 m spacing, so seat rings of neighbouring tables overlapped. The default room now gives every
table a fixed spot in front of its wall, and the optimiser warns when two seat rings overlap."""
from __future__ import annotations

import itertools
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from surfaces.external_display.layout import default_layout

STATIC = Path(__file__).resolve().parents[1] / "static"
SEAT_RING_R_M = 1.35 + 0.5 / 2     # MARKER_R_M + half MARKER_DIAMETER_M (floor-config.js)
# the floor edge each wall is unfolded to (ROOM_UNFOLD in floor-config.js)
EDGE_OF_WALL = {"front": "left", "right": "top", "back": "right", "left": "bottom"}


def _spots() -> dict[int, tuple[float, float]]:
    floor = default_layout().page_geometry()["floor"]
    return {p["table"]: (p["x_m"], p["y_m"]) for p in floor["table_positions_m"]}


def test_default_room_gives_every_table_a_fixed_spot():
    tables = default_layout().group_tables
    assert sorted(_spots()) == sorted(tables), "default room has no fixed table spots"


def test_default_room_seat_rings_do_not_overlap():
    for (a, pa), (b, pb) in itertools.combinations(_spots().items(), 2):
        assert math.dist(pa, pb) >= 2 * SEAT_RING_R_M, (a, b)


def test_default_room_tables_stand_in_front_of_their_wall_inside_the_floor():
    layout = default_layout()
    floor = layout.page_geometry()["floor"]
    for table, (x, y) in _spots().items():
        wall = layout.groups[table][0] if isinstance(layout.groups, dict) else None
        assert SEAT_RING_R_M <= x <= floor["width_m"] - SEAT_RING_R_M, table
        assert SEAT_RING_R_M <= y <= floor["depth_m"] - SEAT_RING_R_M, table
        distance_to_edge = {"left": x, "top": y, "right": floor["width_m"] - x,
                            "bottom": floor["depth_m"] - y}[EDGE_OF_WALL[wall]]
        assert distance_to_edge <= 2.5, (table, wall)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_optimizer_warns_when_two_seat_rings_overlap():
    script = (
        f'import {{ optimizedPositions }} from "{(STATIC / "floor-layout.js").as_uri()}";'
        "const warnings = []; console.warn = (m) => warnings.push(String(m));"
        # 8 tables on 800x800 px at 100 px/m: the optimiser cannot keep 3.2 m between rings
        "optimizedPositions([1,2,3,4,5,6,7,8], { minX: 150, maxX: 650, minY: 150, maxY: 650, seed: 1,"
        " ringRadiusPx: 160 });"
        "console.log(JSON.stringify(warnings));")
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, check=True).stdout
    warnings = json.loads(out)
    assert warnings and "seat rings overlap" in warnings[0], warnings
