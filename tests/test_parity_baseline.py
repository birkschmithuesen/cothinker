# tests/test_parity_baseline.py
"""ADR 0035 rules 5 and 8: a run against a baseline; only a hand-written acceptance lets a difference pass."""
import json
import subprocess
import sys
from pathlib import Path

from tools.parity import baseline

REPO = Path(__file__).resolve().parents[1]


def snap(path: Path, panel: str) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    rows = [{"kind": "step", "target": "port", "scenario": "s", "step": "a", "step_index": 0, "do": "cue",
             "status": "ok", "reason": ""},
            {"kind": "view", "target": "port", "scenario": "s", "step": "a", "step_index": 0, "surface": "phone",
             "variant": "seat1", "source": "dom", "facts": {"phone.panel": panel},
             "events": [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}], "rows": [], "png": "png/x.png",
             "png_size": [1, 1], "settle_ok": True},
            {"kind": "scenario", "target": "port", "scenario": "s", "steps": 1, "seconds": 0.4}]
    (path / baseline.SNAPSHOT).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def test_identical_runs_pass(tmp_path):
    rc, summary = baseline.compare(snap(tmp_path / "b", "board"), snap(tmp_path / "r", "board"), tmp_path / "o",
                                   accepted=[])
    assert rc == 0 and summary == "diff: 0 rows, 0 accepted, 0 unaccepted, 0 info"


def test_a_difference_fails_unless_accepted(tmp_path):
    b, r = snap(tmp_path / "b", "board"), snap(tmp_path / "r", "now")
    assert baseline.compare(b, r, tmp_path / "o", accepted=[])[0] == 1
    acc = [{"key": "s/a/phone/seat1/fact-differs/phone.panel", "reason": "r", "issue": "#1", "against": "baseline"}]
    assert baseline.compare(b, r, tmp_path / "o2", accepted=acc)[0] == 0
    assert baseline.compare(b, r, tmp_path / "o3", accepted=[dict(acc[0], against="original")])[0] == 1


def test_first_promotion_writes_the_baseline_without_png(tmp_path):
    rc, stale = baseline.promote(snap(tmp_path / "r", "board"), tmp_path / "base", accepted=[])
    rows = [json.loads(l) for l in (tmp_path / "base" / baseline.SNAPSHOT).read_text().splitlines()]
    assert (rc, stale) == (0, [])
    assert [r["kind"] for r in rows] == ["step", "view"] and rows[1]["png"] is None


def test_promotion_is_refused_for_an_unaccepted_difference(tmp_path):
    base = tmp_path / "base"
    baseline.promote(snap(tmp_path / "r1", "board"), base, accepted=[])
    before = (base / baseline.SNAPSHOT).read_text()
    rc, _ = baseline.promote(snap(tmp_path / "r2", "now"), base, accepted=[])
    assert rc == 1 and (base / baseline.SNAPSHOT).read_text() == before


def test_promotion_of_an_accepted_run_names_the_stale_entries(tmp_path):
    base = tmp_path / "base"
    baseline.promote(snap(tmp_path / "r1", "board"), base, accepted=[])
    acc = [{"key": "s/a/phone/seat1/fact-differs/phone.panel", "reason": "r", "issue": "#1", "against": "baseline"}]
    rc, stale = baseline.promote(snap(tmp_path / "r2", "now"), base, accepted=acc)
    assert (rc, stale) == (0, ["s/a/phone/seat1/fact-differs/phone.panel"])
    assert baseline.compare(base, tmp_path / "r2", tmp_path / "o", accepted=[])[0] == 0


def test_cli_diff_without_snapshot_exits_2(tmp_path):
    r = subprocess.run([sys.executable, "-m", "tools.parity", "diff", str(tmp_path / "a"), str(tmp_path / "b"),
                        "--out", str(tmp_path / "o")], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 2 and r.stdout.startswith("diff: no snapshot.jsonl in ")


def snap_two(path: Path, panel_t: str) -> Path:
    """A baseline holding scenarios `s` and `t`."""
    snap(path, "board")
    rows = [json.loads(line) for line in (path / baseline.SNAPSHOT).read_text(encoding="utf-8").splitlines()]
    extra = [dict(r, scenario="t") for r in rows]
    for r in extra:
        if r["kind"] == "view":
            r["facts"] = {"phone.panel": panel_t}
    (path / baseline.SNAPSHOT).write_text("".join(json.dumps(r) + "\n" for r in rows + extra), encoding="utf-8")
    return path


def test_listed_only_compares_only_the_scenarios_that_ran(tmp_path):
    b = snap_two(tmp_path / "b", "board")
    r = snap(tmp_path / "r", "board")  # only scenario `s` ran
    assert baseline.compare(b, r, tmp_path / "full", accepted=[])[0] == 1  # full check: `t` is missing
    rc, summary = baseline.compare(b, r, tmp_path / "o", accepted=[], listed_only=True)
    assert rc == 0 and "0 unaccepted" in summary


def test_listed_only_still_fails_on_a_real_difference(tmp_path):
    b = snap_two(tmp_path / "b", "board")
    r = snap(tmp_path / "r", "now")
    assert baseline.compare(b, r, tmp_path / "o", accepted=[], listed_only=True)[0] == 1
