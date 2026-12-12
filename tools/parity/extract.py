# tools/parity/extract.py
"""The extractor contract (design section 7.2): what an extractor may return."""
from __future__ import annotations

from typing import Mapping, Sequence

from tools.parity.vocab import IDENT, UNEXPRESSIBLE

_EVENT_KEYS = ("name", "dir", "n")


def declared_facts(doc: dict, surface: str) -> dict:
    return {n: f for n, f in doc["facts"].items() if f["surface"] == surface}


def blank(doc: dict, surface: str) -> dict:
    return {n: UNEXPRESSIBLE for n in declared_facts(doc, surface)}


def _typed(fact: dict, value) -> bool:
    if value == UNEXPRESSIBLE:
        return True
    kind = fact["type"]
    if kind == "enum":
        return value in fact.get("values", [])
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "count":
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0
    if kind == "text":
        return value in ("present", "absent") or (isinstance(value, str) and value.startswith("sha8:")
                                                   and bool(IDENT.match(value)))
    return False


def check_extracted(surface: str, facts: Mapping, events: Sequence[Mapping], doc: dict) -> set[str]:
    failed: set[str] = set()
    declared = declared_facts(doc, surface)
    if any(n not in declared for n in facts):
        failed.add("E-declared")
    if any(n not in facts for n in declared):
        failed.add("E-complete")
    if any(n in declared and not _typed(declared[n], v) for n, v in facts.items()):
        failed.add("E-typed")
    for ev in events:
        name = ev.get("name")
        spec = doc["events"].get(name)
        if spec is None and name != "ev.unmapped":
            failed.add("E-event-known")
            continue
        for key, value in ev.items():
            if key in _EVENT_KEYS:
                continue
            if isinstance(value, (bool, int)):
                continue
            allowed = (spec or {}).get(key)
            if not isinstance(value, str) or not IDENT.match(value) or (isinstance(allowed, list) and value not in allowed):
                failed.add("E-no-text")
    return failed
