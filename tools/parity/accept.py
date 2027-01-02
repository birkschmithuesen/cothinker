# tools/parity/accept.py
"""Port-chain acceptance: conform (the port reaches every expected row) and, with an original
snapshot, the behaviour diff (design section 13)."""
from __future__ import annotations

import tomllib
from pathlib import Path

CHAINS = Path(__file__).resolve().parents[2] / "docs" / "parity" / "chains.toml"


def chains(path: Path = CHAINS) -> dict:
    return dict(tomllib.loads(Path(path).read_text(encoding="utf-8"))["chain"])


UNREACHED = Path(__file__).resolve().parents[2] / "docs" / "parity" / "unreached.toml"
UNREACHED_REQUIRED = ("target", "row", "reason", "issue", "owner")


def load_unreached(path: Path = UNREACHED) -> list[dict]:
    return list(tomllib.loads(Path(path).read_text(encoding="utf-8")).get("unreached", []))


def _evaluate(rows: list[dict], scenarios, surfaces: set[str] | None) -> list[dict]:
    """One record per expectation: scenario, step, surface, row and `why` ('' when reached)."""
    out = []
    status = {(r["scenario"], r["step"]): r["status"] for r in rows if r["kind"] == "step"}
    views: dict = {}
    for r in rows:
        if r["kind"] == "view":
            views.setdefault((r["scenario"], r["step"], r["surface"]), set()).update(r["rows"])
    for s in scenarios:
        for st in s.steps:
            for surface, ids in st.expect.items():
                if surfaces and surface not in surfaces:
                    continue
                got = views.get((s.id, st.id, surface))
                for rid in ids:
                    if status.get((s.id, st.id)) != "ok":
                        why = "step-not-ok"
                    elif got is None:
                        why = "no-view"
                    else:
                        why = "" if rid in got else "not-reached"
                    out.append({"scenario": s.id, "step": st.id, "surface": surface, "row": rid, "why": why})
    return out


def conform_report(rows: list[dict], scenarios, *, surfaces: set[str] | None,
                   unreached: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """(failures, known unreached). A row in the reviewed `unreached` list (matched by the rows'
    target) that does not conform is reported as known, not as a failure; a listed row that the run
    reaches in every expectation is a stale entry and a failure (`why` = 'stale-unreached'). Entries missing a field fail."""
    results = _evaluate(rows, scenarios, surfaces)
    target = next((r.get("target") for r in rows if r.get("target")), None)
    listed = {e["row"]: e for e in (unreached or []) if e.get("target") == target}
    fails: list[dict] = [{"scenario": "-", "step": "-", "surface": "-", "row": str(e.get("row", "?")),
                          "why": f"unreached-entry-lacks-{k}"}
                         for e in (unreached or []) for k in UNREACHED_REQUIRED if not str(e.get(k, "")).strip()]
    known: list[dict] = []
    for r in results:
        if r["why"] and r["row"] in listed:
            known.append(r)
        elif r["why"]:
            fails.append(r)
    evaluated = {r["row"] for r in results}
    missed = {r["row"] for r in results if r["why"]}
    fails += [{"scenario": "-", "step": "-", "surface": "-", "row": rid, "why": "stale-unreached"}
              for rid in sorted(listed) if rid in evaluated and rid not in missed]
    return fails, known


def conform(rows: list[dict], scenarios, *, surfaces: set[str] | None,
            unreached: list[dict] | None = None) -> list[dict]:
    return conform_report(rows, scenarios, surfaces=surfaces, unreached=unreached)[0]


def chain_scenarios(spec: dict, all_scenarios) -> list:
    sel = spec["scenarios"]
    if isinstance(sel, str):
        return [s for s in all_scenarios if s.domain == sel]
    return [s for s in all_scenarios if s.id in sel]


def accept(chain: str, out: Path, original: Path | None, targets: str | None) -> int:
    from tools.parity import diff, matrix, report, runner, scenario, targets_dir
    spec = chains()[chain]
    scens = chain_scenarios(spec, scenario.load_all())
    cls, why = targets_dir.resolve(spec["target"], targets)
    target = cls() if cls is not None else None
    if target is None or target.available():
        print(f"accept {chain}: target unavailable ({why or (target and target.available())})")
        return 2
    runner.prepare_out(out)
    doc = matrix.load()
    runner.run(target, scens, doc, out)
    port_dir = Path(out) / spec["target"]
    rows = diff.read_snapshot(port_dir / "snapshot.jsonl")
    fails = conform(rows, scens, surfaces=set(spec["surfaces"]), unreached=load_unreached())
    for f in fails:
        print(f"CONFORM {f['scenario']}/{f['step']}/{f['surface']} {f['row']} {f['why']}")
    line = f"accept {chain}: " + ("conform ok" if not fails else f"conform {len(fails)} failures")
    rc = 1 if fails else 0
    if original is not None:
        d = diff.diff(diff.read_snapshot(Path(original) / "snapshot.jsonl"), rows, doc,
                      surfaces=set(spec["surfaces"]), base_dirs=(Path(original), port_dir))
        d, failed = diff.apply_accepted(d, diff.load_accepted(), full=False, against="original")
        report.write(Path(out) / "report", d, failed, doc)
        unaccepted = [r for r in d if r["class"] not in diff.INFO and not r["accepted"]]
        line += f", diff {len(unaccepted)} unaccepted"
        rc = rc or (1 if unaccepted or failed else 0)
    print(line)
    return rc
