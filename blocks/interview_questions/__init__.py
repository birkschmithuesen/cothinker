# CoThinker — blocks/interview_questions: the own-question card (issue #101)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `interview_questions` block, own-question mode (ADR 0011: this
block is shared by both InScribe formats; the long format's question list
is a later card, out of scope here).

Offers a seat its own phrased interview question, refreshed as the turn's
transcript grows, during the interview cue. Consumes `phase` (tracks
whether the configured `cue` -- default `"3"` -- is current), `action`
(intent_id `"interview-questions:card"`, payload `{"op": "own", "cards":
[...]}` starts a round for `action.person`; a catalog pick, any other
`op`, is a no-op -- zero model calls) and `utterance` (every final while a
round is open, any speaker, accumulates into that round's transcript; each
new line may fire one rolling call through `own_question.own_question_card`,
rate-limited by `min_interval_s`). A round with no accumulated line yet
never calls the model (`own_question_card` is simply never reached). A
round unresolved `deadline_s` after the tap stays unresolved for good --
no question ever reaches the phone.

On a passing call, emits the view intent `interview-questions:question:
<person>` (kind `prompt`, audience `person:<bare_person>` -- the
seat-local id, stripped of any table qualifier a real tap's `person`
carries (see `_bare_person`) -- payload `{"question"}`) and the event
`block_output {"questions": {<person>: <question>}}`.

Config (`[[blocks]] id = "interview-questions"`): `cue` (phase id the
block is active under), `model`, `min_interval_s`, `deadline_s`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Sequence

from shared.blocks import BLOCK_API_VERSION, BlockContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

from .own_question import (
    DEFAULT_OWN_QUESTION_DEADLINE_S,
    DEFAULT_OWN_QUESTION_INTERVAL_S,
    DEFAULT_OWN_QUESTION_MODEL,
    own_question_card,
)

__all__ = ["InterviewQuestionsBlock", "make_block"]

DEFAULT_CUE = "3"


def _bare_person(pid: str) -> str:
    """The seat-local id (`"P1"`) out of a real table-qualified id
    (`"01:P1"`, `surfaces/inscribe_workshop/room.py`'s `speak_tap()`); a
    bare id with no table prefix (as used in this block's own fixtures)
    passes through unchanged. `shared/surface.py`'s audience grammar
    allows only one colon, so this is the id a `ViewIntent.audience` of
    `f"person:{...}"` must use, not the qualified id."""
    _, sep, bare = pid.partition(":")
    return bare if sep else pid


@dataclass
class _Round:
    person: str
    cards: List[str]
    started_at: float
    lines: List[str] = field(default_factory=list)
    last_call_t: float = 0.0
    resolved: bool = False


class InterviewQuestionsBlock:
    id = "interview-questions"
    api_version = BLOCK_API_VERSION
    mode = "own-question"

    def __init__(self) -> None:
        self._ctx: Optional[BlockContext] = None
        self._cue = DEFAULT_CUE
        self._model = DEFAULT_OWN_QUESTION_MODEL
        self._min_interval_s = DEFAULT_OWN_QUESTION_INTERVAL_S
        self._deadline_s = DEFAULT_OWN_QUESTION_DEADLINE_S
        self._active_cue = False
        self._rounds: Dict[str, _Round] = {}

    def start(self, ctx: BlockContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._cue = str(config.get("cue", DEFAULT_CUE))
        self._model = str(config.get("model", DEFAULT_OWN_QUESTION_MODEL))
        self._min_interval_s = float(config.get("min_interval_s", DEFAULT_OWN_QUESTION_INTERVAL_S))
        self._deadline_s = float(config.get("deadline_s", DEFAULT_OWN_QUESTION_DEADLINE_S))

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "phase":
            self._active_cue = str(ev.payload.get("to")) == self._cue
            return ()
        if ev.kind == "action":
            self._on_action(ev.payload)
            return ()
        if ev.kind == "utterance":
            return self._on_utterance(ev.payload)
        return ()

    def stop(self) -> None:
        pass

    def _on_action(self, payload: Mapping[str, object]) -> None:
        if not self._active_cue or payload.get("intent_id") != f"{self.id}:card":
            return
        op_payload = payload.get("payload") or {}
        if op_payload.get("op") != "own":
            return                            # a catalog pick: zero model calls
        person = str(payload.get("person") or "")
        if not person:
            return
        self._rounds[person] = _Round(person=person, cards=list(op_payload.get("cards", ())),
                                      started_at=self._ctx.clock())

    def _on_utterance(self, payload: Mapping[str, object]) -> Sequence[CoreEvent]:
        text = str(payload.get("text") or "").strip()
        out: List[CoreEvent] = []
        for round_ in list(self._rounds.values()):
            if round_.resolved:
                continue
            if text:
                round_.lines.append(text)
            now = self._ctx.clock()
            if now - round_.started_at > self._deadline_s:
                round_.resolved = True         # unresolved past the deadline, for good
                continue
            event = self._maybe_fire(round_, now)
            if event is not None:
                out.append(event)
        return tuple(out)

    def _maybe_fire(self, round_: _Round, now: float) -> Optional[CoreEvent]:
        if not round_.lines:
            return None                        # no turn yet: zero model calls
        if now - round_.last_call_t < self._min_interval_s:
            return None
        round_.last_call_t = now
        transcript = "\n".join(round_.lines)
        question = own_question_card(self._ctx.llm, self._model, transcript, round_.cards)
        if not question:
            return None
        round_.resolved = True
        bare_person = _bare_person(round_.person)
        self._ctx.emit(ViewIntent(
            id=f"{self.id}:question:{round_.person}", block=self.id, kind="prompt",
            audience=f"person:{bare_person}", payload={"question": question}))
        return CoreEvent("block_output", {"questions": {round_.person: question}})


def make_block() -> InterviewQuestionsBlock:
    return InterviewQuestionsBlock()
