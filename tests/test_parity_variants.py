# tests/test_parity_variants.py
"""ADR 0035 rule 2: declared variants; each rule fails alone."""
import copy
import importlib.util
import os

import pytest

from tools.parity import matrix, variants


def minimal() -> dict:
    return {
        "joining": {"values": ["on-time", "late"],
                    "on": {"on-time": {"steps": [{"at": "0b", "do": "join", "table": "01", "seat": 1,
                                                  "mic": "{join_mic}"}]}}},
        "mic": {"values": ["allowed", "blocked", "busy"], "listed_only": ["busy"],
                "on": {"allowed": {"set": {"join_mic": "allowed"}},
                       "blocked": {"set": {"join_mic": "blocked"}}}},
    }


def broken(fn):
    def make():
        doc = copy.deepcopy(minimal())
        fn(doc)
        return doc
    return make


CASES = [
    ("V-values", broken(lambda d: d["mic"].update(values=["allowed", "blocked", "busy", "busy"]))),
    ("V-listed-only", broken(lambda d: d["mic"].update(listed_only=["allowed"]))),
    ("V-on-known", broken(lambda d: d["mic"]["on"].update(maybe={"set": {"join_mic": "x"}}))),
    ("V-step-at", broken(lambda d: d["joining"]["on"]["on-time"]["steps"][0].pop("at"))),
    ("V-placeholder", broken(lambda d: d["joining"]["on"]["on-time"]["steps"][0].update(mic="{nope}"))),
]


def test_minimal_is_valid():
    assert variants.validate(minimal()) == set()


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    assert variants.validate(make()) == {rule}


def test_every_manifest_declares_valid_variants():
    for path in matrix.manifest_paths():
        assert variants.validate(variants.load(path)) == set(), path.parent.name


def test_the_adr_examples_are_declared():
    got = {}
    for path in matrix.manifest_paths():
        got.update({n: spec["values"] for n, spec in variants.load(path).items()})
    assert got["people"] == ["5", "1", "2", "3", "4"]
    assert {"allowed", "blocked", "suspended"} <= set(got["mic"])
    assert got["joining"] == ["on-time", "late"]
    assert got["connection"] == ["stable", "reconnect"]
    assert got["turn"] == ["taken", "skipped", "passed", "timed-out"]


def test_ci_installs_the_pairwise_library():
    """The generator tests skip without allpairspy; CI must never skip them."""
    if os.environ.get("CI"):
        assert importlib.util.find_spec("allpairspy") is not None
