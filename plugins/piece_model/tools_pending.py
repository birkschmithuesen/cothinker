# CoThinker — plugins/piece_model/tools_pending.py: pending-outcome tools (issue #71)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The tools through which discussion outcomes are staged as pending items
(returning the `offer_choices` payload for `plugins/choice_list`) and a
finished choice list's `choices_done` result is landed: only the accepted
and edited ids reach the piece, never the rejected ones. Both write
through `PieceStore.update` only on an actual change."""
from __future__ import annotations

from typing import Callable

from shared.modules import ToolSpec

from . import pending
from .store import PieceStore


def _envelope(result: dict, rev: int) -> dict:
    if not result["ok"]:
        return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": result["error"]}
    return {"ok": True, "data": result["data"], "warnings": result["warnings"], "rev": rev, "error": None}


def _run(store: PieceStore, tool: str, apply: Callable[[dict], dict]) -> dict:
    staging_piece = store.read()
    outcome = apply(staging_piece)
    if not outcome["ok"] or not outcome["changed"]:
        return _envelope(outcome, staging_piece.get("rev", 0))

    captured: dict = {}

    def mutate(working: dict) -> None:
        captured["result"] = apply(working)

    updated = store.update(tool, "agent", mutate)
    return _envelope(captured["result"], updated.get("rev", 0))


def stage_outcomes(store: PieceStore, list_id: str, kind: str, texts: list[str]) -> dict:
    return _run(store, "stage_outcomes",
                lambda piece: pending.stage_outcomes(piece, list_id, kind, texts))


def land_outcomes(store: PieceStore, list_id: str, accepted: list[str],
                  edited: dict[str, str] | None = None) -> dict:
    return _run(store, "land_outcomes",
                lambda piece: pending.land_outcomes(piece, list_id, accepted, edited))


def make_tools(store: PieceStore) -> list[ToolSpec]:
    return [
        ToolSpec(
            "stage_outcomes",
            "Stage a discussion's outcomes as pending items and get the choice-list offer for them.",
            {"type": "object", "properties": {
                "list_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["decision", "question"]},
                "texts": {"type": "array", "items": {"type": "string"}}},
             "required": ["list_id", "kind", "texts"]},
            lambda list_id, kind, texts: stage_outcomes(store, list_id, kind, texts)),
        ToolSpec(
            "land_outcomes",
            "Land a finished choice list: only accepted (and edited) pending items reach the piece.",
            {"type": "object", "properties": {
                "list_id": {"type": "string"},
                "accepted": {"type": "array", "items": {"type": "string"}},
                "edited": {"type": "object", "additionalProperties": {"type": "string"}}},
             "required": ["list_id", "accepted"]},
            lambda list_id, accepted, edited=None: land_outcomes(store, list_id, accepted, edited)),
    ]
