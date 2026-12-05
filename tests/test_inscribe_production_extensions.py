# CoThinker — tests for the InScribe template's workbench/term-board extensions
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The two front-end renderers shipped with the InScribe template, plugged
into the production surface's extension point (ADR 0007): the workbench
(`templates/inscribe/extensions/workbench/`) and the term board
(`templates/inscribe/extensions/term-board/`). Each claims exactly one
`ViewIntent` kind for intents whose id starts with its declared prefix
(`surfaces/inscribe_production/extensions.py` does the actual matching;
covered for the mechanism itself by
`tests/test_inscribe_production_surface.py::test_extension_point_claims_by_prefix_and_kind`).

The two renderers' client-side behaviour -- the workbench appends a new
item without reordering what is already shown, the term board's ranking
matches the server's golden board -- is run for real under node, the same
pattern as `tests/test_stage_js.py`.

python3 -m pytest -q tests/test_inscribe_production_extensions.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from shared.surface import ViewIntent  # noqa: E402
from surfaces.inscribe_production.extensions import load_extensions  # noqa: E402

TEMPLATE_DIR = REPO / "templates" / "inscribe"
WORKBENCH_JS = TEMPLATE_DIR / "extensions" / "workbench" / "workbench.js"
TERM_BOARD_JS = TEMPLATE_DIR / "extensions" / "term-board" / "term-board.js"
GOLDEN = REPO / "tests" / "golden" / "capture_terms" / "board_basics.expected.json"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _intent(intent_id: str, kind: str, payload: object | None = None) -> ViewIntent:
    return ViewIntent(id=intent_id, block="demo", kind=kind, audience="room",
                      payload=payload if payload is not None else {})


def test_extensions_load_from_template_dir():
    extensions = load_extensions(TEMPLATE_DIR)
    assert {e.id for e in extensions} == {"workbench", "term-board"}
    by_id = {e.id: e for e in extensions}
    assert by_id["workbench"].intent_prefix == "piece:"
    assert by_id["workbench"].kind == "artefact"
    assert by_id["term-board"].intent_prefix == "terms:"
    assert by_id["term-board"].kind == "choice_list"


def test_workbench_claims_only_piece_prefix():
    extensions = load_extensions(TEMPLATE_DIR)
    assert extensions.claiming(_intent("piece:workbench", "artefact")).id == "workbench"
    # a different kind at the same prefix: not claimed
    assert extensions.claiming(_intent("piece:workbench", "prompt")) is None
    # a different prefix, even a near-miss substring: not claimed
    assert extensions.claiming(_intent("terms:board", "artefact")) is None
    assert extensions.claiming(_intent("piecework:1", "artefact")) is None


def test_term_board_claims_only_terms_prefix():
    extensions = load_extensions(TEMPLATE_DIR)
    assert extensions.claiming(_intent("terms:board", "choice_list")).id == "term-board"
    # a different kind at the same prefix: not claimed
    assert extensions.claiming(_intent("terms:board", "artefact")) is None
    # a different prefix: not claimed
    assert extensions.claiming(_intent("piece:workbench", "choice_list")) is None
    assert extensions.claiming(_intent("other-terms:1", "choice_list")) is None


def test_no_python_in_templates_dir():
    assert list((REPO / "templates").rglob("*.py")) == []


# --------------------------------------------------------------------- node

# A DOM small enough to be honest about what it fakes: elements, attributes,
# a flat child list (array order IS DOM order), classList, and a fixed
# bounding rect -- the FLIP transform itself is a visual effect this
# harness cannot see and does not try to.
_DOM_STUB = r"""
function ClassList() { this._set = {}; }
ClassList.prototype.add = function (c) { this._set[c] = true; };
ClassList.prototype.remove = function (c) { delete this._set[c]; };
ClassList.prototype.toggle = function (c, on) { if (on) { this.add(c); } else { this.remove(c); } };
ClassList.prototype.contains = function (c) { return !!this._set[c]; };

function El(tag) {
  this.tag = tag; this._attrs = {}; this._text = ''; this._kids = [];
  this.classList = new ClassList(); this.style = {};
}
El.prototype.getAttribute = function (k) {
  return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null;
};
El.prototype.setAttribute = function (k, v) { this._attrs[k] = String(v); };
El.prototype.appendChild = function (c) { this._kids.push(c); return c; };
El.prototype.removeChild = function (c) {
  var i = this._kids.indexOf(c);
  if (i >= 0) { this._kids.splice(i, 1); }
  return c;
};
El.prototype.getBoundingClientRect = function () { return { top: 0 }; };
Object.defineProperty(El.prototype, 'firstChild', { get: function () { return this._kids[0] || null; } });
// A browser's `children` is an HTMLCollection: indexable, `length`, `item()`,
// and NO Array methods (no forEach/map). Mirror that so code that calls an
// Array method on it fails here as it does in a real browser.
function Coll(items) {
  for (var i = 0; i < items.length; i += 1) { this[i] = items[i]; }
  this.length = items.length;
}
Coll.prototype.item = function (i) { return this[i] || null; };
Object.defineProperty(El.prototype, 'children', { get: function () { return new Coll(this._kids); } });
function arr(c) { return Array.prototype.slice.call(c); }
Object.defineProperty(El.prototype, 'textContent', {
  get: function () { return this._text; },
  set: function (v) { this._text = String(v); },
});

global.document = { createElement: function (tag) { return new El(tag); } };
global.window = { matchMedia: function () { return { matches: false }; } };
// The module's own IIFE closes over its `global` argument as "the global
// object for this environment" (`window` in a browser) -- it reaches
// `document`/`requestAnimationFrame`/`setTimeout` off of THAT, not off of
// node's own `global`, so the stand-in must carry the same properties.
global.window.document = global.document;
global.window.requestAnimationFrame = function (fn) { fn(); };
global.window.setTimeout = function () {};
global.requestAnimationFrame = global.window.requestAnimationFrame;
global.setTimeout = global.window.setTimeout;
"""


def _run_node(script: str, timeout: int = 20) -> subprocess.CompletedProcess:
    return subprocess.run([shutil.which("node") or "node", "-e", script],
                          capture_output=True, text=True, timeout=timeout)


def _last_json(run: subprocess.CompletedProcess) -> dict:
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_workbench_appends_new_item_without_reordering():
    script = _DOM_STUB + WORKBENCH_JS.read_text(encoding="utf-8") + r"""
var list = document.createElement('ul');

var first = {
  piece_summary: { scenes: [
    { order: 1, phase: 'p1', title: 'Opening', has_gap: false },
    { order: 2, phase: 'p1', title: 'Middle', has_gap: false },
  ] },
  stale: { scenes: [] }, pending_count: 0,
};
window.CoThinkerWorkbench.applyWorkbench(list, first);
var afterFirst = arr(list.children).map(function (li) { return li.getAttribute('data-scene-order'); });

// The second payload lists scene 2 BEFORE scene 1 and edits its title, plus
// a brand-new scene 3 marked stale -- the rule under test is that the DOM
// order of the two already-shown scenes must not move, and the new one
// lands at the end regardless of where the payload put it.
var second = {
  piece_summary: { scenes: [
    { order: 2, phase: 'p1', title: 'Middle (revised)', has_gap: false },
    { order: 1, phase: 'p1', title: 'Opening', has_gap: false },
    { order: 3, phase: 'p2', title: 'New scene', has_gap: true },
  ] },
  stale: { scenes: [3] }, pending_count: 2,
};
window.CoThinkerWorkbench.applyWorkbench(list, second);
var afterSecond = arr(list.children).map(function (li) {
  return { order: li.getAttribute('data-scene-order'), text: li.textContent,
           stale: li.classList.contains('stale'), gap: li.classList.contains('gap') };
});

console.log(JSON.stringify({
  afterFirst: afterFirst, afterSecond: afterSecond,
  pending: window.CoThinkerWorkbench.pendingCount(second),
}));
"""
    out = _last_json(_run_node(script))
    assert out["afterFirst"] == ["1", "2"]
    # DOM order stays [1, 2] (unchanged), the new scene 3 is appended last --
    # even though the payload above lists 2 before 1.
    assert [row["order"] for row in out["afterSecond"]] == ["1", "2", "3"]
    middle = out["afterSecond"][1]
    assert "Middle (revised)" in middle["text"] and middle["stale"] is False
    newest = out["afterSecond"][2]
    assert "New scene" in newest["text"] and newest["stale"] is True and newest["gap"] is True
    assert out["pending"] == 2


def test_term_board_renders_counts_matches_golden():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    entries = golden["entries"]
    script = _DOM_STUB + TERM_BOARD_JS.read_text(encoding="utf-8") + r"""
var payload = { terms: %(entries)s, selectable: false };
var view = window.CoThinkerTermBoard.buildBoardView(payload);

var list = document.createElement('ol');
var counters = document.createElement('p');
var rendered = window.CoThinkerTermBoard.applyTermBoard(list, counters, payload);
var domOrder = arr(list.children).map(function (li) { return li.getAttribute('data-term'); });

console.log(JSON.stringify({
  view: view, domOrder: domOrder, counters: counters.textContent,
  renderedOrder: rendered.order,
}));
""" % {"entries": json.dumps(entries)}
    out = _last_json(_run_node(script))

    assert out["view"]["order"] == golden["top_terms"]
    assert out["view"]["counts"] == {"favorite": 1, "candidate": 2, "dropped": 0, "total": 3}
    # top (non-dropped, first 5) marks every entry here -- only 3 exist
    assert out["view"]["rows"][0]["top"] is True

    # the real DOM render matches the same order and counts
    assert out["domOrder"] == golden["top_terms"]
    assert out["counters"] == "1/2/0"
    assert out["renderedOrder"] == golden["top_terms"]


# ------------------------------------------------------------- bootstrap

# The page-side wiring: the REAL rendered fragment (data-payload attribute as
# the server writes it) is turned into stand-in elements, the REAL extension JS
# runs against them, and the MutationObserver callback it registers is fired by
# hand to stand in for the page script's `panel.innerHTML = ...` swap.
_PAGE_STUB = r"""
var roots = [];
var observerCallbacks = [];
function mkRoot(cls, payloadAttr, parts) {
  var el = new El('div');
  el.classList.add(cls);
  el.setAttribute('data-payload', payloadAttr);
  el._q = {};
  parts.forEach(function (p) { el._q['.' + p] = new El('x'); });
  return el;
}
El.prototype.querySelector = function (sel) { return (this._q || {})[sel] || null; };
document.readyState = 'complete';
document.addEventListener = function () {};
document.documentElement = {};
document.querySelectorAll = function (sel) {
  var cls = sel.split('[')[0].slice(1);
  return roots.filter(function (r) { return r.classList.contains(cls); });
};
window.MutationObserver = function (cb) {
  this.observe = function () { observerCallbacks.push(cb); };
};
"""


def _rendered_payload_attr(intent: ViewIntent) -> str:
    import html
    import re
    extensions = load_extensions(TEMPLATE_DIR)
    fragment = extensions.claiming(intent).render(intent)
    return html.unescape(re.search(r'data-payload="([^"]*)"', fragment).group(1))


def test_workbench_bootstrap_renders_fragment_once_and_after_a_swap():
    attr = _rendered_payload_attr(_intent("piece:workbench", "artefact", {
        "piece_summary": {"scenes": [
            {"order": 1, "phase": "p1", "title": "Opening", "has_gap": False},
            {"order": 2, "phase": "p1", "title": "Middle", "has_gap": True}]},
        "stale": {"scenes": [2]}, "pending_count": 2}))
    script = _DOM_STUB + _PAGE_STUB + WORKBENCH_JS.read_text(encoding="utf-8") + (
        "\nvar attr = %s;\n" % json.dumps(attr)) + r"""
var first = mkRoot('workbench', attr, ['workbench-scenes', 'workbench-pending']);
roots = [first];
var started = observerCallbacks.length;   // the script registered its observer at load
var drawn1 = window.CoThinkerWorkbench.scan();
var scenes1 = first._q['.workbench-scenes'].children.length;
var drawn2 = window.CoThinkerWorkbench.scan();            // idempotent
var scenes2 = first._q['.workbench-scenes'].children.length;
var pending1 = first._q['.workbench-pending'].textContent;

// the panel is swapped: a new element with the same payload, nothing drawn yet
var second = mkRoot('workbench', attr, ['workbench-scenes', 'workbench-pending']);
roots = [second];
var before = second._q['.workbench-scenes'].children.length;
observerCallbacks.forEach(function (cb) { cb([]); });
console.log(JSON.stringify({
  started: started, drawn1: drawn1, scenes1: scenes1, drawn2: drawn2, scenes2: scenes2,
  pending1: pending1, before: before,
  after: second._q['.workbench-scenes'].children.length,
  pending2: second._q['.workbench-pending'].textContent,
  stale: !!second._q['.workbench-scenes'].children[1]
    && second._q['.workbench-scenes'].children[1].classList.contains('stale'),
}));
"""
    out = _last_json(_run_node(script))
    assert out["started"] == 1
    assert out["drawn1"] == 1 and out["scenes1"] == 2 and out["pending1"] == "2"
    assert out["drawn2"] == 0 and out["scenes2"] == 2        # no second render
    assert out["before"] == 0                                 # the swapped-in element is empty
    assert out["after"] == 2 and out["pending2"] == "2"       # the observer re-scanned it
    assert out["stale"] is True


def test_term_board_bootstrap_renders_fragment_once_and_after_a_swap():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    attr = _rendered_payload_attr(_intent("terms:board", "choice_list",
                                          {"terms": golden["entries"], "selectable": False}))
    script = _DOM_STUB + _PAGE_STUB + TERM_BOARD_JS.read_text(encoding="utf-8") + (
        "\nvar attr = %s;\n" % json.dumps(attr)) + r"""
var parts = ['term-board-list', 'term-board-counts'];
var first = mkRoot('term-board', attr, parts);
roots = [first];
var drawn1 = window.CoThinkerTermBoard.scan();
var order1 = arr(first._q['.term-board-list'].children).map(function (li) { return li.getAttribute('data-term'); });
var drawn2 = window.CoThinkerTermBoard.scan();
var second = mkRoot('term-board', attr, parts);
roots = [second];
observerCallbacks.forEach(function (cb) { cb([]); });
console.log(JSON.stringify({
  drawn1: drawn1, order1: order1, drawn2: drawn2,
  counts1: first._q['.term-board-counts'].textContent,
  order2: arr(second._q['.term-board-list'].children).map(function (li) { return li.getAttribute('data-term'); }),
  counts2: second._q['.term-board-counts'].textContent,
}));
"""
    out = _last_json(_run_node(script))
    assert out["drawn1"] == 1 and out["order1"] == golden["top_terms"]
    assert out["counts1"] == "1/2/0" and out["drawn2"] == 0
    assert out["order2"] == golden["top_terms"] and out["counts2"] == "1/2/0"
