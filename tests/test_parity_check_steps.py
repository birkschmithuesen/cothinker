# tests/test_parity_check_steps.py
"""`tools.parity check` must not pass a run holding a failed or unreviewed non-ok step (issue #384)."""
import json
from pathlib import Path

import pytest

from tools.parity import __main__ as cli
from tools.parity import baseline, runner, scenario, targets_dir

ALLOW = """[[allowed]]
target = "workshop"
status = "unsupported"
do = "tap"
reason = "tap_start"
owner = "maintainer"
issue = "#402"
why = "the port does not handle the message yet"
"""


def snapshot(step_status="ok", reason="", do="tap"):
    return [{"schema": "parity-snapshot/1", "kind": "step", "target": "fake", "scenario": "s", "step": "a",
             "step_index": 0, "do": do, "status": step_status, "reason": reason},
            {"schema": "parity-snapshot/1", "kind": "scenario", "target": "fake", "scenario": "s", "steps": 1,
             "seconds": 0.1}]


def write(path: Path, rows) -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / baseline.SNAPSHOT).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


class FakeTarget:
    name = "fake"

    def available(self):
        return None


@pytest.fixture
def check(tmp_path, monkeypatch):
    """Run the real `_check` with a fake run result, no browser."""
    monkeypatch.setattr(targets_dir, "resolve", lambda name, given: (FakeTarget, None))
    monkeypatch.setattr(scenario, "for_format", lambda *a, **k: [])
    monkeypatch.setattr(baseline, "TARGET_FOR_DOMAIN", {"workshop": "fake", "production": "fake"})
    monkeypatch.setattr("tools.parity.diff.load_accepted", lambda *a, **k: [])

    def go(rows, rc_run=0, allow=None, extra=(), fmt="workshop"):
        write(tmp_path / "base", rows)

        def fake_run(target, scens, doc, out, **kw):
            write(Path(out) / target.name, rows)
            return rc_run
        monkeypatch.setattr(runner, "run", fake_run)
        al = tmp_path / "allow.toml"
        al.write_text(allow if allow is not None else "allowed = []\n", encoding="utf-8")
        return cli.main(["check", "inscribe", fmt, "--out", str(tmp_path / "out"),
                         "--baseline", str(tmp_path / "base"), "--step-allowlist", str(al), *extra])
    return go


def test_a_clean_run_passes(check):
    assert check(snapshot()) == 0


def test_a_failed_step_fails_the_check(check):
    assert check(snapshot("failed", "seat_not_joined", "reconnect"), rc_run=1) != 0


def test_a_failed_step_fails_even_when_the_run_reports_zero(check):
    assert check(snapshot("failed", "seat_not_joined", "reconnect")) != 0


def test_a_run_exit_code_alone_fails_the_check(check):
    assert check(snapshot(), rc_run=1) != 0


def test_an_unsupported_step_that_is_not_allowlisted_fails(check):
    assert check(snapshot("unsupported", "tap_start")) != 0


def test_an_allowlisted_unsupported_step_passes(check):
    assert check(snapshot("unsupported", "tap_start"), allow=ALLOW) == 0


def test_an_allowlisted_failed_step_passes_when_the_run_exits_one(check):
    allow = ALLOW.replace('"unsupported"', '"failed"').replace("tap_start", "seat_not_joined")
    assert check(snapshot("failed", "seat_not_joined"), rc_run=1, allow=allow) == 0


PROD_ALLOW = ALLOW.replace('target = "workshop"', 'target = "production"')


def test_check_judges_a_production_run_against_the_production_entries(check):
    assert check(snapshot("unsupported", "tap_start"), allow=PROD_ALLOW, fmt="production") == 0


def test_check_does_not_excuse_a_production_run_with_workshop_entries(check, capsys):
    assert check(snapshot("unsupported", "tap_start"), allow=ALLOW, fmt="production") == 1
    assert "FAIL step unsupported: s/a (tap: tap_start)" in capsys.readouterr().out


def test_check_does_not_excuse_a_workshop_run_with_production_entries(check):
    assert check(snapshot("unsupported", "tap_start"), allow=PROD_ALLOW, fmt="workshop") == 1


def test_a_stale_allowlist_entry_fails(check):
    assert check(snapshot(), allow=ALLOW) != 0


def test_a_stale_entry_is_not_judged_on_a_partial_run(check):
    assert check(snapshot(), allow=ALLOW, extra=["--listed-only"]) == 0


def test_an_entry_without_owner_or_issue_is_refused(check):
    assert check(snapshot("unsupported", "tap_start"), allow=ALLOW.replace('owner = "maintainer"\n', "")) != 0
    assert check(snapshot("unsupported", "tap_start"), allow=ALLOW.replace('issue = "#402"\n', "")) != 0


def test_the_committed_allowlist_is_well_formed():
    from tools.parity import steps
    entries = steps.load()
    assert entries and all(e["owner"] and e["issue"].startswith("#") and e["why"] for e in entries)


@pytest.mark.parametrize("fmt", ["workshop", "production"])
def test_each_committed_baseline_alone_is_covered_without_stale_entries(fmt):
    """The check judges one target per run: the other target's entries must not count as stale."""
    from tools.parity import diff, steps
    rows = diff.read_snapshot(baseline.BASELINES / f"inscribe-{fmt}" / baseline.SNAPSHOT)
    assert steps.judge(rows, steps.load(), full=False, target=fmt) == []
    assert steps.judge(rows, steps.load(), full=True, target=fmt) == []


def _row(status, do="tap", reason="tap_start"):
    return {"kind": "step", "scenario": "s", "step": "a", "do": do, "status": status, "reason": reason}


def _entry(**kw):
    return {"target": "workshop", "status": "unsupported", "do": "tap", "reason": "tap_start",
            "owner": "o", "issue": "#1", "why": "w", **kw}


def test_an_entry_reviewed_for_one_status_does_not_excuse_another_status():
    from tools.parity import steps
    assert steps.judge([_row("unsupported")], [_entry()], full=True, target="workshop") == []
    problems = steps.judge([_row("failed")], [_entry()], full=False, target="workshop")
    assert problems == ["step failed: s/a (tap: tap_start)"]


def test_an_entry_of_the_other_target_neither_excuses_a_step_nor_goes_stale():
    from tools.parity import steps
    assert steps.judge([], [_entry()], full=True, target="production") == []
    assert steps.judge([_row("unsupported")], [_entry()], full=True, target="production") == [
        "step unsupported: s/a (tap: tap_start)"]


@pytest.mark.parametrize("target", [None, "", "both", "port"])
def test_an_entry_without_a_known_target_is_refused(target):
    from tools.parity import steps
    entry = _entry()
    del entry["target"]
    if target is not None:
        entry["target"] = target
    assert steps.malformed([entry])
    assert steps.judge([_row("unsupported")], [entry], full=False, target="workshop")
