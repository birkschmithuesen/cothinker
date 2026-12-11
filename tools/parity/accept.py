# tools/parity/accept.py
"""Port-chain acceptance: conform (the port reaches every expected row) and, with an original
snapshot, the behaviour diff (design section 13)."""
from __future__ import annotations

import tomllib
from pathlib import Path

CHAINS = Path(__file__).resolve().parents[2] / "docs" / "parity" / "chains.toml"


def chains(path: Path = CHAINS) -> dict:
    return dict(tomllib.loads(Path(path).read_text(encoding="utf-8"))["chain"])


def conform(rows: list[dict], scenarios, *, surfaces: set[str] | None) -> list[dict]:
    fails = []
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
                if status.get((s.id, st.id)) != "ok":
                    fails += [{"scenario": s.id, "step": st.id, "surface": surface, "row": rid,
                               "why": "step-not-ok"} for rid in ids]
                    continue
                got = views.get((s.id, st.id, surface))
                if got is None:
                    fails += [{"scenario": s.id, "step": st.id, "surface": surface, "row": rid,
                               "why": "no-view"} for rid in ids]
                    continue
                fails += [{"scenario": s.id, "step": st.id, "surface": surface, "row": rid,
                           "why": "not-reached"} for rid in ids if rid not in got]
    return fails


def chain_scenarios(spec: dict, all_scenarios) -> list:
    sel = spec["scenarios"]
    if isinstance(sel, str):
        return [s for s in all_scenarios if s.domain == sel]
    return [s for s in all_scenarios if s.id in sel]


def accept(chain: str, out: Path, original: Path | None, plugin: str | None) -> int:
    from tools.parity import diff, matrix, plugins, report, runner, scenario
    spec = chains()[chain]
    scens = chain_scenarios(spec, scenario.load_all())
    cls, why = plugins.resolve(spec["target"], plugin)
    target = cls() if cls is not None else None
    if target is None or target.available():
        print(f"accept {chain}: target unavailable ({why or (target and target.available())})")
        return 2
    runner.prepare_out(out)
    doc = matrix.load()
    runner.run(target, scens, doc, out)
    port_dir = Path(out) / spec["target"]
    rows = diff.read_snapshot(port_dir / "snapshot.jsonl")
    fails = conform(rows, scens, surfaces=set(spec["surfaces"]))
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
