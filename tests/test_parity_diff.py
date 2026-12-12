# tests/test_parity_diff.py
import pytest

from tools.parity import diff

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]},
                 "phone.goodbye": {"surface": "phone", "type": "bool"}},
       "events": {"ev.seat.hello": {"surface": "phone", "dir": "c2s"},
                  "ev.turn.state": {"surface": "phone", "dir": "s2c", "count_stable": False}},
       "rows": [{"id": "M-phone-panel-board", "surface": "phone", "when": {"phone.panel": "board"}}]}


def view(target, panel="board", goodbye=False, events=None, rows=None, step="a", variant="seat1", settle=True):
    return {"kind": "view", "target": target, "scenario": "s", "step": step, "step_index": 0, "surface": "phone",
            "variant": variant, "source": "dom", "facts": {"phone.panel": panel, "phone.goodbye": goodbye},
            "events": events if events is not None else [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}],
            "rows": rows if rows is not None else (["M-phone-panel-board"] if panel == "board" else []),
            "png": None, "png_size": None, "settle_ok": settle}


def step(target, status="ok", s="a"):
    return {"kind": "step", "target": target, "scenario": "s", "step": s, "step_index": 0, "do": "cue",
            "status": status, "reason": ""}


def classes(rows):
    return sorted(r["class"] for r in rows if r["class"] != "pixel-info")


def test_identical_sides_have_no_rows():
    o, p = [step("original"), view("original")], [step("port"), view("port")]
    assert classes(diff.diff(o, p, DOC)) == []


def test_fact_and_row_difference():
    o, p = [step("original"), view("original")], [step("port"), view("port", panel="now")]
    assert classes(diff.diff(o, p, DOC)) == ["fact-differs", "row-differs"]


def test_unexpressible_is_its_own_class():
    o, p = [step("original"), view("original")], [step("port"), view("port", panel="<unexpressible>", rows=[])]
    assert classes(diff.diff(o, p, DOC)) == ["fact-unexpressible", "row-differs"]


def test_event_counts_and_presence():
    hello2 = [{"name": "ev.seat.hello", "dir": "c2s", "n": 2}]
    o, p = [step("original"), view("original")], [step("port"), view("port", events=hello2)]
    assert classes(diff.diff(o, p, DOC)) == ["event-extra"]
    t1 = [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}, {"name": "ev.turn.state", "dir": "s2c", "n": 1}]
    t5 = [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}, {"name": "ev.turn.state", "dir": "s2c", "n": 5}]
    assert classes(diff.diff([step("original"), view("original", events=t1)],
                             [step("port"), view("port", events=t5)], DOC)) == []


def test_missing_view_step_status_and_settle():
    o = [step("original"), view("original"), view("original", variant="seat2")]
    p = [step("port", status="unsupported"), view("port", settle=False)]
    assert classes(diff.diff(o, p, DOC)) == ["settle-failed", "step-status", "view-missing"]


def test_accepted_rows_and_rules():
    rows = diff.diff([step("original"), view("original")], [step("port"), view("port", panel="now")], DOC)
    key = next(r["key"] for r in rows if r["class"] == "fact-differs")
    acc = [{"key": key, "reason": "port shows the now job first", "issue": "#383", "against": "baseline"}]
    out, failed = diff.apply_accepted(rows, acc, full=True)
    assert failed == set()
    assert {r["class"]: r["accepted"] for r in out}["fact-differs"] == "#383"
    assert diff.apply_accepted(rows, [dict(acc[0], issue="")], full=True)[1] == {"A-reviewed"}
    stale = acc + [{"key": "s/zz/phone/seat1/fact-differs/phone.panel", "reason": "r", "issue": "#1", "against": "baseline"}]
    assert diff.apply_accepted(rows, stale, full=True)[1] == {"A-stale"}
    assert diff.apply_accepted(rows, stale, full=False)[1] == set()


def test_variant_glob_only():
    rows = diff.diff([step("original"), view("original")], [step("port"), view("port", panel="now")], DOC)
    key = next(r["key"] for r in rows if r["class"] == "fact-differs").replace("/seat1/", "/seat*/")
    out, _ = diff.apply_accepted(rows, [{"key": key, "reason": "r", "issue": "#1", "against": "baseline"}], full=False)
    assert any(r["accepted"] == "#1" for r in out)
    bad = "*/" + key.split("/", 1)[1]          # a glob in the scenario part must not match
    out, _ = diff.apply_accepted(rows, [{"key": bad, "reason": "r", "issue": "#1", "against": "baseline"}], full=False)
    assert not any(r["accepted"] for r in out)


def test_against_filters_and_is_checked():
    rows = diff.diff([step("original"), view("original")], [step("port"), view("port", panel="now")], DOC)
    key = next(r["key"] for r in rows if r["class"] == "fact-differs")
    orig = [{"key": key, "reason": "r", "issue": "#383", "against": "original"}]
    out, failed = diff.apply_accepted(rows, orig, full=True, against="baseline")
    assert failed == set() and not any(r["accepted"] for r in out)
    out, failed = diff.apply_accepted(rows, orig, full=True, against="original")
    assert failed == set() and any(r["accepted"] == "#383" for r in out)
    assert diff.apply_accepted(rows, [dict(orig[0], against="nightly")], full=False)[1] == {"A-against"}
