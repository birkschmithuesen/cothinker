# CoThinker — plugins/write_text: the two read-only editor tools
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Agent tools of the `write-text` block, reached over the session's MCP server.

`pick_questions(genre)`: which editor questions a draft of this genre needs to be asked.
`collect_answers(scene_filename, answers)`: turns the raw answers of the editor children into the
verdict the editor round produces (verbatim-quote check, count threshold), reading the scene text
from the table's own folder. Neither asks a model; both reuse `prologue_editor`.

Result envelope: `{"ok", "data", "warnings", "rev", "error"}`; `ok` False carries
`error` as `"<code>: <detail>"`.
"""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Mapping, Sequence

from shared.modules import ToolSpec

from .prologue import prologue_editor as pe


def _fail(code: str, detail: str) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "rev": None, "error": f"{code}: {detail}"}


def _ok(data: Mapping) -> dict:
    return {"ok": True, "data": dict(data), "warnings": [], "rev": None, "error": None}


def pick_questions(genre: str = "") -> dict:
    if not isinstance(genre, str):
        return _fail("bad_args", "genre must be a string")
    questions = pe.questions_for(genre)
    return _ok({"questions": [{"id": qid, "text": text} for qid, text in questions]})


def _to_answer(raw: Mapping, scene_text: str) -> "pe.EditorAnswer":
    qid = raw.get("question_id", "")
    if not isinstance(qid, str):
        return pe.EditorAnswer("", "error", token="bad_shape")
    if qid in pe.COUNT_IDS:
        quotes, count = raw.get("quotes") or [], raw.get("count")
        # the shape is checked before anything is joined: a non-string quote is a bad shape, not a crash
        if (not isinstance(count, int) or isinstance(count, bool) or count < 0
                or not isinstance(quotes, list) or len(quotes) != count
                or not all(isinstance(q, str) for q in quotes)):
            return pe.EditorAnswer(qid, "error", token="bad_shape")
        joined = " | ".join(quotes)
        if not all(pe.quote_verbatim(q, scene_text) for q in quotes):
            return pe.EditorAnswer(qid, "invalid", quote=joined, count=count, token="quote_not_verbatim")
        if count > 2:
            return pe.EditorAnswer(qid, "no", quote=joined, recommendation=pe.COUNT_RECOMMENDATION, count=count)
        return pe.EditorAnswer(qid, "yes", quote=joined, count=count)

    answer, quote, recommendation = raw.get("answer"), raw.get("quote"), raw.get("recommendation", "")
    if answer not in ("yes", "no") or not isinstance(quote, str):
        return pe.EditorAnswer(qid, "error", token="bad_shape")
    if not pe.quote_verbatim(quote, scene_text):
        return pe.EditorAnswer(qid, "invalid", quote=quote, recommendation=recommendation or "",
                               token="quote_not_verbatim")
    return pe.EditorAnswer(qid, answer, quote=quote, recommendation=recommendation or "")


def collect_answers(table_dir: Path, scene_filename: str, answers: Sequence) -> dict:
    if not isinstance(scene_filename, str) or not scene_filename or Path(scene_filename).name != scene_filename:
        return _fail("bad_args", "scene_filename must be a plain file name in the table folder")
    if not isinstance(answers, list) or not all(isinstance(a, Mapping) for a in answers):
        return _fail("bad_args", "answers must be a list of objects")
    try:
        scene_text = (Path(table_dir) / scene_filename).read_text(encoding="utf-8")
    except OSError:
        return _fail("scene_not_found", scene_filename)
    collected = [_to_answer(raw, scene_text) for raw in answers]
    return _ok({"summary": pe.summarize(collected), "recommendations": pe.recommendations_text(collected),
                "answers": [asdict(a) for a in collected]})


def tool_specs(table_dir: Path) -> list[ToolSpec]:
    return [
        ToolSpec(
            name="pick_questions",
            description="Which editor questions a draft of this genre needs to be asked (universal and "
                        "count questions always; genre questions only for a known genre).",
            parameters={"type": "object", "properties": {"genre": {"type": "string"}}, "required": ["genre"]},
            fn=pick_questions, read_only=True),
        ToolSpec(
            name="collect_answers",
            description="Turn the editor children's raw answers into a verdict: every quote must appear "
                        "verbatim in the scene file of the table folder; a count above two is a no.",
            parameters={"type": "object",
                        "properties": {
                            "scene_filename": {"type": "string"},
                            "answers": {"type": "array", "items": {"type": "object"}}},
                        "required": ["scene_filename", "answers"]},
            fn=lambda scene_filename, answers: collect_answers(table_dir, scene_filename, answers),
            read_only=True),
    ]
