# tools/parity/rows.py
"""Which matrix rows a surface's facts reach (the `when` predicates, design section 4.2)."""
from __future__ import annotations

from typing import Mapping

from tools.parity.vocab import UNEXPRESSIBLE


def holds(fact: dict, predicate, value) -> bool:
    if value is None or value == UNEXPRESSIBLE:
        return False
    kind = fact.get("type")
    if kind == "enum":
        return value == predicate
    if kind == "bool":
        return value is predicate
    if kind == "count":
        if not isinstance(value, int) or isinstance(value, bool):
            return False
        op, n = predicate[:2], int(predicate[2:])
        return value >= n if op == ">=" else value == n
    if kind == "text":
        return value == "absent" if predicate == "absent" else value != "absent"
    return False


def reached(doc: dict, surface: str, facts: Mapping) -> list[str]:
    out = []
    for row in doc["rows"]:
        if row["surface"] != surface or row.get("retired"):
            continue
        if all(holds(doc["facts"][name], pred, facts.get(name)) for name, pred in row["when"].items()):
            out.append(row["id"])
    return out
