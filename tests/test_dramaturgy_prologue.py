# CoThinker — tests/test_dramaturgy_prologue.py: the one-day prologue check
# as a second dramaturgy-checks consumer (issue #100)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Rule of two: the one-day format's prologue check (`blocks.write_text.prologue.prologue_check`)
also runs as a `dramaturgy-checks` check, wrapping its violations into `Finding`s
(`tests/golden/dramaturgy_checks/prologue_findings_*`, invented scene data, no real content).

python3 -m pytest -q tests/test_dramaturgy_prologue.py
"""
from __future__ import annotations

import json
from pathlib import Path

from shared.modules import CoreEvent
from shared.surface import ViewIntent

from plugins.dramaturgy_checks import DramaturgyChecksPlugin, card_fidelity, evidence, mechanics
from plugins.dramaturgy_checks.prologue import prologue_findings

GOLDEN = Path(__file__).parent / "golden" / "dramaturgy_checks"


def _cases(prefix: str) -> list[tuple[str, dict, list]]:
    cases = []
    for inp in sorted(GOLDEN.glob(f"{prefix}_*.input.json")):
        name = inp.name[: -len(".input.json")]
        data = json.loads(inp.read_text(encoding="utf-8"))
        expected = json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8"))
        cases.append((name, data, expected))
    assert cases, f"no golden cases found for prefix {prefix!r}"
    return cases


def _as_dicts(findings) -> list[dict]:
    return [f.as_dict() for f in findings]


def test_prologue_check_matches_golden():
    for name, data, expected in _cases("prologue_findings"):
        findings = prologue_findings(data["text"], data["inp"], data["names"])
        assert _as_dicts(findings) == expected, name


class _FakeCtx:
    def __init__(self) -> None:
        self.emitted: list = []

    def emit(self, intent) -> None:
        self.emitted.append(intent)


class _StubPrologueReader:
    def __init__(self, raw: dict) -> None:
        self._raw = raw

    def read(self) -> dict:
        return self._raw


def _ready_event(version: int) -> CoreEvent:
    return CoreEvent("block_output", {
        "from": "write-text",
        "intent_id": "write-text:scene_state",
        "payload": {"state": "ready", "version": version, "prologue": {}},
    })


def _violating_raw(version: int) -> dict:
    return {"version": version, "text": "Narration too short.", "inp": {}, "names": []}


def test_findings_emitted_as_status():
    block = DramaturgyChecksPlugin()
    ctx = _FakeCtx()
    reader = _StubPrologueReader(_violating_raw(1))
    block.start(ctx, {"mode": "prologue", "prologue_reader": reader})

    block.on_event(_ready_event(1))

    assert len(ctx.emitted) == 1
    intent = ctx.emitted[0]
    assert isinstance(intent, ViewIntent)
    assert intent.id == "checks:prologue"
    assert intent.block == "dramaturgy-checks"
    assert intent.kind == "status"
    assert intent.payload["version"] == 1
    assert intent.payload["counts"] == {"hard": 5}


def test_long_mode_unchanged():
    for name, data, expected in _cases("ghost_figures"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.ghost_figures(view)) == expected, name

    block = DramaturgyChecksPlugin()
    ctx = _FakeCtx()
    block.start(ctx, {})
    assert block.tools() == []

    out = block.on_event(_ready_event(1))
    assert out == ()
    assert ctx.emitted == []


def test_check_runs_once_per_text_version():
    block = DramaturgyChecksPlugin()
    ctx = _FakeCtx()
    reader = _StubPrologueReader(_violating_raw(1))
    block.start(ctx, {"mode": "prologue", "prologue_reader": reader})

    block.on_event(_ready_event(1))
    block.on_event(_ready_event(1))
    assert len(ctx.emitted) == 1

    reader._raw = _violating_raw(2)
    block.on_event(_ready_event(2))
    assert len(ctx.emitted) == 2
