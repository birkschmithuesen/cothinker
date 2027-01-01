# CoThinker — plugins/setting_round/check.py: background check of the W-questions
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""While the block round runs, check in the background whether the talk
has already answered each question, so the hint (`round.BlockRound`, from
50% of the block) can name the ids still open, and the final query steps
past whatever this check already answered (`round.BlockRound.
on_setting_check`).

A DIFFERENT concern from `answer.py`: that module answers one closed slot
once, from that slot's own short window. This module watches the whole
block continuously, re-checking every `check_s` seconds against however
much of the discussion has been said so far — no slots, one state machine
for the whole checklist.

Wire event (`setting:check` view intent payload):

    {"type": "setting_check", "items": [{"id": "where", "state":
     "open" | "answered", "answer": "<=60 chars or null"}], "at": <s>,
     "source": "model" | "none"}

Pure bookkeeping below (`SettingCheck`, `apply_item`) plus the prompt
builder and reply parser; the block (`plugins/setting_round/__init__.py`)
owns the cadence check and the `ctx.agent` submission.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from .round import Question, trim


@dataclass(frozen=True)
class SettingCheckParams:
    check_s: float = 60.0
    min_new_words: int = 40
    context_max_chars: int = 6000
    answer_max_chars: int = 60


@dataclass(frozen=True)
class CheckResult:
    """`ok=False`: no usable reply — the caller falls through to
    `SettingCheck.on_failure()`, never inventing a check out of a dead
    call."""
    ok: bool
    items: Tuple[Tuple[str, Optional[str]], ...] = ()
    revoke: Tuple[str, ...] = ()


def apply_item(state: str, answer: Optional[str], model_answer: Optional[str],
               revoked: bool) -> Tuple[str, Optional[str]]:
    """The monotonic state rule: an explicit revoke always wins and
    reopens the item FIRST; after that, a non-null model answer answers
    (or, if already answered, re-answers — no state change, just a refined
    text) the item; a null model answer never closes an already-answered
    item (silence is not a retraction)."""
    if revoked:
        state, answer = "open", None
    if model_answer:
        return "answered", model_answer
    return state, answer


@dataclass
class _Item:
    state: str = "open"
    answer: Optional[str] = None


class SettingCheck:
    """One table's question checklist state across repeated background
    checks. Pure bookkeeping — no I/O, no clock of its own beyond what
    `now` injects."""

    def __init__(self, questions: Sequence[Question], now: Callable[[], float]) -> None:
        if not questions:
            raise ValueError("need at least one question")
        self.questions = list(questions)
        self.ids = [q.id for q in self.questions]
        self.now = now
        self._items: Dict[str, _Item] = {q.id: _Item() for q in self.questions}
        self._last_check_at: Optional[float] = None
        self._last_word_count = 0
        self._in_flight = False
        self._gave_up = False

    def due(self, params: SettingCheckParams, word_count: int) -> bool:
        """One call per `check_s`, only with >= `min_new_words` new words
        since the last check, never while a call for this table is
        already running."""
        if self._in_flight:
            return False
        now = self.now()
        if self._last_check_at is not None and now - self._last_check_at < params.check_s:
            return False
        return word_count - self._last_word_count >= params.min_new_words

    def begin_call(self, word_count: int) -> None:
        """Marks a call as started — `due()` returns False until
        `on_result()`/`on_failure()` ends it."""
        if self._in_flight:
            raise RuntimeError("a check call for this table is already in flight")
        self._in_flight = True
        self._last_check_at = self.now()
        self._last_word_count = word_count

    def on_result(self, result: CheckResult, params: SettingCheckParams) -> dict:
        """Applies the monotonic rule per item, ends the in-flight call,
        clears the once-per-block give-up flag."""
        if not self._in_flight:
            raise RuntimeError("on_result() without a matching begin_call()")
        self._in_flight = False
        self._gave_up = False
        revoked = set(result.revoke)
        # A revoked id may be absent from `items` (the model only has to
        # name ids it has something new to say about) -- still processed.
        answers: Dict[str, Optional[str]] = {qid: raw for qid, raw in result.items if qid in self._items}
        for qid in revoked:
            if qid in self._items and qid not in answers:
                answers[qid] = None
        for qid, raw_answer in answers.items():
            trimmed = trim(raw_answer, params.answer_max_chars) if raw_answer else None
            item = self._items[qid]
            item.state, item.answer = apply_item(item.state, item.answer, trimmed, qid in revoked)
        return self._event(source="model")

    def on_failure(self) -> Optional[dict]:
        """Emits nothing new on a failed call — except exactly one
        `source: none` event the first time this block gives up (previous
        last-known item states unchanged)."""
        if not self._in_flight:
            raise RuntimeError("on_failure() without a matching begin_call()")
        self._in_flight = False
        if self._gave_up:
            return None
        self._gave_up = True
        return self._event(source="none")

    def reset_block(self) -> None:
        """A new block starts: fresh checklist, fresh cadence, the
        once-per-block give-up signal may fire again."""
        self._items = {qid: _Item() for qid in self.ids}
        self._last_check_at = None
        self._last_word_count = 0
        self._in_flight = False
        self._gave_up = False

    def overview(self) -> List[dict]:
        return [{"id": q.id, "text": q.text, "answer": self._items[q.id].answer} for q in self.questions]

    def current_items(self) -> List[dict]:
        """The wire event's own `items` shape, read without a side
        effect — for a reconnecting phone or a test assertion."""
        return [{"id": qid, "state": self._items[qid].state, "answer": self._items[qid].answer}
                for qid in self.ids]

    def _event(self, *, source: str) -> dict:
        return {"type": "setting_check", "items": self.current_items(), "at": self.now(), "source": source}


_BRIEFING_PATH = Path(__file__).parent / "prompts" / "check_briefing.md"


def build_check_prompt(overview: List[dict], new_lines: List[str]) -> str:
    """One self-contained prompt per check call: the fixed briefing (the
    answer format, loaded from `prompts/check_briefing.md`), the question
    catalogue, and only the lines new since the last check (never the
    whole discussion again)."""
    lines = [_BRIEFING_PATH.read_text(encoding="utf-8").rstrip(), "",
            "Questions for this table (id: text):"]
    for q in overview:
        lines.append(f"- {q['id']}: {q['text']}")
    body = ("\n".join(f"{i}: {line}" for i, line in enumerate(new_lines, start=1))
           if new_lines else "(no new speech recognized)")
    lines += ["", "New lines since the last check:", body, "",
             "Update the status. Reply as JSON per the instructions above."]
    return "\n".join(lines)


def parse_check_reply(text: str) -> CheckResult:
    try:
        obj = json.loads(text.strip())
        if not isinstance(obj, dict):
            raise ValueError("reply is not a JSON object")
        items_raw = obj.get("items")
        if not isinstance(items_raw, list):
            raise ValueError("items is not a list")
        items: List[Tuple[str, Optional[str]]] = []
        for it in items_raw:
            if not (isinstance(it, dict) and isinstance(it.get("id"), str)):
                raise ValueError("an item is malformed")
            a = it.get("answer")
            if a is not None and not isinstance(a, str):
                raise ValueError("an item's answer is not a string or null")
            items.append((it["id"], a))
        revoke_raw = obj.get("revoke")
        if not isinstance(revoke_raw, list) or not all(isinstance(r, str) for r in revoke_raw):
            raise ValueError("revoke is not a list of strings")
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return CheckResult(ok=False)
    return CheckResult(ok=True, items=tuple(items), revoke=tuple(revoke_raw))
