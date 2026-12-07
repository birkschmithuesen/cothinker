# CoThinker — InScribe production surface: example content on a group's board
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Seeds a group's board with the intents the production blocks emit, in
their payload shapes, for the design gate and the tests (issue #347).

The payloads are written literally: a surface may not import `blocks.*`
(tests/test_import_boundaries.py). `tests/test_fixture.py` pins each one to
the block's own view function. `FixtureLlm` and `fixture_loader` let the
design gate and the tests run the real interview-round and condense blocks
without a model."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Callable, Mapping, Sequence

from shared.block_registry import load_block
from shared.surface import ViewIntent

from . import progress

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "progress.toml"
FIXTURE_BLOCK = "fixture"
QUESTIONS_LIST_ID = "questions"
PIECE_INTENT = "piece:summary"
#: Section of the fixture -> the production phase that produces it.
SECTION_PHASE = {"terms": "terms", "questions": "questions", "interviews": "interviews",
                 "piece": "frame", "script": "script"}


def load(path: Path = FIXTURE) -> dict:
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))


def terms_payload(terms: Sequence[str]) -> dict:
    return {"terms": [{"term": t} for t in terms], "selectable": False}


def questions_payload(questions: Sequence[str]) -> dict:
    rows = [{"id": f"q{n}", "text": q, "state": "accepted"} for n, q in enumerate(questions, 1)]
    return {"list_id": QUESTIONS_LIST_ID, "title": "Questions",
            "groups": [{"heading": "", "rows": rows}],
            "counter": {"open": 0, "accepted": len(rows), "rejected": 0, "edited": 0,
                        "total": len(rows)},
            "allow_edit": True, "done_label": "Done"}


def interviews_payload(interviews: Sequence[Mapping]) -> dict:
    listed = [{"id": iv["id"], "name": iv["name"], "summary": iv["summary"],
               "findings": [dict(f) for f in iv["findings"]]} for iv in interviews]
    last = listed[-1]
    return {"mode": "interview", "summary": last["summary"], "findings": last["findings"],
            "interview": {"id": last["id"], "name": last["name"]}, "interviews": listed}


def piece_payload(piece: Mapping) -> dict:
    return {"rev": 1, "title": piece["title"], "frame": dict(piece["frame"]),
            "cast": [{"id": c["id"], "name": c.get("name", "")} for c in piece["cast"]],
            "scenes": [{"order": s["order"], "phase": s["phase"], "title": s["title"],
                        "has_gap": bool(s.get("has_gap", False))} for s in piece["scenes"]]}


def script_name(language: str) -> str:
    return f"script-{language}.md"


def script_payload(language: str) -> dict:
    name = script_name(language)
    return {"name": name, "artefact": name, "kind": "script", "language": language, "format": "md"}


def _phase_index(group, phase_id: str) -> int:
    return [p.id for p in group.runtime.cfg.template.phases].index(phase_id)


def seed(group, phase_id: str, data: Mapping) -> None:
    """Puts every section produced at or before `phase_id` on the group's
    board and removes the others; safe to call in any order, any number of
    times."""
    board = group.runtime.intents
    upto = _phase_index(group, phase_id)
    language = group.language
    artefacts = Path(group.runtime.cfg.session_dir) / "artefacts"
    sections = {
        "terms": (progress.TERMS_BOARD, "choice_list", lambda: terms_payload(data["terms"])),
        "questions": (progress.QUESTIONS, "choice_list", lambda: questions_payload(data["questions"])),
        "interviews": (progress.INTERVIEWS, "artefact", lambda: interviews_payload(data["interviews"])),
        "piece": (PIECE_INTENT, "artefact", lambda: piece_payload(data["piece"])),
        "script": (f"{progress.SCRIPT_PREFIX}{language}:md", "artefact", lambda: script_payload(language)),
    }
    for section, (intent_id, kind, build) in sections.items():
        if _phase_index(group, SECTION_PHASE[section]) <= upto:
            board.put(ViewIntent(id=intent_id, block=FIXTURE_BLOCK, kind=kind,
                                 audience="room", payload=build()))
        else:
            board.remove(intent_id)
    script_file = artefacts / script_name(language)
    if _phase_index(group, SECTION_PHASE["script"]) <= upto:
        artefacts.mkdir(parents=True, exist_ok=True)
        script_file.write_text(data["script_md"], encoding="utf-8")
    elif script_file.exists():
        script_file.unlink()


def seed_notes(group, notes: Sequence[str]) -> None:
    for n, text in enumerate(notes, 1):
        group.runtime.intents.put(ViewIntent(id=f"note:{n}", block=FIXTURE_BLOCK, kind="prompt",
                                             audience="operator", payload={"text": text}))


class FixtureLlm:
    """An `LlmPort` for the interview write-up: a fixed English summary and
    one finding whose quote is the first six words of the first segment (a
    verbatim substring, so condense keeps it)."""

    SUMMARY = ("The group talked with the interviewee about their daily work "
               "and the moments that matter to them.")

    def complete(self, system: str, user: str, *, timeout_s: float = 60) -> str:
        segments = json.loads(user).get("segments") or [{"text": ""}]
        quote = " ".join(str(segments[0].get("text", "")).split()[:6])
        return json.dumps({"summary": self.SUMMARY, "findings": [
            {"topic": "daily work", "short": "daily work", "quote": quote}]})


class _Idle:
    api_version = 1

    def __init__(self, block_id: str) -> None:
        self.id = block_id

    def start(self, ctx, config) -> None:
        pass

    def on_event(self, ev):
        return ()

    def stop(self) -> None:
        pass


def fixture_loader(real: frozenset[str] = frozenset({"interview-round", "condense"})
                   ) -> Callable[[str], object]:
    """The block loader of the design gate and the flow tests: the real
    block for each package in `real`, an idle one for every other."""
    return lambda package: load_block(package) if package in real else _Idle(package)
