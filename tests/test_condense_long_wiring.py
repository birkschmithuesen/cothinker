# CoThinker — the long format's template wires the condense block's two long modes
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_condense_long_wiring.py"""
from __future__ import annotations

from pathlib import Path

from plugins.condense import CondensePlugin
from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.surface import ViewIntent
from shared.templates import load_template
from surfaces.inscribe_workshop.wire import TableWire

TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "templates" / "inscribe" / "template.toml"


def test_template_loaded_by_the_real_runtime_instantiates_both_condense_modes(tmp_path):
    template = load_template(TEMPLATE_PATH, format="production")
    rt = SessionRuntime(RuntimeConfig(template=template, session_dir=tmp_path / "session",
                                      group_dir=tmp_path / "group", language="en",
                                      log=lambda m: None))
    interview = rt.get("condense")
    summary = rt.get("condense-phase-summary")
    assert type(interview) is CondensePlugin and type(summary) is CondensePlugin
    assert interview is not summary
    assert (interview.id, summary.id) == ("condense", "condense-phase-summary")
    assert "condense" not in rt.missing_blocks
    rt.start()
    assert interview._mode == "interview"
    assert summary._mode == "phase-summary"


def test_workshop_format_condense_is_unchanged():
    refs = {r.id: r.config for r in load_template(TEMPLATE_PATH, format="workshop").blocks}
    assert "mode" not in refs["condense"] and "block" not in refs["condense"]
    assert "condense-phase-summary" not in refs


def test_condense_wire_prefix_covers_both_long_modes():
    """The workshop wire's `condense:` prefix rule passes the artefact payloads of
    `condense:interview` and `condense:phase-summary` through unchanged."""
    for intent_id, payload in (
            ("condense:interview", {"mode": "interview", "summary": "S", "findings": []}),
            ("condense:phase-summary", {"mode": "phase-summary", "text": "T"})):
        out = TableWire("01", ["5", "6"], start_from_desk=False).on_intent(
            ViewIntent(id=intent_id, block="condense", kind="artefact", audience="room",
                       payload=payload))
        assert out == [("condense", payload)], intent_id


def _active_in_each_phase(tmp_path) -> dict:
    template = load_template(TEMPLATE_PATH, format="production")
    rt = SessionRuntime(RuntimeConfig(template=template, session_dir=tmp_path / "session",
                                      group_dir=tmp_path / "group", language="en",
                                      log=lambda m: None))
    rt.start()
    seen = {}
    for phase in template.phases:
        assert rt.advance(phase.id, "test") or rt.phases.current().id == phase.id
        seen[phase.id] = "condense-phase-summary" in rt.host._active
    return seen


def test_phase_summary_instance_is_active_in_interviews_and_frame_only(tmp_path):
    seen = _active_in_each_phase(tmp_path)
    assert {p for p, on in seen.items() if on} == {"interviews", "frame"}
