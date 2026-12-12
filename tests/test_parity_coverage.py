# tests/test_parity_coverage.py
"""Every declared state is expected by some scenario step, generated or hand-written."""
import tomllib

import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import coverage, matrix, scenario  # noqa: E402

DOC = matrix.load()
ROWS = {r["id"]: r["surface"] for r in DOC["rows"] if not r.get("retired")}
SCENARIOS = scenario.load_all()
LINES = set(scenario.speech_lines())
REQUIRED = {"full-day-five", "small-table-1", "small-table-2", "small-table-3", "small-table-4",
            "late-join-small-table", "reconnect-mid-answer", "seat-taken", "skip-roles", "pass-turn",
            "turn-timeout", "mic-gate", "mic-suspended", "mic-off", "unknown-voice", "stt-reconnect",
            "wall-empty-groups", "results-release", "feedback-recorder", "production-phases",
            "production-interview"}
HAND_WRITTEN = {"full-day-five", "reconnect-mid-answer", "seat-taken", "pass-turn", "mic-gate", "mic-suspended",
                "mic-off", "wall-empty-groups", "results-release", "feedback-recorder", "production-phases",
                "production-interview"}


def test_the_issue_variants_exist():
    assert REQUIRED - {s.id for s in SCENARIOS} == set()


def test_exactly_the_hand_written_files_remain():
    assert {p.stem for p in scenario.SCENARIO_DIR.glob("*.toml")} == HAND_WRITTEN


@pytest.mark.parametrize("path", sorted(scenario.SCENARIO_DIR.glob("*.toml")), ids=lambda p: p.stem)
def test_scenario_is_valid(path):
    doc = tomllib.loads(path.read_text(encoding="utf-8"))
    assert scenario.validate(doc, stem=path.stem, rows=ROWS, lines=LINES) == set()


def test_every_row_is_expected_somewhere():
    assert coverage.uncovered(DOC, SCENARIOS) == []


def test_rules_fail_alone():
    one = scenario.parse({"schema": scenario.SCHEMA, "id": "x", "domain": "workshop", "tables": ["01"],
                          "surfaces": ["phone"], "steps": [{"id": "a", "do": "checkpoint",
                                                            "expect": {"phone": ["M-phone-panel-board"]}}]})
    small = {"rows": [{"id": "M-phone-panel-board", "surface": "phone"},
                      {"id": "M-phone-goodbye", "surface": "phone"}]}
    assert coverage.check(small, [one]) == {"C-uncovered"}
    small2 = {"rows": [{"id": "M-phone-panel-board", "surface": "phone"}]}
    bad = scenario.parse({**{"schema": scenario.SCHEMA, "id": "y", "domain": "workshop", "tables": ["01"],
                             "surfaces": ["phone"]}, "steps": [{"id": "a", "do": "checkpoint",
                                                                 "expect": {"phone": ["M-phone-panel-board", "M-phone-old"]}}]})
    assert coverage.check(small2, [bad]) == {"C-unknown-row"}


def test_a_retired_row_that_no_scenario_expects_is_not_uncovered():
    doc = {"rows": [{"id": "M-a-live", "surface": "phone"}, {"id": "M-a-old", "surface": "phone", "retired": True}]}
    scen = scenario.parse({"schema": scenario.SCHEMA, "id": "s", "domain": "workshop", "tables": ["01"],
                           "surfaces": ["phone"], "steps": [
                               {"id": "a", "do": "checkpoint", "expect": {"phone": ["M-a-live"]}}]})
    assert coverage.uncovered(doc, [scen]) == []
    assert coverage.uncovered(doc, []) == ["M-a-live"]


def test_a_step_that_expects_a_retired_row_is_reported_unknown():
    doc = {"rows": [{"id": "M-a-live", "surface": "phone"}, {"id": "M-a-old", "surface": "phone", "retired": True}]}
    scen = scenario.parse({"schema": scenario.SCHEMA, "id": "s", "domain": "workshop", "tables": ["01"],
                           "surfaces": ["phone"], "steps": [
                               {"id": "a", "do": "checkpoint", "expect": {"phone": ["M-a-live", "M-a-old"]}}]})
    assert coverage.unknown(doc, [scen]) == ["s/a/M-a-old"]
    assert coverage.check(doc, [scen]) == {"C-unknown-row"}
