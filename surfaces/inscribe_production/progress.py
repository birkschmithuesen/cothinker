# CoThinker — InScribe production surface: what a group has produced so far
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pure readers over a group's board, in the payload shapes the blocks emit
(issue #347). The Workbench, the Script tab and the operator monitor all
read through here, so the three never disagree about a group's terms,
questions or interviews. Nothing here writes to the board."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping, Sequence

import yaml

from shared.session_runtime import ARTEFACT_NAME
from shared.surface import ViewIntent

from .page import _title

TERMS_BOARD = "terms:board"
WORDS_CONFIRMED = "words-confirmed"
QUESTIONS = "choices:questions"
INTERVIEWS = "condense:interview"
PIECE_PREFIX = "piece:"
SCRIPT_PREFIX = "export:script:"
RECORDING_BLOCK = "interview-round"
RECORDING_KEY = "interview:recording"


def _payload(intent: ViewIntent) -> Mapping:
    return intent.payload if isinstance(intent.payload, Mapping) else {}


def _by_id(intents: Sequence[ViewIntent], intent_id: str) -> ViewIntent | None:
    return next((i for i in intents if i.id == intent_id), None)


def _term(item: object) -> str | None:
    if isinstance(item, Mapping):
        item = item.get("term")
    return item.strip() or None if isinstance(item, str) else None


def terms_of(intents: Sequence[ViewIntent]) -> list[str]:
    for intent_id, key in ((TERMS_BOARD, "terms"), (WORDS_CONFIRMED, "confirmed")):
        found = _by_id(intents, intent_id)
        if found is not None:
            return [t for t in (_term(x) for x in _payload(found).get(key) or []) if t]
    return []


def questions_of(intents: Sequence[ViewIntent]) -> list[str]:
    listing = _by_id(intents, QUESTIONS)
    out: list[str] = []
    for group in _payload(listing).get("groups") or [] if listing else []:
        for row in group.get("rows") or [] if isinstance(group, Mapping) else []:
            if (isinstance(row, Mapping) and row.get("state") != "rejected"
                    and isinstance(row.get("text"), str)):
                out.append(row["text"])
    return out


def _interview(entry: Mapping) -> dict:
    findings = [{"topic": str(f.get("topic") or ""), "short": str(f.get("short") or ""),
                 "quote": str(f.get("quote") or "")}
                for f in entry.get("findings") or [] if isinstance(f, Mapping)]
    return {"id": entry.get("id"), "name": entry.get("name"),
            "summary": str(entry.get("summary") or ""), "findings": findings}


def interviews_of(intents: Sequence[ViewIntent]) -> list[dict]:
    written = _by_id(intents, INTERVIEWS)
    if written is None:
        return []
    payload = _payload(written)
    listed = payload.get("interviews")
    if isinstance(listed, list):
        return [_interview(e) for e in listed if isinstance(e, Mapping)]
    if payload.get("summary") or payload.get("findings"):   # written before `interviews` existed
        return [_interview({**payload, "id": None, "name": None})]
    return []


def interview_label(entry: Mapping, index: int, text: Mapping[str, str]) -> str:
    name = entry.get("name")
    return name if isinstance(name, str) and name else text["interview_fallback"].format(n=index)


def short_forms(entry: Mapping, limit: int = 3) -> list[str]:
    return [f["short"] for f in entry.get("findings") or []
            if isinstance(f, Mapping) and f.get("short")][:limit]


def piece_of(intents: Sequence[ViewIntent]) -> Mapping | None:
    for intent in intents:
        if (intent.id.startswith(PIECE_PREFIX) and intent.kind == "artefact"
                and isinstance(intent.payload, Mapping)):
            return intent.payload
    return None


@dataclass(frozen=True)
class ScriptFile:
    language: str
    format: str
    name: str


def script_of(intents: Sequence[ViewIntent], exists: Callable[[str], bool]) -> list[ScriptFile]:
    out = []
    for intent in intents:
        if not intent.id.startswith(SCRIPT_PREFIX) or intent.kind != "artefact":
            continue
        payload = _payload(intent)
        name = payload.get("name") or payload.get("artefact")
        if isinstance(name, str) and ARTEFACT_NAME.match(name) and exists(name):
            out.append(ScriptFile(str(payload.get("language") or ""),
                                  str(payload.get("format") or ""), name))
    return out


def is_recording(intents: Sequence[ViewIntent]) -> bool:
    return any(i.block == RECORDING_BLOCK and i.kind == "status"
               and _payload(i).get(RECORDING_KEY) is True for i in intents)


LOG_LIMIT = 20
AGENT_ROLE = "main"


@dataclass(frozen=True)
class GroupProgress:
    group_id: str
    number: int
    total: int
    phase_name: str
    interviews: list
    terms: list
    questions: list
    phase_changes: list
    tool_calls: list
    bot: dict


def room_intents(group) -> list[ViewIntent]:
    return [i for i in group.runtime.intents.current() if i.audience == "room"]


def _model(group) -> str | None:
    try:
        config = yaml.safe_load((group.profile_dir / "config.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    model = config.get("model") if isinstance(config, Mapping) else None
    value = model.get("default") if isinstance(model, Mapping) else None
    return value if isinstance(value, str) and value else None


def group_progress(group, language: str = "en") -> GroupProgress:
    runtime = group.runtime
    phases = runtime.cfg.template.phases
    current = runtime.phases.current()
    intents = room_intents(group)
    changes = [{"from": c.from_id, "to": c.to_id, "cause": c.cause, "at": c.at}
               for c in reversed(runtime.phases.history())][:LOG_LIMIT]
    calls = [{"tool": c.get("tool"), "block": c.get("block"), "ok": bool(c.get("ok")), "at": c.get("at")}
             for c in reversed(runtime.tool_calls_since(0))][:LOG_LIMIT]
    return GroupProgress(
        group_id=group.group_id, number=[p.id for p in phases].index(current.id) + 1,
        total=len(phases), phase_name=_title(current.titles, language),
        interviews=interviews_of(intents), terms=terms_of(intents), questions=questions_of(intents),
        phase_changes=changes, tool_calls=calls,
        bot={"role": AGENT_ROLE, "model": _model(group),
             "last_change": changes[0]["at"] if changes else None})
