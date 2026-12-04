# CoThinker — surfaces/inscribe_workshop: table-state.js under node
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`table-state.js` is pure and DOM-free by its own docstring ("No DOM
here, so node can test it"), yet nothing in this repo had ever run it --
the wire-shape defect this file guards against (issue #65) reached as
far as a socket-line assertion in
`tests/test_inscribe_workshop_surface.py` and no further: the phone's own
`applyEvent` never actually saw the message.

This test imports the real, unmodified `table-state.js` as an ES module
under node (its exports are plain named functions, so no DOM stand-in is
needed, unlike `tests/test_stage_js.py`'s served-page scripts) and feeds
it the exact message `surfaces/inscribe_workshop/wire.py`'s
`block_output_message()` produces for a capture-bullets table-mode
`block_output` payload -- proving the two sides of the wire actually
agree, not just that a JSON line was sent.

    python3 -m pytest -q tests/test_table_state_js.py

Skipped without node.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from surfaces.inscribe_workshop import wire  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("node") is None,
                                reason="node not installed")

TABLE_STATE_JS = ROOT / "surfaces" / "inscribe_workshop" / "static" / "table-state.js"

DRIVER = """
import {{ initialState, applyEvent }} from {module_path};
const ev = JSON.parse(process.argv[2]);
const s = initialState();
const dirty = applyEvent(s, ev);
console.log(JSON.stringify({{ dirty, person: ev.person ? s.people[ev.person] : null }}));
"""


def _run_apply_event(ev: dict, tmp_path: Path) -> dict:
    driver = tmp_path / "run.mjs"
    driver.write_text(DRIVER.format(module_path=json.dumps(str(TABLE_STATE_JS))),
                       encoding="utf-8")
    run = subprocess.run([shutil.which("node") or "node", str(driver), json.dumps(ev)],
                         capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_a_bullets_live_message_from_the_wire_actually_renders(tmp_path):
    """The exact message `wire.block_output_message` produces for a
    capture-bullets table-mode `block_output` payload must be a message
    `applyEvent` renders onto the answering person's own state -- not one
    that falls through to `default: return []`."""
    payload = {"from": "capture-bullets", "kind": "bullet", "answer_id": "answer-1",
               "person": "P1", "bullets": ["I want three-week rehearsals"],
               "terms": [{"label": "shorter rehearsals", "note": 0, "evidence": "e"}],
               "final": True}
    got = wire.block_output_message(payload)
    assert got is not None
    typ, out = got
    ev = {"type": typ, **out}

    out_js = _run_apply_event(ev, tmp_path)
    assert out_js["dirty"] == ["person:P1"]
    person = out_js["person"]
    assert person["bullets"] == ["I want three-week rehearsals"]
    assert person["bulletTerms"] == ["shorter rehearsals"]


def test_an_unrendered_message_type_is_the_red_this_test_would_have_caught(tmp_path):
    """A message `applyEvent` genuinely does not know falls through to
    `default: return []` and touches no person -- this is what the
    previous "bullet"/"echo" top-level types did to the phone."""
    ev = {"type": "bullet", "answer_id": "answer-1", "person": "P1",
          "text": "I want three-week rehearsals", "term": "shorter rehearsals", "final": True}
    out_js = _run_apply_event(ev, tmp_path)
    assert out_js["dirty"] == []
    assert out_js["person"]["bullets"] == []
