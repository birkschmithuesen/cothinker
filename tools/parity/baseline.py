# tools/parity/baseline.py
"""Baselines (ADR 0035 rules 5 to 8): compare a run with a baseline; promote an accepted run.

A baseline is a directory holding `snapshot.jsonl`. The public repository commits one per
template format (`docs/parity/baselines/<template>-<format>/`, runs of the port with example
content); the original build's recording stays in the private instance repository. Nothing here
writes `docs/parity/accepted.toml`."""
from __future__ import annotations

import json
from pathlib import Path

from tools.parity import diff, matrix, report

REPO = Path(__file__).resolve().parents[2]
BASELINES = REPO / "docs" / "parity" / "baselines"
SNAPSHOT = "snapshot.jsonl"
TARGET_FOR_DOMAIN = {"workshop": "port", "production": "port-production", "quote-wall": "port-quote-wall"}


def compare(base: Path, run: Path, out: Path, *, against: str = "baseline", full: bool = False,
            surfaces: set[str] | None = None, private: Path | None = None,
            accepted: list[dict] | None = None, listed_only: bool = False) -> tuple[int, str]:
    doc = matrix.load()
    base, run = Path(base), Path(run)
    base_rows, run_rows = diff.read_snapshot(base / SNAPSHOT), diff.read_snapshot(run / SNAPSHOT)
    if listed_only:  # a partial run is compared with the same scenarios of the baseline only
        ran = {r.get("scenario") for r in run_rows}
        base_rows = [r for r in base_rows if r.get("scenario") in ran]
    rows = diff.diff(base_rows, run_rows, doc,
                     surfaces=surfaces, base_dirs=(base, run))
    rows, failed = diff.apply_accepted(rows, diff.load_accepted() if accepted is None else accepted,
                                       full=full, against=against)
    summary = report.write(out, rows, failed, doc, private=private, base_dirs=(base, run))
    unaccepted = [r for r in rows if r["class"] not in diff.INFO and not r["accepted"]]
    return (0 if not failed and not unaccepted else 1), summary


def promote(run: Path, to: Path, *, against: str = "baseline",
            accepted: list[dict] | None = None) -> tuple[int, list[str]]:
    run_rows = diff.read_snapshot(Path(run) / SNAPSHOT)
    acc = diff.load_accepted() if accepted is None else accepted
    stale: list[str] = []
    if (Path(to) / SNAPSHOT).is_file():
        rows = diff.diff(diff.read_snapshot(Path(to) / SNAPSHOT), run_rows, matrix.load())
        rows, failed = diff.apply_accepted(rows, acc, full=False, against=against)
        if failed or any(r["class"] not in diff.INFO and not r["accepted"] for r in rows):
            return 1, []
        stale = [a["key"] for a in acc if a.get("against") == against
                 and any(diff._matches(a["key"], r["key"]) for r in rows)]
    Path(to).mkdir(parents=True, exist_ok=True)
    keep = [{**r, "png": None} if r["kind"] == "view" else r for r in run_rows if r["kind"] in ("step", "view")]
    (Path(to) / SNAPSHOT).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in keep), encoding="utf-8")
    return 0, stale
