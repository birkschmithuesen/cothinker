# CoThinker — surfaces/external_display: graph node labels sit outside the node circle
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_graph_labels.py

Issue #308: on the wall-graph state the "Budget" label overlapped its node. The label is placed
outside the node circle, in SVG units that do not depend on the viewport size."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"
node_only = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _placements(count: int):
    script = ('globalThis.document = { getElementById: () => null }; globalThis.location = { search: "" };'
              f'const m = await import("{(STATIC / "projection.js").as_uri()}");'
              f"console.log(JSON.stringify(m.graphLayout({count})));")
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@node_only
@pytest.mark.parametrize("count", [1, 2, 3, 5])
def test_label_text_box_does_not_touch_its_node_circle(count):
    for p in _placements(count):
        top, bottom = p["labelY"] - p["fontSize"], p["labelY"]   # baseline-anchored text box
        assert top >= p["y"] + p["r"] or bottom <= p["y"] - p["r"], p


def test_label_font_size_does_not_depend_on_the_viewport():
    css = (STATIC / "projection.html").read_text(encoding="utf-8")
    rule = re.search(r"#graph text\s*\{([^}]*)\}", css).group(1)
    assert "vh" not in rule, rule   # vh in SVG user units made the label size follow the window
