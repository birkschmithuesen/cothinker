# tools/parity/normalise.py
"""Snapshot rows are already in the vocabulary; normalising only fixes event comparison."""
from __future__ import annotations


def view_key(row: dict) -> tuple:
    return (row["scenario"], row["step"], row["surface"], row["variant"])


def events_for_diff(events, doc: dict) -> dict:
    out: dict = {}
    for ev in events:
        k = (ev["name"], ev["dir"]) if ev["name"] != "ev.unmapped" else (f"ev.unmapped:{ev.get('raw_type')}", ev["dir"])
        stable = doc["events"].get(ev["name"], {}).get("count_stable", True)
        out[k] = (out.get(k, 0) + ev.get("n", 1)) if stable else True
    return out
