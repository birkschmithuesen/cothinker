"""Recorded-run check (design section 10): a raw behaviour log of the original target against a
recorded run, per checkpoint, as multisets of normalised rows. The normaliser comes from the
private rig by explicit path; the tolerance list is closed and every entry carries its
measurement."""
from __future__ import annotations

import collections
import importlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

TOLERANCES = {
    "T1": {"label": "loopback-port", "rule": "127.0.0.1:<n> -> 127.0.0.1:PORT in strings",
           "reason": "every run picks free ports", "measured": "floor probe seatQrUrl, 4 rows (M section 2.4)"},
    "T2": {"label": "list-order", "rule": "list items sorted by canonical JSON",
           "reason": "iteration and network interleaving",
           "measured": "wall probe persons/rendered, ws frame lists (M section 2.4)"},
    "T3": {"label": "clock", "rule": "drop key clock at any depth", "reason": "wall clock",
           "measured": "ws hello frames (M section 2.4)"},
    "T4": {"label": "phase_t0", "rule": "drop key phase_t0 at any depth", "reason": "wall clock",
           "measured": "ws desk_state frames (M section 2.4)"},
    "T5": {"label": "device", "rule": "drop key device at any depth",
           "reason": "a fresh browser context gets a fresh device id", "measured": "phone hello frames (M section 2.4)"},
}
_PORT = re.compile(r"127\.0\.0\.1:\d+")
_DROP = {"T3": "clock", "T4": "phase_t0", "T5": "device"}


def _key(v) -> str:
    return json.dumps(v, sort_keys=True)


def canon(value, tol: set[str]):
    drop = {_DROP[t] for t in tol if t in _DROP}

    def walk(v):
        if isinstance(v, dict):
            return {k: walk(w) for k, w in v.items() if k not in drop}
        if isinstance(v, list):
            items = [walk(w) for w in v]
            return sorted(items, key=_key) if "T2" in tol else items
        if isinstance(v, str) and "T1" in tol:
            return _PORT.sub("127.0.0.1:PORT", v)
        return v
    return walk(value)


def load_normaliser(spec: str):
    directory, _, target = spec.rpartition(":")
    module, _, attr = target.rpartition(".")
    sys.path.insert(0, directory)
    try:
        return getattr(importlib.import_module(module), attr)
    finally:
        sys.path.remove(directory)


@dataclass(frozen=True)
class Result:
    checkpoints_equal: int
    checkpoints: int
    rows_equal: int
    rows: int
    lines: list


def _diff_keys(a: dict, partner: dict | None) -> str:
    if partner is None:
        return "no-partner"
    da, db = a.get("data"), partner.get("data")
    if isinstance(da, dict) and isinstance(db, dict):
        return ",".join(sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))) or "-"
    return "data"


def compare(reference: list, run: list, normalise, tol: set[str]) -> Result:
    order: list[str] = []
    for r in list(reference) + list(run):
        if r["checkpoint"] not in order:
            order.append(r["checkpoint"])
    ce = rows_equal = total = 0
    lines: list[str] = []
    for cp in order:
        a = collections.Counter(_key(canon(normalise(r), tol)) for r in reference if r["checkpoint"] == cp)
        b = collections.Counter(_key(canon(normalise(r), tol)) for r in run if r["checkpoint"] == cp)
        eq = sum((a & b).values())
        rows_equal += eq
        total += max(sum(a.values()), sum(b.values()))
        if a == b:
            ce += 1
            continue
        missing, extra = [json.loads(s) for s in (a - b).elements()], [json.loads(s) for s in (b - a).elements()]
        for mine, other, word in ((missing, extra, "missing"), (extra, missing, "extra")):
            for r in mine:
                partner = next((o for o in other if o["source"] == r["source"] and o["kind"] == r["kind"]), None)
                lines.append(f"{cp} {r['source']} {r['kind']} {word} keys={_diff_keys(r, partner)}")
    return Result(ce, len(order), rows_equal, total, lines)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
