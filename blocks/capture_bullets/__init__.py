# CoThinker — blocks/capture_bullets: the main turn's reply as bullets
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Building block `capture-bullets` (issue #49, Wave B.8; the one-day
table format, issue #65).

`mode = "meeting"` (default, unchanged since Wave B.8): input
`CoreEvent("agent_reply", {"text": str, "turn": int})`, the main agent
turn's raw reply. The block writes no file (ADR 0005, ADR 0006); it only
emits `block_output` events, all with `"from": "capture-bullets"`:

- `{"kind": "bullet", "section", "text", "topic_id", "turn"}`, one per item
  of verlauf / entscheidungen / aufgaben / offene_fragen.
- `{"kind": "stage_proposal", "turn", "action": {...}}`, one per `buehne`
  item. The session host appends these to the proposal file; it stays the
  only writer of the proposal file and of buehne.json.
- `{"kind": "parse_failed", "turn", "reason", "failed", "raw"}` when the
  reply does not parse: the turn counts as failed and `raw` goes to the
  run trace. No bullet and no proposal is emitted then.

The host passes `failure_markers` (the worker's `FAILURE_MARKERS`) to the
constructor; a reply containing one is a failed parse. The block itself
never imports `gateway`.

`mode = "table"` (the one-day format): input `utterance` (one STT final of
the interview or the sort step), `segment` (a boundary -- the just-closed
answer during the interview, a pause-triggered check during the sort
step) and `phase` (`{"to": ...}`, gates the sort step's rolling echo). The
model call itself goes through `client`, a plain duck-typed object with
`chat(model_id, system, user, schema, *, max_tokens=None) -> reply`
(`reply.text` is the raw JSON string) -- the same way
`blocks/decisions_tasks_questions`'s decider gets its own client; this
block never selects a backend or a model id. With no `client`, table mode
accumulates and decides but never calls out, same effect as a block
without one of its config's needed pieces.

Emits, additionally in table mode:

- `{"kind": "bullet", "bullets", "terms", "answer_id", "person", "final": True}`,
  one per real, closed answer (`live_notes.is_real_answer`, `postprocess_notes`,
  `pairing.pair_terms`): `bullets` is the shown notes, `terms` the matching
  `{"label", "note", "evidence"}` entries (`note` indexes `bullets`).
- `{"kind": "echo", "text", "pair", "persons"}`, one per genuinely new
  thought the sort step's rolling echo accepts (`echo.RollingEcho`,
  `echo.call_echo`).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping, Optional, Sequence

from shared.agent import FAILURE_MARKERS
from shared.blocks import BLOCK_API_VERSION, BlockContext
from shared.modules import CoreEvent

from .echo import RollingEcho, call_echo, _build_user_text as _echo_user_text
from .live_notes import call_notes, is_real_answer, notes_final_prompt, postprocess_notes
from .parse import MINUTES_SECTIONS, CapturedTurn, ParseFailure, parse_reply

BLOCK_ID = "capture-bullets"
MODES = ("meeting", "table")
_PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

__all__ = ["BLOCK_ID", "CaptureBulletsBlock", "CapturedTurn", "ParseFailure",
           "make_block", "parse_reply"]


def _out(**payload: object) -> CoreEvent:
    return CoreEvent("block_output", {"from": BLOCK_ID, **payload})


def _echo_prompt(language: str) -> str:
    suffix = "" if language == "de" else ".en"
    return (_PROMPTS_DIR / f"echo{suffix}.md").read_text(encoding="utf-8")


class CaptureBulletsBlock:
    id = BLOCK_ID
    api_version = BLOCK_API_VERSION

    def __init__(self, failure_markers: Sequence[str] = (), *, mode: str = "meeting",
                 client: Optional[object] = None, model_id: str = "") -> None:
        if mode not in MODES:
            raise ValueError(f"capture-bullets: unknown mode {mode!r}, want one of {MODES}")
        self._failure_markers = tuple(failure_markers)
        self.mode = mode
        self._client = client
        self._model_id = model_id
        self._language = "en"
        self._answers: dict = {}             # answer_id -> {"lines", "speech_s", "questions_shown", "person"}
        self._prev_bullets: dict = {}         # answer_id -> last shown bullets (note-edit pairing)
        self._prev_terms: dict = {}
        self._phase: Optional[str] = None
        self._echo = RollingEcho()

    def start(self, ctx: Optional[BlockContext], config: Mapping[str, object]) -> None:
        if ctx is not None:
            self._language = getattr(ctx, "language", "en") or "en"

    def stop(self) -> None:
        pass

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self.mode == "table":
            return self._on_event_table(ev)
        return self._on_event_meeting(ev)

    # ------------------------------------------------------- meeting mode
    def _on_event_meeting(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind != "agent_reply" or not isinstance(ev.payload, Mapping):
            return []
        turn = ev.payload.get("turn")
        got = parse_reply(ev.payload.get("text", ""),
                          self._failure_markers)
        if isinstance(got, ParseFailure):
            return [_out(kind="parse_failed", turn=turn, reason=got.reason,
                         failed=got.failed, raw=got.raw)]
        out = []
        for section in MINUTES_SECTIONS:
            for item in getattr(got, section):
                out.append(_out(kind="bullet", section=section,
                                text=item["text"], topic_id=item["topic_id"],
                                turn=turn))
        for action in got.buehne:
            out.append(_out(kind="stage_proposal", turn=turn, action=action))
        return out

    # --------------------------------------------------------- table mode
    def _on_event_table(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "phase" and isinstance(ev.payload, Mapping):
            self._phase = ev.payload.get("to")
            return []
        if ev.kind == "utterance" and isinstance(ev.payload, Mapping):
            return self._on_utterance(ev.payload)
        if ev.kind == "segment" and isinstance(ev.payload, Mapping):
            return self._on_segment(ev.payload)
        return []

    def _on_utterance(self, payload: Mapping) -> Sequence[CoreEvent]:
        text = str(payload.get("text") or "").strip()
        if not text:
            return []
        if self._phase == "sort":
            self._echo.add_final(payload.get("at", 0.0), payload.get("speaker"), text)
            return []
        answer_id = payload.get("answer_id")
        if not answer_id:
            return []
        answer = self._answers.setdefault(
            answer_id, {"lines": [], "speech_s": 0.0, "questions_shown": [],
                       "person": payload.get("speaker")})
        answer["lines"].append(text)
        t_start, t_end = payload.get("t_start"), payload.get("t_end")
        if t_start is not None and t_end is not None:
            answer["speech_s"] += t_end - t_start
        questions_shown = payload.get("questions_shown")
        if questions_shown:
            answer["questions_shown"] = list(questions_shown)
        return []

    def _on_segment(self, payload: Mapping) -> Sequence[CoreEvent]:
        if self._phase == "sort":
            return self._on_echo_check(payload)
        return self._on_answer_closed(payload)

    def _on_echo_check(self, payload: Mapping) -> Sequence[CoreEvent]:
        fire = self._echo.maybe_check(payload.get("at", 0.0))
        if fire is None or self._client is None:
            return []
        user = _echo_user_text(fire["existing"], fire["text"], self._language)
        bullet, pair, outcome = call_echo(self._client, self._model_id, user,
                                          system=_echo_prompt(self._language))
        if outcome != "ok" or bullet is None:
            return []
        self._echo.note_emitted(bullet)
        return [_out(kind="echo", text=bullet, pair=pair, persons=fire["persons"])]

    def _on_answer_closed(self, payload: Mapping) -> Sequence[CoreEvent]:
        answer_id = payload.get("answer_id")
        answer = self._answers.pop(answer_id, None) if answer_id else None
        if answer is None:
            return []
        full_text = "\n".join(answer["lines"]).strip()
        if not is_real_answer(full_text, answer["speech_s"]) or self._client is None:
            return []
        questions = answer["questions_shown"]
        user = json.dumps({"questions_shown": questions, "transcript_so_far": full_text},
                          ensure_ascii=False)
        bullets, terms, outcome = call_notes(self._client, self._model_id, user,
                                             system=notes_final_prompt(self._language))
        if outcome != "ok" or not bullets:
            return []
        shown, paired = postprocess_notes(
            bullets, terms or [], questions,
            prev_bullets=self._prev_bullets.get(answer_id, ()),
            prev_terms=self._prev_terms.get(answer_id, ()))
        self._prev_bullets[answer_id] = shown
        self._prev_terms[answer_id] = paired
        return [_out(kind="bullet", bullets=shown, terms=paired,
                    answer_id=answer_id, person=answer["person"], final=True)]


def make_block() -> CaptureBulletsBlock:
    # The worker's failure markers (shared.agent), injected exactly as the
    # session host's former block list did.
    return CaptureBulletsBlock(failure_markers=FAILURE_MARKERS)
