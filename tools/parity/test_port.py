"""The test-port list (ADR 0035 rule 7): every original test module is ported or not applicable."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

SCHEMA = "cothinker-parity-test-port/1"
VERDICTS = ("ported", "not-applicable", "deferred")
# The closed list of reasons a module may be not-applicable; a new reason needs a maintainer decision.
NOT_APPLICABLE_REASONS = (
    "module absent at the original commit",
    "tests the meeting consumer, not a workshop surface",
    "tests a deployment script / systemd unit",
    "tests a paid model prompt, not visible behaviour",
    "tests original-only content",
    "tests the original's own test tooling",
    "tests an internal mechanism with no visible state",
)
_ISSUE = re.compile(r"^#[0-9]+$")
TEST_PORT = Path(__file__).resolve().parents[2] / "docs" / "parity" / "test-port.toml"
_NODE = re.compile(
    r"^((?:tests|(?:plugins|surfaces)/[A-Za-z0-9_-]+/tests)/[A-Za-z0-9_/]+\.py)::([A-Za-z_][A-Za-z0-9_]*)$"
)


def parse(text: str) -> dict[str, dict]:
    doc = tomllib.loads(text)
    out = {name: dict(e) for name, e in doc.get("workshop", {}).items()}
    out.update({f"interview:{name}": dict(e) for name, e in doc.get("interview", {}).items()})
    return out


def load(path: Path = TEST_PORT) -> dict[str, dict]:
    return parse(Path(path).read_text(encoding="utf-8"))


def expected_states(doc: dict, scenarios) -> set[str]:
    live = {r["id"] for r in doc["rows"] if not r.get("retired")}
    return live & {rid for s in scenarios for st in s.steps for ids in st.expect.values() for rid in ids}


def _target_ok(t: str, scenarios: set[str], states: set[str], repo: Path) -> bool:
    if t.startswith("scenario:"):
        return t.split(":", 1)[1] in scenarios
    if t.startswith("state:"):
        return t.split(":", 1)[1] in states
    m = _NODE.match(t)
    if not m or not (repo / m.group(1)).is_file():
        return False
    return f"def {m.group(2)}(" in (repo / m.group(1)).read_text(encoding="utf-8")


def check(entries: dict, *, modules: set[str], scenarios: set[str], states: set[str], repo: Path) -> set[str]:
    failed: set[str] = set()
    if set(entries) != set(modules):
        failed.add("T-complete")
    for e in entries.values():
        v = e.get("verdict")
        if v not in VERDICTS or "rows" in e or (v == "ported" and ("reason" in e or "issue" in e)) or (v == "not-applicable" and "issue" in e) or (v != "ported" and "to" in e):
            failed.add("T-one-verdict")
            continue
        if v == "ported" and (not e.get("to") or not all(_target_ok(t, scenarios, states, repo) for t in e["to"])):
            failed.add("T-target-exists")
        if v == "not-applicable" and e.get("reason") not in NOT_APPLICABLE_REASONS:
            failed.add("T-reason")
        if v == "deferred":
            if not str(e.get("reason", "")).strip():
                failed.add("T-reason")
            if not _ISSUE.match(str(e.get("issue", ""))):
                failed.add("T-deferred-issue")
    return failed


STATE_UNREACHED = "ported (state unreached)"


def state_unreached(entries: dict, *, unreached: set[str]) -> set[str]:
    """Ported modules whose every target is a `state:<id>` that sits on unreached.toml.

    `unreached` holds row ids listed under any target. That is safe today: measured on the
    committed lists, every listed row is listed for each target whose scenarios expect it, so no
    state is unreached on one target and reached on the other. Revisit if that stops holding.
    """
    out = set()
    for name, e in entries.items():
        to = e.get("to", [])
        if e.get("verdict") == "ported" and to and all(t.startswith("state:") and t[6:] in unreached for t in to):
            out.add(name)
    return out


def split_counts(entries: dict, *, unreached: set[str]) -> dict[str, int]:
    """Verdict counts with `ported` split: modules whose states the port never reaches count apart."""
    apart = state_unreached(entries, unreached=unreached)
    counts = {v: sum(1 for e in entries.values() if e["verdict"] == v) for v in VERDICTS}
    counts["ported"] -= len(apart)
    out = {"ported": counts["ported"], STATE_UNREACHED: len(apart)}
    out.update({v: counts[v] for v in VERDICTS if v != "ported"})
    return out


def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def draft(doc: dict, modules: set[str]) -> str:
    pins: dict[str, list[str]] = {}
    for r in doc["rows"]:
        for m in r.get("pinned_by", []):
            pins.setdefault(m, []).append(r["id"])
    lines = [f'schema = "{SCHEMA}"', ""]
    for name in sorted(modules, key=lambda n: (n.startswith("interview:"), n)):
        section, _, bare = name.rpartition(":")
        lines.append(f"[{section or 'workshop'}.{bare}]")
        if name in pins:
            lines += ['verdict = "ported"', "to = [" + ", ".join(_q("state:" + r) for r in pins[name]) + "]"]
        else:
            lines.append('verdict = "unclassified"')
        lines.append("")
    return "\n".join(lines)


def render_md(entries: dict) -> str:
    out = ["# Test-port list", "", "Generated from `docs/parity/test-port.toml`; do not edit by hand.", "",
           "| module | verdict | where |", "|---|---|---|"]
    for name in sorted(entries, key=lambda n: (n.startswith("interview:"), n)):
        e = entries[name]
        where = ", ".join(e.get("to", [])) or e.get("reason", "")
        if e["verdict"] == "deferred":
            where = f"{e['issue']}: {where}"
        out.append(f"| `{name}` | {e['verdict']} | {where} |")
    counts = {v: sum(1 for e in entries.values() if e["verdict"] == v) for v in VERDICTS}
    out += ["", "Totals: " + ", ".join(f"{v} {n}" for v, n in counts.items()), ""]
    return "\n".join(out)
