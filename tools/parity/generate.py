# tools/parity/generate.py
"""Level-3 scenarios generated from declared variants (ADR 0035 rule 4).

A template's level-3 profile (`templates/<template>/level3.toml`, one `[formats.<format>]` each)
names the surfaces whose manifests declare the variants, the skeleton of cues (or phases) the
variant steps hang on, and the explicitly listed combinations. `generate` returns scenario
documents in the `cothinker-parity-scenario/1` format: every pair of values of two variants at
least once (allpairspy), plus every listed combination. Same declarations -> same ids and steps."""
from __future__ import annotations

import tomllib
from pathlib import Path

from tools.parity import variants as variants_mod

REPO = Path(__file__).resolve().parents[2]
PROFILE_SCHEMA = "cothinker-level3/1"
SCENARIO_SCHEMA = "cothinker-parity-scenario/1"


class GenerationError(Exception):
    def __init__(self, failed: set[str]):
        super().__init__(", ".join(sorted(failed)))
        self.failed = set(failed)


def load_profile(template: str, fmt: str, repo: Path = REPO) -> dict:
    doc = tomllib.loads((Path(repo) / "templates" / template / "level3.toml").read_text(encoding="utf-8"))
    return {"name": f"{template}-{fmt}", **doc["formats"][fmt]}


def declared(profile: dict, repo: Path = REPO) -> list[tuple[str, dict]]:
    """(variant name, spec) of every surface the profile uses, in profile then declaration order."""
    return [(name, spec) for surface in profile["surfaces"]
            for name, spec in variants_mod.load(Path(repo) / "surfaces" / surface / "surface.toml").items()]


def scenario_id(profile: dict, decl: list[tuple[str, dict]], assignment: dict) -> str:
    parts = [f"{n}-{assignment[n]}" for n, spec in decl if assignment[n] != spec["values"][0]]
    return ".".join([f"g.{profile['name']}", *parts]) if parts else f"g.{profile['name']}.defaults"


def pairwise(decl: list[tuple[str, dict]]) -> list[dict]:
    """Assignments covering every pair of non-listed-only values of two variants at least once."""
    base = {n: spec["values"][0] for n, spec in decl}
    free = [(n, [v for v in spec["values"] if v not in spec.get("listed_only", [])]) for n, spec in decl]
    free = [(n, vals) for n, vals in free if len(vals) > 1]
    if not free:
        return [base]
    if len(free) == 1:
        return [{**base, free[0][0]: v} for v in free[0][1]]
    from allpairspy import AllPairs
    names = [n for n, _ in free]
    return [{**base, **dict(zip(names, row))} for row in AllPairs([vals for _, vals in free])]


def _resolve(value, params: dict, failed: set[str]):
    if isinstance(value, str):
        for name in variants_mod.placeholders(value):
            if name not in params:
                failed.add("G-unresolved")
                continue
            value = value.replace("{" + name + "}", str(params[name]))
        return value
    if isinstance(value, dict):
        return {k: _resolve(v, params, failed) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(v, params, failed) for v in value]
    return value


def build(profile: dict, decl: list[tuple[str, dict]], assignment: dict, failed: set[str], *,
          name: str | None = None, expect: dict | None = None) -> dict:
    cues, advance = list(profile["cues"]), profile.get("advance", "cue")
    params: dict = {}
    for n, spec in decl:
        for key, value in ((spec.get("on") or {}).get(assignment[n], {}).get("set") or {}).items():
            if key in params and params[key] != value:
                failed.add("G-set-conflict")
            params[key] = value
    frags: list[tuple[int, dict]] = []
    for n, spec in decl:
        value = assignment[n]
        for k, raw in enumerate((spec.get("on") or {}).get(value, {}).get("steps") or [], 1):
            st = _resolve(dict(raw), params, failed)
            at = st.pop("at")
            if at not in cues:
                failed.add("G-at-unknown")
                continue
            frags.append((cues.index(at), {"id": f"{n}-{value}-{k}", **st}))
    last = max((i for i, _ in frags), default=0)
    steps: list[dict] = []
    for i, cue in enumerate(cues[:last + 1]):
        steps.append({"id": f"{advance}-{cue}", "do": advance, advance: cue})
        steps += [st for j, st in frags if j == i]
    by_id = {st["id"]: st for st in steps}
    for sid, exp in (expect or {}).items():
        if sid not in by_id:
            failed.add("G-expect-step")
            continue
        by_id[sid]["expect"] = {view: list(ids) for view, ids in exp.items()}
    seats: dict[str, set] = {}
    for st in steps:
        if st["do"] == "join":
            seats.setdefault(str(st["table"]), set()).add(st["seat"])
    sid = name or scenario_id(profile, decl, assignment)
    return {"schema": SCENARIO_SCHEMA, "id": sid,
            "title": ", ".join(f"{n}={assignment[n]}" for n, _ in decl),
            "domain": profile["domain"], "tables": list(profile.get("tables", [])),
            "browser_seats": {t: sorted(s) for t, s in sorted(seats.items())},
            "surfaces": list(profile["views"]), "variants": dict(assignment), "steps": steps}


def generate(profile: dict, decl: list[tuple[str, dict]], *, listed_only: bool = False) -> list[dict]:
    failed: set[str] = set()
    names = [n for n, _ in decl]
    if len(set(names)) != len(names):
        failed.add("G-variant-unique")
    specs = dict(decl)
    base = {n: spec["values"][0] for n, spec in decl}
    out: dict[tuple, dict] = {}
    for a in ([] if listed_only else pairwise(decl)):
        out.setdefault(tuple(sorted(a.items())), build(profile, decl, a, failed))
    for entry in profile.get("listed", []):
        values = entry.get("values", {})
        if any(n not in specs or v not in specs[n]["values"] for n, v in values.items()):
            failed.add("G-listed-unknown")
            continue
        a = {**base, **values}
        out[tuple(sorted(a.items()))] = build(profile, decl, a, failed, name=entry.get("name"),
                                              expect=entry.get("expect"))
    if failed:
        raise GenerationError(failed)
    return list(out.values())
