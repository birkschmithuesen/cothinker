"""`python3 -m tools.parity <command>`: the parity harness CLI (issue #384)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable

from tools.parity import matrix, matrix_md


def _matrix_check(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="tools.parity matrix-check")
    ap.add_argument("--head", type=Path, default=matrix.DEFAULT_HEAD)
    a = ap.parse_args(argv)
    doc = matrix.load(a.head)
    failed = matrix.validate(doc)
    if failed:
        for rule in sorted(failed):
            print(f"FAIL {rule}")
        return 1
    print(f"matrix ok: {len(doc['rows'])} rows, {len(doc['facts'])} facts, "
          f"{len(doc['events'])} events, {len(doc['surfaces'])} surfaces")
    return 0


def _matrix_md(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="tools.parity matrix-md")
    ap.add_argument("--head", type=Path, default=matrix.DEFAULT_HEAD)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = matrix_md.render(matrix.load(a.head))
    target = Path(a.head).parent / "state-matrix.md"
    if a.check:
        same = target.exists() and target.read_text(encoding="utf-8") == text
        print("matrix-md: up to date" if same else "matrix-md: drift, run without --check")
        return 0 if same else 1
    target.write_text(text, encoding="utf-8")
    print(f"wrote {target.name}")
    return 0


SUBCOMMANDS: dict[str, Callable[[list[str]], int]] = {
    "matrix-check": _matrix_check,
    "matrix-md": _matrix_md,
}


def _scenarios(argv: list[str]) -> int:
    from tools.parity import generate
    ap = argparse.ArgumentParser(prog="tools.parity scenarios")
    ap.add_argument("template")
    ap.add_argument("format")
    ap.add_argument("--listed-only", action="store_true")
    a = ap.parse_args(argv)
    try:
        profile = generate.load_profile(a.template, a.format)
        got = generate.generate(profile, generate.declared(profile), listed_only=a.listed_only)
    except (FileNotFoundError, KeyError) as e:
        print(f"scenarios: no level-3 profile {a.template}/{a.format} ({e})")
        return 2
    except generate.GenerationError as e:
        for rule in sorted(e.failed):
            print(f"FAIL {rule}")
        return 1
    for s in got:
        print(s["id"])
    listed = {e.get("name") or "" for e in profile.get("listed", [])}
    print(f"scenarios {profile['name']}: {len(got)} ({sum(s['id'] in listed for s in got)} named listed), "
          f"{sum(len(s['steps']) for s in got)} steps")
    return 0


SUBCOMMANDS["scenarios"] = _scenarios


def _run(argv: list[str]) -> int:
    from tools.parity import plugins, runner, scenario
    ap = argparse.ArgumentParser(prog="tools.parity run")
    ap.add_argument("--target", required=True)
    ap.add_argument("--scenario", action="append", default=[])
    ap.add_argument("--template")
    ap.add_argument("--format")
    ap.add_argument("--listed-only", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--plugin")
    a = ap.parse_args(argv)
    if not a.scenario and not (a.template and a.format):
        print("run: give --scenario ID ... or --template T --format F")
        return 2
    cls, why = plugins.resolve(a.target, a.plugin)
    if cls is None:
        print(f"target unavailable: {a.target} ({why})")
        return 2
    target = cls()
    reason = target.available()
    if reason:
        print(f"target unavailable: {a.target} ({reason})")
        return 2
    if a.scenario:
        by_id = {s.id: s for s in scenario.load_all()}
        extra = getattr(target, "scenario_dir", None)
        if extra:
            by_id.update({s.id: s for s in scenario.load_all(Path(extra))})
        missing = [s for s in a.scenario if s not in by_id]
        if missing:
            print(f"unknown scenario: {', '.join(missing)}")
            return 2
        chosen = [by_id[s] for s in a.scenario]
    else:
        chosen = scenario.for_format(a.template, a.format, listed_only=a.listed_only)
    runner.prepare_out(a.out)
    rc = runner.run(target, chosen, matrix.load(), a.out)
    print(runner.summary(Path(a.out) / target.name, a.target, rc))
    return rc


SUBCOMMANDS["run"] = _run


def _diff(argv: list[str]) -> int:
    from tools.parity import diff, report
    ap = argparse.ArgumentParser(prog="tools.parity diff")
    ap.add_argument("original", type=Path)
    ap.add_argument("port", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--surfaces", default="")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--private", type=Path)
    a = ap.parse_args(argv)
    doc = matrix.load()
    surfaces = set(filter(None, a.surfaces.split(","))) or None
    rows = diff.diff(diff.read_snapshot(a.original / "snapshot.jsonl"), diff.read_snapshot(a.port / "snapshot.jsonl"),
                     doc, surfaces=surfaces, base_dirs=(a.original, a.port))
    rows, failed = diff.apply_accepted(rows, diff.load_accepted(), full=a.full)
    summary = report.write(a.out, rows, failed, doc, private=a.private, base_dirs=(a.original, a.port))
    print(summary)
    unaccepted = [r for r in rows if r["class"] not in diff.INFO and not r["accepted"]]
    return 0 if not failed and not unaccepted else 1


SUBCOMMANDS["diff"] = _diff


def _coverage(argv: list[str]) -> int:
    from tools.parity import coverage, scenario
    doc, scenarios = matrix.load(), scenario.load_all()
    missing, unknown = coverage.uncovered(doc, scenarios), coverage.unknown(doc, scenarios)
    for rid in missing:
        print(f"UNCOVERED {rid}")
    for where in unknown:
        print(f"UNKNOWN {where}")
    if missing or unknown:
        return 1
    print(f"coverage ok: {len(doc['rows'])} rows, {len(scenarios)} scenarios, "
          f"{sum(len(s.steps) for s in scenarios)} steps")
    return 0


SUBCOMMANDS["coverage"] = _coverage


def _conform(argv: list[str]) -> int:
    from tools.parity import accept, diff, scenario
    ap = argparse.ArgumentParser(prog="tools.parity conform")
    ap.add_argument("snapshot", type=Path)
    ap.add_argument("--surfaces", default="")
    a = ap.parse_args(argv)
    rows = diff.read_snapshot(a.snapshot / "snapshot.jsonl")
    ran = {r["scenario"] for r in rows}
    scens = [s for s in scenario.load_all() if s.id in ran]
    fails = accept.conform(rows, scens, surfaces=set(filter(None, a.surfaces.split(","))) or None)
    for f in fails:
        print(f"CONFORM {f['scenario']}/{f['step']}/{f['surface']} {f['row']} {f['why']}")
    if not fails:
        print(f"conform ok: {sum(len(ids) for s in scens for st in s.steps for ids in st.expect.values())} expectations")
    return 1 if fails else 0


def _accept(argv: list[str]) -> int:
    from tools.parity import accept
    ap = argparse.ArgumentParser(prog="tools.parity accept")
    ap.add_argument("chain")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--original", type=Path)
    ap.add_argument("--plugin")
    a = ap.parse_args(argv)
    return accept.accept(a.chain, a.out, a.original, a.plugin)


SUBCOMMANDS["conform"] = _conform
SUBCOMMANDS["accept"] = _accept


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in SUBCOMMANDS:
        print("usage: python3 -m tools.parity {" + ",".join(SUBCOMMANDS) + "} ...", file=sys.stderr)
        return 2
    return SUBCOMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
