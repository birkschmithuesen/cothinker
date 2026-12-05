# CoThinker — surfaces/external_display: the wall headline is fitted into the wall width
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_hint_fit.py

Issue #308: the headline on the wall states looked cut off at the right edge in the sign-off
render. That clip came from the render viewport (tools/design_gate/viewport.py), not from the
headline code. The font is still scaled down towards a minimum; `hintNeedsWrap` is a harmless
guard for a line wider than the box even at that minimum (unreachable with real copy).

wall.js's refitHint() delegates to `fitHintElement`; these tests drive it with a stub element."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _run(expr: str):
    script = (f'import {{ fitHintFontPx, hintNeedsWrap, hintBoxStyle, fitHintElement }} '
              f'from "{(STATIC / "wall-hint-fit.js").as_uri()}";'
              f"console.log(JSON.stringify({expr}));")
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _fit(measured: float, nominal: float = 45, minimum: float = 10, wall: float = 1000,
         max_width: float = 920):
    """The style the stub hint element ends up with after fitHintElement()."""
    return _run(f"(() => {{ const el = {{ style: {{}} }};"
                f" fitHintElement(el, {{ measured: {measured}, nominal: {nominal}, min: {minimum},"
                f" maxWidth: {max_width}, wallWidth: {wall} }}); return el.style; }})()")


def test_headline_fitting_the_box_does_not_wrap():
    font = _run("fitHintFontPx(1000, 45, 10, 900)")
    assert _run(f"hintNeedsWrap(1000, 45, {font}, 900)") is False


def test_guard_wraps_a_line_wider_than_the_box_at_the_minimum_font():
    font = _run("fitHintFontPx(8000, 45, 10, 900)")
    assert font == 10
    assert _run(f"hintNeedsWrap(8000, 45, {font}, 900)") is True


def test_hint_element_is_scaled_to_fit_and_stays_on_one_line():
    style = _fit(measured=1840)          # twice the box at the nominal font: fitted to half
    assert style["fontSize"] == "22.5px"
    assert (style["whiteSpace"], style["overflow"], style["padding"]) == ("nowrap", "hidden", "0")
    assert style["boxSizing"] == "border-box"


def test_hint_element_guard_wraps_inside_side_padding_when_the_minimum_font_still_overflows():
    style = _fit(measured=8000)          # 8000 * 10/45 = 1778 px > 920 px even at the minimum
    assert style["fontSize"] == "10px"
    assert (style["whiteSpace"], style["overflow"], style["padding"]) == ("normal", "visible", "0 40px")


def test_hint_box_style_is_the_one_the_element_gets():
    assert _run("hintBoxStyle(8000, 45, 10, 920, 1000)") == {
        "whiteSpace": "normal", "overflow": "visible", "padding": "0 40px"}
