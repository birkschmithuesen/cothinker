# tests/test_parity_check_steps.py
"""`tools.parity check` must not pass a run holding a failed or unreviewed non-ok step (issue #384)."""
import json
from pathlib import Path

import pytest

from tools.parity import __main__ as cli
from tools.parity import baseline, plugins, runner, scenario

ALLOW = """[[allowed]]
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
    monkeypatch.setattr(plugins, "resolve", lambda name, plugin: (FakeTarget, None))
    monkeypatch.setattr(scenario, "for_format", lambda *a, **k: [])
    monkeypatch.setattr(baseline, "TARGET_FOR_DOMAIN", {"workshop": "fake", "production": "fake"})
    monkeypatch.setattr("tools.parity.diff.load_accepted", lambda *a, **k: [])

    def go(rows, rc_run=0, allow=None, extra=()):
        write(tmp_path / "base", rows)

        def fake_run(target, scens, doc, out, **kw):
            write(Path(out) / target.name, rows)
            return rc_run
        monkeypatch.setattr(runner, "run", fake_run)
        al = tmp_path / "allow.toml"
        al.write_text(allow if allow is not None else "allowed = []\n", encoding="utf-8")
        return cli.main(["check", "inscribe", "workshop", "--out", str(tmp_path / "out"),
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


def test_the_committed_baselines_are_covered_by_the_committed_allowlist_without_stale_entries():
    from tools.parity import diff, steps
    entries, used_rows = steps.load(), []
    for name in ("inscribe-workshop", "inscribe-production"):
        rows = diff.read_snapshot(baseline.BASELINES / name / baseline.SNAPSHOT)
        assert steps.judge(rows, entries, full=False) == [], name
        used_rows += rows
    assert steps.judge(used_rows, entries, full=True) == []


def _row(status, do="tap", reason="tap_start"):
    return {"kind": "step", "scenario": "s", "step": "a", "do": do, "status": status, "reason": reason}


def test_an_entry_reviewed_for_one_status_does_not_excuse_another_status():
    from tools.parity import steps
    entry = {"status": "unsupported", "do": "tap", "reason": "tap_start", "owner": "o", "issue": "#1", "why": "w"}
    assert steps.judge([_row("unsupported")], [entry], full=True) == []
    problems = steps.judge([_row("failed")], [entry], full=False)
    assert problems == ["step failed: s/a (tap: tap_start)"]
