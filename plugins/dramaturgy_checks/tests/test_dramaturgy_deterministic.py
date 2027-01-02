# CoThinker — plugins/dramaturgy_checks/tests/test_dramaturgy_deterministic.py: deterministic
# dramaturgy checks (issue #74)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One test per check family of `plugins/dramaturgy_checks`, each looping its
golden cases under `tests/golden/dramaturgy_checks/` (invented scene data,
no real group's names or content; counts and labels cross-checked against
the archive's frozen `dramaturgie/mechanik.py`/`kartentreue.py`/`beleg.py`
at its frozen final tag, with the generated finding text translated to
English except the Chekhov check, which stays German on purpose).

python3 -m pytest -q plugins/dramaturgy_checks/tests
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.dramaturgy_checks import card_fidelity, evidence, mechanics

# The golden fixtures stay in the shared tree under tests/golden/.
GOLDEN = Path(__file__).resolve().parents[3] / "tests" / "golden" / "dramaturgy_checks"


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


def test_name_stability():
    for name, data, expected in _cases("name_stability"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.name_stability(view)) == expected, name


def test_ghost_figures():
    for name, data, expected in _cases("ghost_figures"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.ghost_figures(view)) == expected, name


def test_cast_vs_speakers():
    for name, data, expected in _cases("cast_vs_speakers"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.cast_vs_speakers(view)) == expected, name


def test_first_appearance():
    for name, data, expected in _cases("first_appearance"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.first_appearance(view)) == expected, name


def test_chekhov_candidates():
    for name, data, expected in _cases("chekhov_candidates"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.chekhov_findings(view)) == expected, name


def test_form_distribution():
    for name, data, expected in _cases("form_distribution"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.form_distribution(view)) == expected, name


def test_speaking_share():
    for name, data, expected in _cases("speaking_share"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.speaking_share(view)) == expected, name


def test_focus():
    for name, data, expected in _cases("focus"):
        view = mechanics.from_piece(data["piece"])
        assert _as_dicts(mechanics.focus(view)) == expected, name


def _scene(data: dict) -> dict:
    scene_id = data["scene"]
    return next(s for s in data["piece"]["scenes"] if s["id"] == scene_id)


def test_card_fidelity_contradictions():
    for name, data, expected in _cases("card_fidelity_contradiction"):
        scene = _scene(data)
        points = [p for p in scene.get("points", []) if isinstance(p, str)]
        text = " ".join(scene.get("text", {}).values())
        findings = card_fidelity.card_fidelity_findings(points, text, data["scene"])
        assert _as_dicts(findings) == expected, name


def test_card_fidelity_missing_keywords():
    for name, data, expected in _cases("card_fidelity_missing_keyword"):
        scene = _scene(data)
        points = [p for p in scene.get("points", []) if isinstance(p, str)]
        text = " ".join(scene.get("text", {}).values())
        findings = card_fidelity.card_fidelity_findings(points, text, data["scene"])
        assert _as_dicts(findings) == expected, name


def test_quote_evidence():
    for name, data, expected in _cases("quote_evidence"):
        scene = _scene(data)
        material = " ".join(scene.get("text", {}).values())
        findings = evidence.check_quote(data["quote"], material, data["scene"])
        assert _as_dicts(findings) == expected, name
