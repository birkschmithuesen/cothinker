# tests/test_parity_unreached.py
"""`conform` honours the reviewed docs/parity/unreached.toml list (issue #384)."""
import json
from pathlib import Path

from tools.parity import __main__ as cli
from tools.parity import accept, baseline, diff, scenario

SCEN = scenario.parse({"schema": scenario.SCHEMA, "id": "s", "domain": "workshop", "tables": ["01"],
                       "surfaces": ["phone"], "steps": [
                           {"id": "a", "do": "checkpoint", "expect": {"phone": ["M-phone-panel-board"]}}]})


def rows(reached: bool, status="ok"):
    return [{"kind": "step", "target": "port", "scenario": "s", "step": "a", "status": status},
            {"kind": "view", "target": "port", "scenario": "s", "step": "a", "surface": "phone",
             "variant": "seat1", "rows": ["M-phone-panel-board"] if reached else []}]


def entry(**kw):
    return {"target": "port", "row": "M-phone-panel-board", "reason": "r", "issue": "#384", "owner": "o", **kw}


def test_an_unlisted_unreached_row_fails():
    fails, known = accept.conform_report(rows(False), [SCEN], surfaces=None, unreached=[])
    assert [f["why"] for f in fails] == ["not-reached"] and known == []


def test_a_listed_unreached_row_is_known_not_a_failure():
    fails, known = accept.conform_report(rows(False), [SCEN], surfaces=None, unreached=[entry()])
    assert fails == [] and [k["why"] for k in known] == ["not-reached"]


def test_a_listed_step_not_ok_row_is_known_too():
    fails, known = accept.conform_report(rows(True, status="unsupported"), [SCEN], surfaces=None,
                                         unreached=[entry()])
    assert fails == [] and [k["why"] for k in known] == ["step-not-ok"]


def test_a_listed_but_reached_row_is_a_stale_failure():
    fails, _ = accept.conform_report(rows(True), [SCEN], surfaces=None, unreached=[entry()])
    assert [f["why"] for f in fails] == ["stale-unreached"]


def test_an_entry_for_another_target_does_not_apply():
    fails, _ = accept.conform_report(rows(False), [SCEN], surfaces=None, unreached=[entry(target="port-production")])
    assert [f["why"] for f in fails] == ["not-reached"]


def test_an_entry_without_issue_or_owner_fails():
    fails, _ = accept.conform_report(rows(False), [SCEN], surfaces=None, unreached=[entry(issue=""), entry(owner="")])
    assert {f["why"] for f in fails} >= {"unreached-entry-lacks-issue", "unreached-entry-lacks-owner"}


def test_the_cli_reports_known_unreached_and_exits_zero(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(scenario, "load_all", lambda *a, **k: [SCEN])
    snap = tmp_path / "port"
    snap.mkdir()
    (snap / "snapshot.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows(False)), encoding="utf-8")
    lst = tmp_path / "unreached.toml"
    lst.write_text("unreached = []\n", encoding="utf-8")
    assert cli.main(["conform", str(snap), "--unreached", str(lst)]) == 1
    lst.write_text('[[unreached]]\ntarget = "port"\nrow = "M-phone-panel-board"\nreason = "r"\n'
                   'issue = "#384"\nowner = "o"\n', encoding="utf-8")
    assert cli.main(["conform", str(snap), "--unreached", str(lst)]) == 0
    assert "1 rows known unreached" in capsys.readouterr().out


def test_the_committed_baselines_conform_with_the_committed_list():
    """What CI's conform step sees, without the 50 minute run: each committed baseline is a run."""
    listed = accept.load_unreached()
    assert listed and all(e["issue"] in ("#384", "#402") for e in listed)
    for name in ("inscribe-workshop", "inscribe-production"):
        snap = diff.read_snapshot(baseline.BASELINES / name / baseline.SNAPSHOT)
        ran = {r["scenario"] for r in snap}
        scens = [s for s in scenario.load_all() if s.id in ran]
        assert accept.conform(snap, scens, surfaces=None, unreached=listed) == [], name


def test_ci_runs_conform_on_the_output_of_each_check_step():
    text = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    assert "tools.parity conform parity-out/workshop/port\n" in text
    assert "tools.parity conform parity-out/production/port-production\n" in text
