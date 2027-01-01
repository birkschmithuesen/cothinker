# CoThinker — plugins/piece_model/decisions.py: decision rules (issue #71)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pure functions that keep the piece's decision log: a decision the agent
proposes is `pending` and carries no weight until the group confirms it;
a decision the group states directly is `confirmed` from the start and
keeps the group's own words. An assistant must never be able to make its
own suggestion count as settled without that confirmation step."""
from __future__ import annotations


def _ok(data: dict, changed: bool, warnings: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "warnings": warnings or [], "error": None, "changed": changed}


def _refused(error: str) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "error": error, "changed": False}


def _next_id(piece: dict) -> int:
    ids = [d["id"] for d in piece.get("decisions", [])]
    return (max(ids) + 1) if ids else 1


def decision_by_id(piece: dict, decision_id: int) -> dict | None:
    for decision in piece.get("decisions", []):
        if decision["id"] == decision_id:
            return decision
    return None


def propose_decision(piece: dict, text: str) -> dict:
    decision = {"id": _next_id(piece), "text": text.strip(), "status": "pending", "source": "agent"}
    piece.setdefault("decisions", []).append(decision)
    return _ok({"decision": decision}, changed=True)


def state_decision(piece: dict, text: str) -> dict:
    decision = {"id": _next_id(piece), "text": text.strip(), "status": "confirmed", "source": "group"}
    piece.setdefault("decisions", []).append(decision)
    return _ok({"decision": decision}, changed=True)


def confirm_decision(piece: dict, decision_id: int) -> dict:
    decision = decision_by_id(piece, decision_id)
    if decision is None:
        return _refused(f"unknown_decision: {decision_id}")
    if decision["status"] == "confirmed":
        return _ok({"decision": decision}, changed=False, warnings=["already confirmed"])

    decision["status"] = "confirmed"
    return _ok({"decision": decision}, changed=True)
