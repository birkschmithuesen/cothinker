# CoThinker — plugins/piece_model/tools_questions.py: open-question tools (issue #71)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The tools through which the agent keeps the open-questions queue: ask,
answer, defer, reopen and discard. Each wraps a pure `questions.py`
function in the fixed result envelope, writing through
`PieceStore.update` only on an actual change."""
from __future__ import annotations

from typing import Callable

from shared.modules import ToolSpec

from . import questions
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


def ask_question(store: PieceStore, text: str) -> dict:
    return _run(store, "ask_question", lambda piece: questions.ask_question(piece, text))


def answer_question(store: PieceStore, id: int, answer: str) -> dict:
    return _run(store, "answer_question", lambda piece: questions.answer_question(piece, id, answer))


def defer_question(store: PieceStore, id: int) -> dict:
    return _run(store, "defer_question", lambda piece: questions.defer_question(piece, id))


def reopen_question(store: PieceStore, id: int) -> dict:
    return _run(store, "reopen_question", lambda piece: questions.reopen_question(piece, id))


def discard_question(store: PieceStore, id: int) -> dict:
    return _run(store, "discard_question", lambda piece: questions.discard_question(piece, id))


def make_tools(store: PieceStore) -> list[ToolSpec]:
    return [
        ToolSpec(
            "ask_question", "Add an open question to the queue.",
            {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
            lambda text: ask_question(store, text)),
        ToolSpec(
            "answer_question", "Answer an open question, closing it.",
            {"type": "object", "properties": {
                "id": {"type": "integer"}, "answer": {"type": "string"}},
             "required": ["id", "answer"]},
            lambda id, answer: answer_question(store, id, answer)),
        ToolSpec(
            "defer_question", "Set a question aside without losing it.",
            {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
            lambda id: defer_question(store, id)),
        ToolSpec(
            "reopen_question", "Bring a deferred or answered question back to open.",
            {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
            lambda id: reopen_question(store, id)),
        ToolSpec(
            "discard_question", "Drop a question from the queue without an answer.",
            {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
            lambda id: discard_question(store, id)),
    ]
