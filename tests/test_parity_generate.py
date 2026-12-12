# tests/test_parity_generate.py
"""ADR 0035 rule 4: pairwise plus listed scenarios, deterministic; each generator rule fails alone."""
import copy
import itertools
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import generate  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
PROFILE = {"name": "demo-workshop", "domain": "workshop", "surfaces": [], "views": ["phone"],
           "advance": "cue", "cues": ["0", "0b", "1b", "3"], "tables": ["01"]}
DECL = [
    ("joining", {"values": ["on-time", "late"], "on": {
        "on-time": {"steps": [{"at": "0b", "do": "join", "table": "01", "seat": 1, "mic": "{join_mic}"}]},
        "late": {"steps": [{"at": "1b", "do": "join", "table": "01", "seat": 1, "mic": "{join_mic}"}]}}}),
    ("people", {"values": ["3", "1", "2"], "on": {
        "2": {"steps": [{"at": "0b", "do": "join", "table": "01", "seat": 2, "mic": "allowed"}]},
        "3": {"steps": [{"at": "0b", "do": "join", "table": "01", "seat": 2, "mic": "allowed"},
                        {"at": "0b", "do": "join", "table": "01", "seat": 3, "mic": "allowed"}]}}}),
    ("mic", {"values": ["allowed", "blocked", "busy"], "listed_only": ["busy"], "on": {
        "allowed": {"set": {"join_mic": "allowed"}}, "blocked": {"set": {"join_mic": "blocked"}},
        "busy": {"set": {"join_mic": "busy"}}}}),
    ("turn", {"values": ["taken", "passed"], "on": {
        "taken": {"steps": [{"at": "3", "do": "tap", "table": "01", "seat": 1, "control": "start"}]},
        "passed": {"steps": [{"at": "3", "do": "desk", "action": "pass_turn"}]}}}),
]


def run(profile=PROFILE, decl=DECL, **kw):
    return generate.generate(profile, decl, **kw)


def test_every_pair_of_values_is_covered():
    got = run()
    free = {"joining": ["on-time", "late"], "people": ["3", "1", "2"], "mic": ["allowed", "blocked"],
            "turn": ["taken", "passed"]}
    for (a, av), (b, bv) in itertools.combinations(free.items(), 2):
        for x, y in itertools.product(av, bv):
            assert any(s["variants"][a] == x and s["variants"][b] == y for s in got), (a, x, b, y)
    assert all(s["variants"]["mic"] != "busy" for s in got)
    assert len(got) < 2 * 3 * 2 * 2


def test_steps_follow_the_skeleton_and_stop_after_the_last_anchor():
    late = next(s for s in run() if s["variants"]["joining"] == "late" and s["variants"]["turn"] == "taken")
    ids = [st["id"] for st in late["steps"]]
    assert ids[0] == "cue-0" and ids[-1] == "turn-taken-1"
    assert ids.index("cue-1b") < ids.index("joining-late-1") < ids.index("cue-3")
    join = next(st for st in late["steps"] if st["id"] == "joining-late-1")
    assert join == {"id": "joining-late-1", "do": "join", "table": "01", "seat": 1,
                    "mic": late["variants"]["mic"]}
    assert late["browser_seats"]["01"][0] == 1


def test_ids_name_the_non_default_values():
    profile = dict(PROFILE, listed=[{"values": {"mic": "busy"}}])
    busy = run(profile, listed_only=True)
    assert [s["id"] for s in busy] == ["g.demo-workshop.mic-busy"]
    assert next(st for st in busy[0]["steps"] if st["id"] == "joining-on-time-1")["mic"] == "busy"


def test_listed_combination_keeps_its_name_and_expectations():
    profile = dict(PROFILE, listed=[{"name": "small-table-1", "values": {"people": "1"},
                                     "expect": {"cue-3": {"phone": ["M-phone-turn-ready"]}}}])
    got = run(profile)
    one = [s for s in got if s["id"] == "small-table-1"]
    assert len(one) == 1
    assert next(st for st in one[0]["steps"] if st["id"] == "cue-3")["expect"] == {"phone": ["M-phone-turn-ready"]}
    assert len({s["id"] for s in got}) == len(got)


def _broken(fn):
    def make():
        profile, decl = copy.deepcopy(PROFILE), copy.deepcopy(DECL)
        fn(profile, decl)
        return profile, decl
    return make


CASES = [
    ("G-variant-unique", _broken(lambda p, d: d.append(copy.deepcopy(d[3])))),
    ("G-at-unknown", _broken(lambda p, d: d[3][1]["on"]["passed"]["steps"][0].update(at="7"))),
    ("G-set-conflict", _broken(lambda p, d: d[3][1]["on"]["taken"].update(set={"join_mic": "hang"}))),
    ("G-unresolved", _broken(lambda p, d: d[2][1]["on"]["blocked"].pop("set"))),
    ("G-listed-unknown", _broken(lambda p, d: p.update(listed=[{"values": {"mic": "maybe"}}]))),
    ("G-expect-step", _broken(lambda p, d: p.update(listed=[{"values": {"people": "1"},
                                                             "expect": {"nope": {"phone": ["M-x"]}}}]))),
]


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    profile, decl = make()
    with pytest.raises(generate.GenerationError) as e:
        generate.generate(profile, decl)
    assert e.value.failed == {rule}


_DUMP = ("import json; from tools.parity import generate as g; "
         "p = g.load_profile('inscribe', 'workshop'); "
         "print(json.dumps(g.generate(p, g.declared(p)), sort_keys=True))")


def test_generation_is_deterministic_across_processes():
    outs = {subprocess.run([sys.executable, "-c", _DUMP], cwd=REPO, capture_output=True, text=True, check=True,
                           env={**os.environ, "PYTHONHASHSEED": seed}).stdout for seed in ("1", "2", "3")}
    assert len(outs) == 1


def test_cli_scenarios():
    r = subprocess.run([sys.executable, "-m", "tools.parity", "scenarios", "inscribe", "workshop"], cwd=REPO,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.splitlines()[-1].startswith("scenarios inscribe-workshop: ")
    r = subprocess.run([sys.executable, "-m", "tools.parity", "scenarios", "inscribe", "nope"], cwd=REPO,
                       capture_output=True, text=True)
    assert r.returncode == 2


def test_the_inscribe_profile_generates():
    doc = tomllib.loads((REPO / "templates" / "inscribe" / "level3.toml").read_text(encoding="utf-8"))
    assert doc["schema"] == generate.PROFILE_SCHEMA
    phases = {p["id"] for p in tomllib.loads((REPO / "templates" / "inscribe" / "template.toml")
                                             .read_text(encoding="utf-8"))["phases"]}
    for fmt in ("workshop", "production"):
        p = generate.load_profile("inscribe", fmt)
        assert set(p["cues"]) <= phases
        got = generate.generate(p, generate.declared(p))
        assert got and len({s["id"] for s in got}) == len(got)
    ws = generate.load_profile("inscribe", "workshop")
    names = {s["id"] for s in generate.generate(ws, generate.declared(ws), listed_only=True)}
    assert {"small-table-1", "small-table-2", "small-table-3", "small-table-4", "late-join-small-table",
            "skip-roles", "turn-timeout", "unknown-voice", "stt-reconnect"} <= names
