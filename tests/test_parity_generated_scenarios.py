# tests/test_parity_generated_scenarios.py
"""ADR 0035 rule 4: generated scenarios are ordinary, valid scenarios of the harness."""
import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import generate, matrix, scenario  # noqa: E402

DOC = matrix.load()
ROWS = {r["id"]: r["surface"] for r in DOC["rows"] if not r.get("retired")}
LINES = set(scenario.speech_lines())


def test_every_generated_scenario_is_valid():
    for template, fmt in scenario.PROFILES:
        profile = generate.load_profile(template, fmt)
        for doc in generate.generate(profile, generate.declared(profile)):
            assert scenario.validate(doc, stem=None, rows=ROWS, lines=LINES) == set(), doc["id"]


def test_every_declared_value_builds_a_valid_scenario():
    """Listed-only values no profile lists yet must not rot."""
    for template, fmt in scenario.PROFILES:
        profile = generate.load_profile(template, fmt)
        decl = generate.declared(profile)
        base = {n: spec["values"][0] for n, spec in decl}
        for name, spec in decl:
            for value in spec["values"]:
                failed: set = set()
                doc = generate.build(profile, decl, {**base, name: value}, failed)
                assert failed == set(), (name, value, failed)
                assert scenario.validate(doc, stem=None, rows=ROWS, lines=LINES) == set(), (name, value)


def test_load_all_has_generated_and_hand_written_with_unique_ids():
    ids = [s.id for s in scenario.load_all()]
    assert len(ids) == len(set(ids))
    assert {"small-table-1", "g.inscribe-workshop.defaults", "g.inscribe-production.interview-on"} <= set(ids)
    assert all(s.path is None for s in scenario.load_all() if s.id.startswith("g."))


def test_for_format_keeps_to_its_domain():
    full = scenario.for_format("inscribe", "workshop")
    listed = scenario.for_format("inscribe", "workshop", listed_only=True)
    assert {s.domain for s in full} == {"workshop"}
    assert len(listed) < len(full)
