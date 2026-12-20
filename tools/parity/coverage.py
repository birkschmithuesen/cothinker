# tools/parity/coverage.py
"""D7: every live matrix row is expected by at least one scenario step (design section 5.4)."""
from __future__ import annotations


def _expected(scenarios) -> set[str]:
    return {rid for s in scenarios for st in s.steps for ids in st.expect.values() for rid in ids}


def uncovered(doc: dict, scenarios) -> list[str]:
    want = _expected(scenarios)
    return [r["id"] for r in doc["rows"] if not r.get("retired") and r["id"] not in want]


def unknown(doc: dict, scenarios) -> list[str]:
    live = {r["id"] for r in doc["rows"] if not r.get("retired")}
    return [f"{s.id}/{st.id}/{rid}" for s in scenarios for st in s.steps
            for ids in st.expect.values() for rid in ids if rid not in live]


def check(doc: dict, scenarios) -> set[str]:
    failed = set()
    if uncovered(doc, scenarios):
        failed.add("C-uncovered")
    if unknown(doc, scenarios):
        failed.add("C-unknown-row")
    return failed
