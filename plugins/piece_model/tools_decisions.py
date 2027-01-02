# CoThinker — plugins/piece_model/tools_decisions.py: decision tools (issue #71)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The tools through which the agent proposes a decision (pending until
the group confirms it), the group states one directly (confirmed, in its
own words), or the group confirms a pending proposal. Each wraps a pure
`decisions.py` function in the fixed result envelope, writing through
`PieceStore.update` only on an actual change."""
from __future__ import annotations

from typing import Callable

from shared.modules import ToolSpec

from . import decisions
from .store import PieceStore


def _envelope(result: dict, rev: int) -> dict:
    if not result["ok"]:
        return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": result["error"]}
    return {"ok": True, "data": result["data"], "warnings": result["warnings"], "rev": rev, "error": None}


def _run(store: PieceStore, tool: str, apply: Callable[[dict], dict]) -> dict:
    decision_piece = store.read()
    outcome = apply(decision_piece)
    if not outcome["ok"] or not outcome["changed"]:
        return _envelope(outcome, decision_piece.get("rev", 0))

    captured: dict = {}

    def mutate(working: dict) -> None:
        captured["result"] = apply(working)

    updated = store.update(tool, "agent", mutate)
    return _envelope(captured["result"], updated.get("rev", 0))


def propose_decision(store: PieceStore, text: str) -> dict:
    return _run(store, "propose_decision", lambda piece: decisions.propose_decision(piece, text))


def state_decision(store: PieceStore, text: str) -> dict:
    return _run(store, "state_decision", lambda piece: decisions.state_decision(piece, text))


def confirm_decision(store: PieceStore, id: int) -> dict:
    return _run(store, "confirm_decision", lambda piece: decisions.confirm_decision(piece, id))


def make_tools(store: PieceStore) -> list[ToolSpec]:
    return [
        ToolSpec(
            "propose_decision",
            "Propose a decision; it stays pending until the group confirms it.",
            {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
            lambda text: propose_decision(store, text)),
        ToolSpec(
            "state_decision",
            "Record a decision the group stated directly, confirmed from the start.",
            {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
            lambda text: state_decision(store, text)),
        ToolSpec(
            "confirm_decision",
            "Confirm a pending decision proposal.",
            {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
            lambda id: confirm_decision(store, id)),
    ]
