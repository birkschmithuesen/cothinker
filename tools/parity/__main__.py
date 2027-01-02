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


def _targets_arg(a: argparse.Namespace) -> str | None:
    if a.plugin_old:
        print("parity: --plugin is deprecated, use --targets (ADR 0038)", file=sys.stderr)
    return a.targets or a.plugin_old


def _run(argv: list[str]) -> int:
    from tools.parity import runner, scenario, targets_dir
    ap = argparse.ArgumentParser(prog="tools.parity run")
    ap.add_argument("--target", required=True)
    ap.add_argument("--scenario", action="append", default=[])
    ap.add_argument("--template")
    ap.add_argument("--format")
    ap.add_argument("--listed-only", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--targets")
    ap.add_argument("--plugin", dest="plugin_old", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    targets = _targets_arg(a)
    if not a.scenario and not (a.template and a.format):
        print("run: give --scenario ID ... or --template T --format F")
        return 2
    cls, why = targets_dir.resolve(a.target, targets)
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
    from tools.parity import baseline, diff
    ap = argparse.ArgumentParser(prog="tools.parity diff")
    ap.add_argument("baseline", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--against", choices=diff.AGAINST, default="baseline")
    ap.add_argument("--surfaces", default="")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--private", type=Path)
    a = ap.parse_args(argv)
    for d in (a.baseline, a.run):
        if not (d / baseline.SNAPSHOT).is_file():
            print(f"diff: no snapshot.jsonl in {d}")
            return 2
    rc, summary = baseline.compare(a.baseline, a.run, a.out, against=a.against, full=a.full,
                                   surfaces=set(filter(None, a.surfaces.split(","))) or None, private=a.private)
    print(summary)
    return rc


def _check(argv: list[str]) -> int:
    from tools.parity import baseline, diff, generate, runner, scenario, steps, targets_dir
    ap = argparse.ArgumentParser(prog="tools.parity check")
    ap.add_argument("template")
    ap.add_argument("format")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--baseline", type=Path)
    ap.add_argument("--listed-only", action="store_true")
    ap.add_argument("--step-allowlist", type=Path, default=steps.ALLOWLIST)
    a = ap.parse_args(argv)
    try:
        profile = generate.load_profile(a.template, a.format)
    except (FileNotFoundError, KeyError) as e:
        print(f"check: no level-3 profile {a.template}/{a.format} ({e})")
        return 2
    base = a.baseline or baseline.BASELINES / f"{a.template}-{a.format}"
    if not (base / baseline.SNAPSHOT).is_file():
        print(f"check: no baseline at {base}")
        return 2
    name = baseline.TARGET_FOR_DOMAIN[profile["domain"]]
    cls, why = targets_dir.resolve(name, None)
    reason = why if cls is None else cls().available()
    if reason:
        print(f"check: target unavailable: {name} ({reason})")
        return 2
    target = cls()
    runner.prepare_out(a.out)
    rc_run = runner.run(target, scenario.for_format(a.template, a.format, listed_only=a.listed_only),
                        matrix.load(), a.out)
    print(runner.summary(a.out / target.name, name, rc_run))
    rc, summary = baseline.compare(base, a.out / target.name, a.out / "report", full=not a.listed_only,
                                   listed_only=a.listed_only)
    print(summary)
    # The run result counts: a failed step, a step that is not ok and not reviewed, or a
    # non-zero run exit must fail the check even when the diff against the baseline is empty.
    # The runner exits 1 exactly when a step failed; an allowlisted failed step is therefore
    # explained, any other non-zero exit is not.
    run_rows = diff.read_snapshot(a.out / target.name / baseline.SNAPSHOT)
    problems = steps.judge(run_rows, steps.load(a.step_allowlist), full=not a.listed_only,
                         target=a.format)
    if rc_run and not any(r.get("kind") == "step" and r["status"] == "failed" for r in run_rows):
        problems.append(f"run exited {rc_run} without a failed step")
    for p in problems:
        print(f"FAIL {p}")
    return 1 if rc or problems else 0


def _baseline_promote(argv: list[str]) -> int:
    from tools.parity import baseline, diff
    ap = argparse.ArgumentParser(prog="tools.parity baseline-promote")
    ap.add_argument("run", type=Path)
    ap.add_argument("--to", type=Path, required=True)
    ap.add_argument("--against", choices=diff.AGAINST, default="baseline")
    a = ap.parse_args(argv)
    if not (a.run / baseline.SNAPSHOT).is_file():
        print(f"baseline-promote: no snapshot.jsonl in {a.run}")
        return 2
    rc, stale = baseline.promote(a.run, a.to, against=a.against)
    if rc:
        print(f"baseline-promote: refused, {a.run} has unaccepted differences from {a.to} (run diff for the list)")
        return 1
    for key in stale:
        print(f"stale accepted: {key}")
    print(f"promoted: {a.to / baseline.SNAPSHOT}")
    return 0


SUBCOMMANDS["diff"] = _diff
SUBCOMMANDS["check"] = _check
SUBCOMMANDS["baseline-promote"] = _baseline_promote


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
    ap.add_argument("--unreached", type=Path, default=accept.UNREACHED)
    a = ap.parse_args(argv)
    rows = diff.read_snapshot(a.snapshot / "snapshot.jsonl")
    ran = {r["scenario"] for r in rows}
    scens = [s for s in scenario.load_all() if s.id in ran]
    fails, known = accept.conform_report(rows, scens, surfaces=set(filter(None, a.surfaces.split(","))) or None,
                                         unreached=accept.load_unreached(a.unreached))
    for f in fails:
        print(f"CONFORM {f['scenario']}/{f['step']}/{f['surface']} {f['row']} {f['why']}")
    if not fails:
        print(f"conform ok: {sum(len(ids) for s in scens for st in s.steps for ids in st.expect.values())} "
              f"expectations, {len({k['row'] for k in known})} rows known unreached ({len(known)} expectations)")
    return 1 if fails else 0


def _accept(argv: list[str]) -> int:
    from tools.parity import accept
    ap = argparse.ArgumentParser(prog="tools.parity accept")
    ap.add_argument("chain")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--original", type=Path)
    ap.add_argument("--targets")
    ap.add_argument("--plugin", dest="plugin_old", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    return accept.accept(a.chain, a.out, a.original, _targets_arg(a))


SUBCOMMANDS["conform"] = _conform
SUBCOMMANDS["accept"] = _accept


def _reproduce(argv: list[str]) -> int:
    from tools.parity import reproduce
    ap = argparse.ArgumentParser(prog="tools.parity reproduce")
    ap.add_argument("--reference", type=Path, required=True)
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--normaliser", required=True)
    ap.add_argument("--tolerances", default="")
    a = ap.parse_args(argv)
    tol = set(filter(None, a.tolerances.split(",")))
    unknown = sorted(tol - set(reproduce.TOLERANCES))
    if unknown:
        print(f"unknown tolerance: {', '.join(unknown)}")
        return 2
    r = reproduce.compare(reproduce.read_jsonl(a.reference), reproduce.read_jsonl(a.run),
                          reproduce.load_normaliser(a.normaliser), tol)
    for line in r.lines:
        print(line)
    print(f"reproduce: {r.checkpoints_equal}/{r.checkpoints} checkpoints, {r.rows_equal}/{r.rows} rows equal")
    print("tolerances: " + ", ".join(f"{t} {reproduce.TOLERANCES[t]['label']}" for t in sorted(tol)))
    return 0 if r.checkpoints_equal == r.checkpoints else 1


SUBCOMMANDS["reproduce"] = _reproduce


def _test_port_check(argv: list[str]) -> int:
    from tools.parity import scenario, test_port
    doc, scens = matrix.load(), scenario.load_all()
    entries = test_port.load()
    failed = test_port.check(entries, modules=matrix.read_modules(), scenarios={s.id for s in scens},
                             states=test_port.expected_states(doc, scens), repo=Path(__file__).resolve().parents[2])
    for rule in sorted(failed):
        print(f"FAIL {rule}")
    if failed:
        return 1
    from tools.parity import accept
    counts = test_port.split_counts(entries, unreached={u["row"] for u in accept.load_unreached()})
    print(f"test-port ok: {len(entries)} modules, " + ", ".join(f"{v} {n}" for v, n in counts.items()))
    return 0


def _test_port_draft(argv: list[str]) -> int:
    from tools.parity import test_port
    print(test_port.draft(matrix.load(), matrix.read_modules()))
    return 0


def _test_port_md(argv: list[str]) -> int:
    from tools.parity import test_port
    target = test_port.TEST_PORT.with_suffix(".md")
    target.write_text(test_port.render_md(test_port.load()), encoding="utf-8")
    print(f"wrote {target.name}")
    return 0


SUBCOMMANDS["test-port-check"] = _test_port_check
SUBCOMMANDS["test-port-draft"] = _test_port_draft
SUBCOMMANDS["test-port-md"] = _test_port_md


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in SUBCOMMANDS:
        print("usage: python3 -m tools.parity {" + ",".join(SUBCOMMANDS) + "} ...", file=sys.stderr)
        return 2
    return SUBCOMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main())
