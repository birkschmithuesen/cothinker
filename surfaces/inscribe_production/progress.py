# CoThinker — InScribe production surface: what a group has produced so far
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pure readers over a group's board, in the payload shapes the blocks emit
(issue #347). The Workbench, the Script tab and the operator monitor all
read through here, so the three never disagree about a group's terms,
questions or interviews. `guide_of` reads the interview guide file the
interview-questions block writes. Nothing here writes to the board."""
from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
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
#: the template's interview-questions block id; the block writes its guide to
#: <session_dir>/artefacts/<block id>/guide.<lang>.md (shared/session_runtime.py)
QUESTIONS_BLOCK = "interview-questions"
GUIDE_FILE = "guide.{language}.md"
_SECTION = "## "
_NUMBERED = re.compile(r"^\d+\.\s+(\S.*?)\s*$")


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


def question_list(intents: Sequence[ViewIntent]) -> dict | None:
    """The question list as the room sees it: while rows are still open (sorting)
    only kept rows count, afterwards every row that was not rejected. Numbers run
    across the groups; None when nothing is shown."""
    listing = _by_id(intents, QUESTIONS)
    raw = _payload(listing).get("groups") if listing else None
    parsed = []
    for group in raw if isinstance(raw, list) else []:
        if not isinstance(group, Mapping):
            continue
        rows = [r for r in group.get("rows") or [] if isinstance(r, Mapping)
                and isinstance(r.get("text"), str)] if isinstance(group.get("rows"), list) else []
        heading = group.get("heading")
        parsed.append((heading.strip() if isinstance(heading, str) else "", rows))
    sorting = any(r.get("state") == "open" for _, rows in parsed for r in rows)
    shown = ("accepted", "edited")
    groups, n = [], 0
    for heading, rows in parsed:
        kept = [r["text"] for r in rows
                if (r.get("state") in shown if sorting else r.get("state") != "rejected")]
        if kept:
            groups.append({"heading": heading,
                           "rows": [{"n": n + i, "text": t} for i, t in enumerate(kept, 1)]})
            n += len(kept)
    return {"sorting": sorting, "kept": n, "groups": groups} if n else None


def questions_of(intents: Sequence[ViewIntent]) -> list[str]:
    """Every question row that was not rejected (the Workbench's rule; the monitor
    uses `question_list`, which also hides open rows while sorting)."""
    listing = _by_id(intents, QUESTIONS)
    out: list[str] = []
    for group in _payload(listing).get("groups") or [] if listing else []:
        for row in group.get("rows") or [] if isinstance(group, Mapping) else []:
            if (isinstance(row, Mapping) and row.get("state") != "rejected"
                    and isinstance(row.get("text"), str)):
                out.append(row["text"])
    return out


def term_details_of(intents: Sequence[ViewIntent]) -> list[dict]:
    """Reason and double meaning per term of `terms:board`, only for terms
    that carry one of them (the confirmed-words table carries neither)."""
    board = _by_id(intents, TERMS_BOARD)
    out = []
    for entry in _payload(board).get("terms") or [] if board else []:
        term = _term(entry)
        if term is None or not isinstance(entry, Mapping):
            continue
        reason = str(entry.get("reason") or "").strip()
        double = str(entry.get("double_meaning") or "").strip()
        if reason or double:
            out.append({"term": term, "reason": reason, "double_meaning": double})
    return out


def questions_by_term(intents: Sequence[ViewIntent]) -> list[tuple[str, list[str]]]:
    """Every term in board order with its kept questions (the choice-list
    group headed by that term), then one trailing term-less entry (`""`)
    holding the questions of every other group."""
    listing = _by_id(intents, QUESTIONS)
    order: list[str] = []
    rows_of: dict[str, list[str]] = {}
    for group in _payload(listing).get("groups") or [] if listing else []:
        if not isinstance(group, Mapping):
            continue
        heading = str(group.get("heading") or "")
        if heading not in rows_of:
            order.append(heading)
            rows_of[heading] = []
        rows_of[heading] += [row["text"] for row in group.get("rows") or []
                             if isinstance(row, Mapping) and row.get("state") != "rejected"
                             and isinstance(row.get("text"), str)]
    terms = terms_of(intents)
    rest = [q for h in order if h not in terms for q in rows_of[h]]
    return [(t, rows_of.get(t, [])) for t in terms] + ([("", rest)] if rest else [])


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


def short_forms(entry: Mapping, limit: int | None = 3) -> list[str]:
    return [f["short"] for f in entry.get("findings") or []
            if isinstance(f, Mapping) and f.get("short")][:limit]


def piece_of(intents: Sequence[ViewIntent]) -> Mapping | None:
    for intent in intents:
        if (intent.id.startswith(PIECE_PREFIX) and intent.kind == "artefact"
                and isinstance(intent.payload, Mapping)):
            return intent.payload
    return None


def piece_fields(intents: Sequence[ViewIntent]) -> dict:
    """Title, setting, story, core theme, main conflict, character names and scene
    count of the piece on the board (all empty without one). Each frame text is
    read from its own frame key."""
    piece = piece_of(intents) or {}
    frame = piece.get("frame")
    frame = frame if isinstance(frame, Mapping) else {}

    def text(key: str) -> str:
        value = frame.get(key)
        return value.strip() if isinstance(value, str) else ""
    cast = piece.get("cast")
    scenes = piece.get("scenes")
    return {"title": text("title"), "setting": text("setting"), "story": text("story"),
            "core_theme": text("core_theme"), "main_conflict": text("main_conflict"),
            "characters": [c["name"] for c in (cast if isinstance(cast, list) else [])
                           if isinstance(c, Mapping) and isinstance(c.get("name"), str) and c["name"].strip()],
            "scenes": len(scenes) if isinstance(scenes, list) else 0}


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


@dataclass(frozen=True)
class Guide:
    opening: str
    questions: tuple[str, ...]
    closing: str


def parse_guide(text: str) -> Guide | None:
    """The interview guide the interview-questions block writes, read by its
    structure (sections, numbered lines), never by its headings."""
    sections: list[list[str]] = []
    for line in text.splitlines():
        if line.startswith(_SECTION):
            sections.append([])
        elif sections:
            sections[-1].append(line)
    for index, body in enumerate(sections):
        questions = tuple(m.group(1) for m in map(_NUMBERED.match, body) if m)
        if questions:
            opening = "\n".join(sections[index - 1]).strip() if index > 0 else ""
            closing = "\n".join(sections[index + 1]).strip() if index + 1 < len(sections) else ""
            return Guide(opening, questions, closing)
    return None


def guide_path(session_dir: Path | str, language: str) -> Path:
    return Path(session_dir) / "artefacts" / QUESTIONS_BLOCK / GUIDE_FILE.format(language=language)


def guide_of(session_dir: Path | str, language: str) -> Guide | None:
    try:
        text = guide_path(session_dir, language).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return parse_guide(text)


LOG_LIMIT = 20
#: Failed model calls older than this no longer call for attention (the original's incident window).
ATTENTION_WINDOW_S = 7200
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
    recording: bool = False
    link_token: str = ""
    setting: str = ""
    title: str = ""
    story: str = ""
    core_theme: str = ""
    main_conflict: str = ""
    characters: list = field(default_factory=list)
    scenes: int = 0
    question_groups: list = field(default_factory=list)
    sorting: bool = False
    kept: int = 0
    failed_recent: int = 0
    last_activity: float | None = None
    calls_today: list = field(default_factory=list)
    language: str = ""       # the group's own language; empty when unknown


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


def _failed_recent(runtime, now: float | None) -> int:
    moment = time.time() if now is None else now
    if not isinstance(moment, (int, float)) or not math.isfinite(moment):
        return 0
    return sum(1 for c in runtime.tool_calls_since(moment - ATTENTION_WINDOW_S)
               if isinstance(c, Mapping) and not c.get("ok"))


def _last_activity(changes: list, calls: list) -> float | None:
    """The newest time across phase changes and tool calls; None when there is none."""
    times = [c.get("at") for c in (*changes, *calls)]
    times = [t for t in times if isinstance(t, (int, float)) and not isinstance(t, bool)
             and math.isfinite(t)]
    return max(times) if times else None


def _calls_today(runtime, now: float | None) -> list:
    """Model calls since the start of the UTC day (the original's day), per tool."""
    moment = time.time() if now is None else now
    if not isinstance(moment, (int, float)) or isinstance(moment, bool) or not math.isfinite(moment):
        return []
    counts: dict[str, list[int]] = {}
    for c in runtime.tool_calls_since(moment - moment % 86400):
        if not isinstance(c, Mapping):
            continue
        row = counts.setdefault(str(c.get("tool")), [0, 0])
        row[0] += 1
        row[1] += 0 if c.get("ok") else 1
    return [{"tool": tool, "count": n, "failed": failed} for tool, (n, failed) in sorted(counts.items())]


def group_progress(group, language: str = "en", now: float | None = None) -> GroupProgress:
    runtime = group.runtime
    phases = runtime.cfg.template.phases
    current = runtime.phases.current()
    intents = room_intents(group)
    changes = [{"from": c.from_id, "to": c.to_id, "cause": c.cause, "at": c.at}
               for c in reversed(runtime.phases.history())][:LOG_LIMIT]
    calls = [{"tool": c.get("tool"), "block": c.get("block"), "ok": bool(c.get("ok")), "at": c.get("at")}
             for c in reversed(runtime.tool_calls_since(0))][:LOG_LIMIT]
    listing = question_list(intents) or {"sorting": False, "kept": 0, "groups": []}
    return GroupProgress(
        group_id=group.group_id, number=[p.id for p in phases].index(current.id) + 1,
        total=len(phases), phase_name=_title(current.titles, language),
        interviews=interviews_of(intents), terms=terms_of(intents), questions=[r["text"] for g in listing["groups"] for r in g["rows"]],
        phase_changes=changes, tool_calls=calls,
        bot={"role": AGENT_ROLE, "model": _model(group),
             "last_change": changes[0]["at"] if changes else None},
        recording=is_recording(intents), link_token=group.link_token,
        language=str(getattr(group, "language", "") or ""),
        question_groups=listing["groups"], sorting=listing["sorting"], kept=listing["kept"],
        failed_recent=_failed_recent(runtime, now),
        last_activity=_last_activity(changes, calls), calls_today=_calls_today(runtime, now), **piece_fields(intents))
