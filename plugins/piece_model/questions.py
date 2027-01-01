# CoThinker — plugins/piece_model/questions.py: open-questions queue (issue #71)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pure functions for the piece's open-questions queue: a question is
`open` once asked, `answered` once the group settles it, `deferred` while
set aside without being lost, and discarded only on an explicit call --
nothing important from a discussion drops out of this queue by itself."""
from __future__ import annotations


def _ok(data: dict, changed: bool, warnings: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "warnings": warnings or [], "error": None, "changed": changed}


def _refused(error: str) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "error": error, "changed": False}


def _next_id(piece: dict) -> int:
    ids = [q["id"] for q in piece.get("questions", [])]
    return (max(ids) + 1) if ids else 1


def question_by_id(piece: dict, question_id: int) -> dict | None:
    for question in piece.get("questions", []):
        if question["id"] == question_id:
            return question
    return None


def ask_question(piece: dict, text: str) -> dict:
    question = {"id": _next_id(piece), "text": text.strip(), "status": "open", "answer": None}
    piece.setdefault("questions", []).append(question)
    return _ok({"question": question}, changed=True)


def answer_question(piece: dict, question_id: int, answer: str) -> dict:
    question = question_by_id(piece, question_id)
    if question is None:
        return _refused(f"unknown_question: {question_id}")

    question["status"] = "answered"
    question["answer"] = answer.strip()
    return _ok({"question": question}, changed=True)


def defer_question(piece: dict, question_id: int) -> dict:
    question = question_by_id(piece, question_id)
    if question is None:
        return _refused(f"unknown_question: {question_id}")
    if question["status"] == "deferred":
        return _ok({"question": question}, changed=False, warnings=["already deferred"])

    question["status"] = "deferred"
    return _ok({"question": question}, changed=True)


def reopen_question(piece: dict, question_id: int) -> dict:
    question = question_by_id(piece, question_id)
    if question is None:
        return _refused(f"unknown_question: {question_id}")
    if question["status"] == "open":
        return _ok({"question": question}, changed=False, warnings=["already open"])

    question["status"] = "open"
    return _ok({"question": question}, changed=True)


def discard_question(piece: dict, question_id: int) -> dict:
    question = question_by_id(piece, question_id)
    if question is None:
        return _refused(f"unknown_question: {question_id}")

    piece["questions"] = [q for q in piece.get("questions", []) if q["id"] != question_id]
    return _ok({"question_id": question_id}, changed=True)
