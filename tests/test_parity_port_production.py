# tests/test_parity_port_production.py
import pytest

from tools.parity import extract, matrix
from tools.parity.extract_port import PortExtractor, port_resume_kinds
from tools.parity.target import RawCapture, SurfaceView
from tools.parity.targets.port_production import PHASE_NUMBER

DOC = matrix.load()


def test_phase_numbers_follow_the_template_order():
    assert list(PHASE_NUMBER.values()) == ["1", "2", "3", "4", "5", "6", "7"]


@pytest.mark.parametrize("surface, dom", [
    ("group", {"phase": "4", "tab": "chat", "cothinker": True, "chat": True, "interview": False,
               "stepper": 7}),
    ("monitor", {"cards": 2, "interviewBadges": 1, "attention": 0}),
    ("ticker", {"entries": 3, "newest": True, "aged": 1}),
])
def test_production_facts_pass_the_contract(surface, dom):
    cap = RawCapture(SurfaceView(surface, "laptop", "dom"), dom, (), None, True)
    facts = PortExtractor(port_resume_kinds()).facts(cap, DOC)
    assert extract.check_extracted(surface, facts, [], DOC) == set()


def test_group_phase_is_the_stepper_number():
    cap = RawCapture(SurfaceView("group", "laptop", "dom"), {"phase": "4", "tab": "chat"}, (), None, True)
    assert PortExtractor(port_resume_kinds()).facts(cap, DOC)["group.phase"] == "4"


def test_group_phase_outside_the_matrix_is_unexpressible():
    cap = RawCapture(SurfaceView("group", "laptop", "dom"), {"phase": "frame", "tab": "x"}, (), None, True)
    facts = PortExtractor(port_resume_kinds()).facts(cap, DOC)
    assert facts["group.phase"] == facts["group.tab"] == "<unexpressible>"


def test_production_run_in_chromium(tmp_path):
    import json

    from tools.parity import runner, scenario
    from tools.parity.targets.port_production import PortProductionTarget
    pytest.importorskip("playwright.sync_api")
    t = PortProductionTarget()
    reason = t.available()
    if reason:
        pytest.skip(reason)
    scen = scenario.parse({"schema": scenario.SCHEMA, "id": "prod-smoke", "domain": "production",
                           "surfaces": ["group", "monitor", "ticker"],
                           "steps": [{"id": "f", "do": "phase", "phase": "frame"},
                                     {"id": "pre", "do": "phase", "phase": "pre"}]})
    runner.prepare_out(tmp_path)
    assert runner.run(t, [scen], DOC, tmp_path) == 0
    rows = [json.loads(x) for x in (tmp_path / "port-production" / "snapshot.jsonl").read_text().splitlines()]
    assert {r["step"]: r["status"] for r in rows if r["kind"] == "step"} == {"f": "ok", "pre": "unsupported"}
    group = next(r for r in rows if r["kind"] == "view" and r["surface"] == "group" and r["step"] == "f")
    assert group["facts"]["group.phase"] == "4" and group["facts"]["group.stepper"] == 7
    monitor = next(r for r in rows if r["kind"] == "view" and r["surface"] == "monitor" and r["step"] == "f")
    assert monitor["facts"]["monitor.groups"] == 2
