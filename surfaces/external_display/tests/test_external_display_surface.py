# CoThinker — surfaces/external_display: wall, floor and room projection
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_surface.py

Thin module-local check; the behaviour tests live in tests/test_external_display.py."""
from __future__ import annotations

from pathlib import Path

from surfaces.external_display.layout import default_layout
from surfaces.external_display.render import WallState

HERE = Path(__file__).resolve().parents[1]


def test_surface_ships_its_entry_points():
    for name in ("app.py", "layout.py", "render.py", "states.toml", "README.md"):
        assert (HERE / name).is_file(), name


def test_default_layout_and_wall_state_import():
    assert default_layout() is not None
    assert WallState is not None
