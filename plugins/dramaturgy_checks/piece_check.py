# CoThinker — plugins/dramaturgy_checks/piece_check.py: whole-piece check
# (issue #75)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The whole-piece check (issue #75): one read-only tool, `check_piece()`,
that reports on the piece as a whole rather than scene by scene.

Two sources feed the report:
  * the deterministic checks of `mechanics.py`, run once over every live
    scene -- no model call, always available;
  * one judge-model call with the `piece_check` prompt, asking whether the
    piece's scenes add up to a coherent whole in their given order.

The judge-model call shares `judge.py`'s guards (`judge_equals_writer`,
`model_consent_required`): a model must not grade its own text at the
piece level either. It is not part of `judge.py`'s per-scene revision
loop, so it is not subject to `max_rounds` -- this tool is read-only and
can be called as often as the group likes.
"""
from __future__ import annotations

import json
from collections import Counter
from typing import Protocol

from shared.llm import LlmPort
from shared.modules import ToolSpec

from .judge import JudgeConfig, check_system_prompt, guard, parse_judge_reply
from .mechanics import Finding, all_findings, from_piece

SEVERITY_RANK = {"hard": 0, "suspicion": 1, "hint": 2}


class PieceReader(Protocol):
    def read(self) -> dict: ...


def _refused(error: str, rev: int) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": error}


def _piece_user_message(piece: dict) -> str:
    scenes = [
        {"id": s["id"], "title": s.get("title", ""),
         "text": " ".join(v for v in (s.get("text") or {}).values() if v)}
        for s in piece.get("scenes", []) if not s.get("removed", False)
    ]
    return json.dumps({
        "main_conflict": (piece.get("frame") or {}).get("main_conflict", ""),
        "scenes": scenes,
    }, ensure_ascii=False)


def check_piece(reader: PieceReader, llm: LlmPort, config: JudgeConfig) -> dict:
    piece = reader.read()
    rev = piece.get("rev", 0)

    error = guard(config, piece)
    if error is not None:
        return _refused(error, rev)

    mechanical: list[Finding] = all_findings(from_piece(piece))

    system = check_system_prompt("piece_check", config.language)
    raw = llm.complete(system, _piece_user_message(piece))
    judged = parse_judge_reply(raw, "piece_check")

    findings = mechanical + judged
    findings.sort(key=lambda f: (
        SEVERITY_RANK.get(f.severity, 9), f.scene if f.scene is not None else 10_000, f.check))
    counts = Counter(f.severity for f in findings)

    return {"ok": True, "data": {
        "findings": [f.as_dict() for f in findings],
        "counts": {k: counts.get(k, 0) for k in ("hard", "suspicion", "hint")},
    }, "warnings": [], "rev": rev, "error": None}


def make_tools(reader: PieceReader, llm: LlmPort, config: JudgeConfig) -> list[ToolSpec]:
    return [
        ToolSpec(
            "check_piece",
            "A whole-piece report: deterministic findings over every scene "
            "plus one judge-model check for whether the piece adds up as a "
            "whole.",
            {"type": "object", "properties": {}},
            lambda: check_piece(reader, llm, config),
            read_only=True),
    ]
