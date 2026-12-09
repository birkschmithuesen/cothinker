# tests/test_one_day_wall_acceptance.py
"""Issue #344 acceptance: the wall snapshot from the example instance's fixture scenario
carries non-empty themes at cue 5, one poster per finished group at 6, 7 and 9, and a
feedback graph with links across groups and no group circles at 8. Each rule has a mutant
that breaks only that rule, so a change cannot pass by breaking one rule quietly."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from shared.instance import load as load_instance
from surfaces.external_display import __main__ as launcher

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "instances" / "example-workshop"
FINISHED = {"01", "02"}          # the scenario's tables with a composed poster


def _poster_ok(p) -> bool:
    return isinstance(p, dict) and all(k in p for k in ("src", "w", "h", "title")) \
        and isinstance(p["src"], str) and p["src"]


def violations(cue: str, s: dict) -> set[str]:
    out: set[str] = set()
    groups = s.get("groups") or []
    fw = s.get("feedback_wall") or {}
    if cue == "5":
        for g in groups:
            themes = g.get("themes")
            if not themes:
                out.add("R5-themes")
                continue
            for th in themes:
                if not th.get("term_ids") or not set(th["term_ids"]) <= set(g.get("term_ids") or []):
                    out.add("R5-members")
                if not isinstance(th.get("pos"), dict) or set(th["pos"]) != {"u", "v"}:
                    out.add("R5-pos")
    if cue in ("6", "7"):
        if {g["table"] for g in groups if _poster_ok(g.get("poster"))} != FINISHED:
            out.add("R67-posters")
    if cue == "8":
        if fw.get("active") is not True:
            out.add("R8-active")
        table_of = {t["id"]: t.get("table") for t in fw.get("terms") or []}
        if not any(table_of.get(ln["a"]) and table_of.get(ln["b"])
                   and table_of[ln["a"]] != table_of[ln["b"]] for ln in fw.get("links") or []):
            out.add("R8-links")
        if any("persons" in g for g in groups) \
                or not all(str(t.get("id", "")).startswith("f") for t in fw.get("terms") or []):
            out.add("R8-no-group-circles")
    if cue == "9":
        if {p.get("table") for p in fw.get("posters") or [] if _poster_ok(p)} != FINISHED:
            out.add("R9-posters")
        if not fw.get("themes"):
            out.add("R9-themes")
    return out


# Cue 6 and 8 each have an early checkpoint (no poster yet, no feedback keywords yet); the
# cue's finished state is its later checkpoint.
STATE_OF_CUE = {"5": "wall-5", "6": "wall-6-fertig", "7": "wall-7", "8": "wall-8-graph", "9": "wall-9"}


@pytest.fixture(scope="module")
def snapshots(tmp_path_factory):
    instance = load_instance(EXAMPLE)
    out = {}
    for cue in ("5", "6", "7", "8", "9"):
        runtime, shown = launcher.build(STATE_OF_CUE[cue], instance, tmp_path_factory.mktemp(cue))
        try:
            out[cue] = shown.wall_state()
        finally:
            runtime.stop()
    return out


@pytest.mark.parametrize("cue", ["5", "6", "7", "8", "9"])
def test_scenario_snapshot_meets_the_cue(snapshots, cue):
    assert violations(cue, snapshots[cue]) == set()


def _mut(snapshots, cue, fn):
    s = copy.deepcopy(snapshots[cue])
    fn(s)
    return violations(cue, s)


def _g(s, nn):
    return next(g for g in s["groups"] if g["table"] == nn)


MUTANTS = [
    ("5", "R5-themes", lambda s: _g(s, "01").update(themes=[])),
    ("5", "R5-members", lambda s: _g(s, "01")["themes"][0].update(
        term_ids=list(_g(s, "02")["term_ids"][:1]))),
    ("5", "R5-pos", lambda s: _g(s, "01")["themes"][0].pop("pos")),
    ("6", "R67-posters", lambda s: _g(s, "03").update(poster=copy.deepcopy(_g(s, "01")["poster"]))),
    ("7", "R67-posters", lambda s: _g(s, "02").update(poster=None)),
    ("8", "R8-active", lambda s: s["feedback_wall"].update(active=False)),
    ("8", "R8-links", lambda s: s["feedback_wall"].update(links=[
        ln for ln in s["feedback_wall"]["links"]
        if ln["a"].split("_")[0] == ln["b"].split("_")[0]])),
    ("8", "R8-no-group-circles", lambda s: _g(s, "01").update(persons=[{"person": "P1"}])),
    ("9", "R9-posters", lambda s: s["feedback_wall"].update(posters=s["feedback_wall"]["posters"][:1])),
    ("9", "R9-themes", lambda s: s["feedback_wall"].update(themes=[])),
]


@pytest.mark.parametrize("cue,rule,mutate", MUTANTS, ids=[f"{c}-{r}" for c, r, _ in MUTANTS])
def test_each_mutant_breaks_exactly_its_rule(snapshots, cue, rule, mutate):
    assert _mut(snapshots, cue, mutate) == {rule}
