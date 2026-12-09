# tests/test_parity_matrix.py
"""Schema rules of the parity state matrix (issue #384). Each rule has one test whose
broken matrix breaks exactly that rule, so removing the rule fails exactly that test."""
import copy

import pytest

from tools.parity import matrix


def minimal() -> dict:
    return {
        "schema": matrix.SCHEMA,
        "origins": {"workshop": {"title": "the original workshop build", "commit": "2da3bf02"}},
        "surfaces": {"phone": {"title": "seat phone", "origin": "workshop", "port": "x"}},
        "events": {"ev.seat.hello": {"surface": "phone", "dir": "c2s", "says": "s",
                                     "evidence": ["original:workshop/hub.py:1"]}},
        "facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"],
                                  "says": "s", "evidence": ["original:workshop/static/table.js:1956-1964"]},
                  "phone.turns": {"surface": "phone", "type": "count", "says": "s",
                                  "evidence": ["original:workshop/hub.py:2"]}},
        "rows": [{"id": "M-phone-panel-board", "surface": "phone", "state": "board",
                  "when": {"phone.panel": "board"}, "trigger": "seat known, turn ready",
                  "evidence": ["original:workshop/static/table.js:1841"], "pinned_by": ["table_login_mic"]}],
        "modules": {"table_login_mic"},
    }


def broken(fn):
    def make():
        doc = copy.deepcopy(minimal())
        fn(doc)
        return doc
    return make


def _second_row(doc, **over):
    row = dict(doc["rows"][0], id="M-phone-panel-now", when={"phone.panel": "now"})
    row.update(over)
    doc["rows"].append(row)


CASES = [
    ("R-schema", broken(lambda d: d.update(schema="x/1"))),
    ("R-surface-known", broken(lambda d: d["surfaces"].update(xyz={"title": "t", "origin": "workshop"}))),
    ("R-origin", broken(lambda d: d["surfaces"]["phone"].update(origin="nope"))),
    ("R-fact-type", broken(lambda d: d["facts"]["phone.turns"].update(type="float"))),
    ("R-event-dir", broken(lambda d: d["events"]["ev.seat.hello"].update(dir="up"))),
    ("R-event-dir", broken(lambda d: d["events"]["ev.seat.hello"].update(count_stable="yes"))),
    ("R-id-grammar", broken(lambda d: d["rows"][0].update(id="M-wall-panel-board"))),
    ("R-id-unique", broken(lambda d: _second_row(d, id="M-phone-panel-board"))),
    ("R-when-nonempty", broken(lambda d: d["rows"][0].update(when={}))),
    ("R-fact-declared", broken(lambda d: d["rows"][0].update(when={"phone.nope": "board"}))),
    ("R-value-allowed", broken(lambda d: d["rows"][0].update(when={"phone.panel": "zzz"}))),
    ("R-evidence", broken(lambda d: d["rows"][0].update(evidence=["table.js:1"]))),
    ("R-trigger", broken(lambda d: d["rows"][0].update(trigger=""))),
    ("R-pinned", broken(lambda d: d["rows"][0].update(pinned_by=[]))),
    ("R-pin-known", broken(lambda d: d["rows"][0].update(pinned_by=["no_such_module"]))),
    ("R-when-distinct", broken(lambda d: _second_row(d, when={"phone.panel": "board"}))),
]


def test_minimal_matrix_is_valid():
    assert matrix.validate(minimal()) == set()


@pytest.mark.parametrize("rule, make", CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(CASES)])
def test_each_rule_fails_alone(rule, make):
    assert matrix.validate(make()) == {rule}


def test_unpinned_reason_replaces_pins():
    doc = minimal()
    doc["rows"][0].update(pinned_by=[], unpinned="branch has no original test")
    assert matrix.validate(doc) == set()


def test_acceptance_scenario_ids_count_as_pins():
    doc = minimal()
    doc["rows"][0].update(pinned_by=["intro-06-late-joiner"])
    assert matrix.validate(doc) == set()


def test_count_and_text_predicates():
    f = {"type": "count"}
    assert matrix.value_allowed(f, ">=1") and matrix.value_allowed(f, "==0")
    assert not matrix.value_allowed(f, "1")
    assert matrix.value_allowed({"type": "text"}, "present")
    assert not matrix.value_allowed({"type": "text"}, "hello")
    assert matrix.value_allowed({"type": "bool"}, True) and not matrix.value_allowed({"type": "bool"}, "true")


def test_real_matrix_is_valid():
    doc = matrix.load()
    assert matrix.validate(doc) == set()
    assert set(doc["surfaces"]) == set(matrix.SURFACES)


def test_module_list_counts():
    doc = matrix.load()
    workshop = [m for m in doc["modules"] if not m.startswith("interview:")]
    interview = [m for m in doc["modules"] if m.startswith("interview:")]
    assert (len(workshop), len(interview)) == (259, 47)


import subprocess
import sys
from pathlib import Path

from tools.parity import matrix_md

REPO = Path(__file__).resolve().parents[1]


def test_md_twin_has_no_drift():
    md = (REPO / "docs" / "parity" / "state-matrix.md").read_text(encoding="utf-8")
    assert md == matrix_md.render(matrix.load())


def test_md_lists_every_row_id():
    doc = minimal()
    out = matrix_md.render(doc)
    assert "| `M-phone-panel-board` |" in out
    assert "## phone" in out


def test_cli_matrix_check_ok():
    r = subprocess.run([sys.executable, "-m", "tools.parity", "matrix-check"], cwd=REPO,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("matrix ok: ")


def test_cli_matrix_check_reports_rules(tmp_path):
    head = tmp_path / "state-matrix.toml"
    head.write_text('schema = "x/1"\ninclude = []\n', encoding="utf-8")
    (tmp_path / "original-test-modules.txt").write_text("", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "tools.parity", "matrix-check", "--head", str(head)],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 1
    assert r.stdout.splitlines() == ["FAIL R-schema"]
