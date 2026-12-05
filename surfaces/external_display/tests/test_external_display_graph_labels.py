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


def _drawn(count: int):
    """Run the REAL projection.js against a recording DOM stub: the page polls
    /wall/projection.json (stubbed), draws the graph, and the emitted SVG children come back."""
    nodes = [{"id": f"n{i}", "label": f"Node {i}"} for i in range(count)]
    edges = [{"from": f"n{i}", "to": f"n{(i + 1) % count}"} for i in range(count)] if count > 1 else []
    script = f"""
const mk = (tag) => ({{ tag, attrs: {{}}, children: [], style: {{}}, text: "",
  setAttribute(k, v) {{ this.attrs[k] = v; }}, appendChild(c) {{ this.children.push(c); }},
  replaceChildren() {{ this.children = []; }}, querySelector: () => mk("x") }});
const graph = mk("svg");
globalThis.document = {{ getElementById: (id) => (id === "graph" ? graph : mk("div")),
  createElementNS: (ns, tag) => mk(tag) }};
globalThis.location = {{ search: "?view=graph&t=x" }};
globalThis.setTimeout = () => 0; globalThis.setInterval = () => 0;
globalThis.fetch = async () => ({{ ok: true, json: async () => ({{ now_ms: 0,
  graph: {{ nodes: {json.dumps(nodes)}, edges: {json.dumps(edges)} }} }}) }});
await import("{(STATIC / "projection.js").as_uri()}");
await new Promise((r) => setImmediate(r));
console.log(JSON.stringify(graph.children.map((c) => ({{ tag: c.tag, attrs: c.attrs }}))));
"""
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _label_font_px() -> float:
    css = (STATIC / "projection.html").read_text(encoding="utf-8")
    rule = re.search(r"#graph text\s*\{([^}]*)\}", css).group(1)
    return float(re.search(r"font-size:\s*([\d.]+)px", rule).group(1))


@node_only
@pytest.mark.parametrize("count", [1, 3, 5])
def test_drawn_graph_labels_do_not_touch_the_drawn_node_circles(count):
    """drawGraph() must place what graphLayout() computes: check the emitted <circle>/<text>."""
    drawn = _drawn(count)
    circles = [float(c["attrs"]["cy"]) for c in drawn if c["tag"] == "circle"]
    radii = [float(c["attrs"]["r"]) for c in drawn if c["tag"] == "circle"]
    texts = [float(c["attrs"]["y"]) for c in drawn if c["tag"] == "text"]
    assert len(circles) == len(texts) == count
    font = _label_font_px()
    for cy, r, y in zip(circles, radii, texts):
        assert y - font >= cy + r or y <= cy - r, (cy, r, y)


@node_only
def test_drawn_label_font_matches_the_layout_font_size():
    assert _label_font_px() == _placements(1)[0]["fontSize"]


def test_label_font_size_does_not_depend_on_the_viewport():
    css = (STATIC / "projection.html").read_text(encoding="utf-8")
    rule = re.search(r"#graph text\s*\{([^}]*)\}", css).group(1)
    assert "vh" not in rule, rule   # vh in SVG user units made the label size follow the window
