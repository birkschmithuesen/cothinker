# CoThinker — surfaces/external_display: the wall headline is fitted or wrapped, never clipped
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_hint_fit.py

Issue #308: the headline on the wall states was cut off at the right edge. The font is scaled
down towards a minimum; a line still wider than its box at that minimum used to be clipped
(`overflow: hidden; white-space: nowrap`). It must wrap instead."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _run(expr: str):
    script = (f'import {{ fitHintFontPx, hintNeedsWrap }} from "{(STATIC / "wall-hint-fit.js").as_uri()}";'
              f"console.log(JSON.stringify({expr}));")
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_headline_fitting_the_box_does_not_wrap():
    font = _run("fitHintFontPx(1000, 45, 10, 900)")
    assert _run(f"hintNeedsWrap(1000, 45, {font}, 900)") is False


def test_headline_wider_than_the_box_at_the_minimum_font_wraps_instead_of_clipping():
    # 4000 px wide at 45 px, box 900 px: the minimum font (10 px) still gives 889 px... use a
    # longer line so even the minimum overflows
    font = _run("fitHintFontPx(8000, 45, 10, 900)")
    assert font == 10
    assert _run(f"hintNeedsWrap(8000, 45, {font}, 900)") is True
