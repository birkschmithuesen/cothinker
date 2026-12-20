# tools/parity/steps.py
"""Step results of a run against the reviewed allowlist (issue #384).

A run passes `check` only when every step is `ok` or is named in `docs/parity/step-allowlist.toml`
(one `[[allowed]]` per target, step kind and reason, with `owner` and `issue`). The tools never
write that file. An entry carries the `target` it belongs to (`workshop` or `production`; a missing
or unknown target is an error, never "both"). An entry that no longer matches any step of a full run
of its own target is stale and fails the check."""
from __future__ import annotations

import fnmatch
import tomllib
from pathlib import Path

ALLOWLIST = Path(__file__).resolve().parents[2] / "docs" / "parity" / "step-allowlist.toml"
TARGETS = ("workshop", "production")
REQUIRED = ("target", "status", "do", "reason", "owner", "issue", "why")


def load(path: Path = ALLOWLIST) -> list[dict]:
    return list(tomllib.loads(Path(path).read_text(encoding="utf-8")).get("allowed", []))


def malformed(entries: list[dict]) -> list[str]:
    out = [f"allowlist entry {i + 1} lacks {k}" for i, e in enumerate(entries)
           for k in REQUIRED if not str(e.get(k, "")).strip()]
    return out + [f"allowlist entry {i + 1} has unknown target {e['target']!r} (one of {', '.join(TARGETS)})"
                  for i, e in enumerate(entries) if str(e.get("target", "")).strip() and e["target"] not in TARGETS]


def _matches(entry: dict, row: dict) -> bool:
    return (entry.get("status") == row["status"] and entry.get("do") == row["do"]
            and entry.get("reason") == row["reason"]
            and fnmatch.fnmatchcase(row["scenario"], entry.get("scenario", "*")))


def judge(rows: list[dict], entries: list[dict], *, full: bool, target: str) -> list[str]:
    """Problems with the step rows of a run of `target` (the format, `workshop` or `production`);
    an empty list means every non-ok step is reviewed. Only entries of that target count, for
    matching and for the stale check; an entry has no meaning for the other target's run."""
    problems = malformed(entries)
    mine = [e for e in entries if e.get("target") == target]
    used: set[int] = set()
    for r in rows:
        if r.get("kind") != "step" or r["status"] == "ok":
            continue
        hit = next((i for i, e in enumerate(mine) if _matches(e, r)), None)
        if hit is None:
            problems.append(f"step {r['status']}: {r['scenario']}/{r['step']} ({r['do']}: {r['reason']})")
        else:
            used.add(hit)
    if full:
        problems += [f"stale allowlist entry: {e.get('status')} {e.get('do')} {e.get('reason')}"
                     for i, e in enumerate(mine) if i not in used]
    return problems
