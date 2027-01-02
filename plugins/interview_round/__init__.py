# CoThinker — plugins/interview_round: who asks and who answers at a table
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `interview-round` block: who asks and who answers, in either of the
rule of two's formats. Seats mode is the interview cue of the one-day format
(who asks and who answers at one table, turn start and end, passing a turn,
rewinding and resetting the round, the question deck and the start lock).
Recording mode is the long format's recorded interview: the group starts and
ends an interview, names it, and the utterances in between become that
interview's material (see `recording.py`); audio capture (surface + STT API)
is not part of this block.

Config (`mode` must be `"seats"` or `"recording"`). Seats mode: `ring_size`
(seats, default 5), `start_seat` (default 1; or `table` plus `positions`, see
`seats.spread_start_seats`), `laps`, `start_from_desk` (the start lock),
`roles` (rows with `short`, `given`, `object`, `seat_order`, `id`), `icons`
(object text -> icon id), `questions` (the parsed question file), `language`,
`phases` (the ordered phase ids; the interview is phase `"3"`), `leave_phase`
(the interview ends from this phase on, default `"5"`; phase `"4"` keeps it
running). Recording mode needs no further config.

Consumes (seats mode)
* `phase` (`{"to", "at"}`): `to == "3"` enters the interview (releases the start
  lock, shows the first round, opens the first turn; a step back into it from a
  later phase does not reopen it); `leave_phase` and later leave it; an earlier
  phase rewinds it into role finding.
* `action`: `seat:presence` (`{"seat", "connected"}`), `turn:control`
  (`{"op": "start" | "done" | "speak" | "pass" | "reset" | "rewind"}`, `speak`
  carries `seat`) and `questions:round` (`{"op": "pick" | "swipe", "question_id",
  "option_id"}`).
* `utterance` (`{"speaker", "text", "fragment"}`): speech of the table; a Done
  flushes what is still collecting into the closing answer.
* `block_output` with `intro_done` (the introduction ended: the ring freezes and
  the interview clock starts).

Consumes (recording mode)
* `action`: `start_interview` (`{"name"}`, name optional), `end_interview`
  (`{}`) and `name_interview` (`{"id", "name"}`).
* `utterance` (`{"speaker", "text", "fragment"}`): speech between a start and
  an end becomes that interview's material; outside an interview it is
  dropped.

Emits (seats mode) the view intents `turn`, `questions`, `start_lock`, `seats`
and `picked` (audience `room`), and `block_output` events: `{"turn": {"person",
"at"}}` when a turn starts (the holder) and when it ends (`"person": None`),
plus `answer_end`, `final`, `interview_clock`, `interview_ended` and
`pass_turn`, each with `"from": "interview-round"`.

Emits (recording mode) the view intent `status` (`{"interview:recording"}`,
audience `room`) and the `block_output` event `interview_ended`
(`{"id", "name", "segments"}`), with `"from": "interview-round"`.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

from .recording import Recording
from .seats import spread_start_seats
from .turns import TableConfig, Turns

__all__ = ["InterviewRoundPlugin", "make_plugin"]

BLOCK_ID = "interview-round"
INTERVIEW_PHASE = "3"
LEAVE_PHASE = "5"      # the first phase that gives the table a later step; "4" is only an overlay
DEFAULT_PHASES = ("0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9")
MODES = ("seats", "recording")
INTENT_KIND = {"turn": "status", "questions": "choice_list", "start_lock": "status",
               "seats": "status", "picked": "choice_list", "status": "status"}


def _int_or(value: object, default: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


class InterviewRoundPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._mode = "seats"
        self._turns: Optional[Turns] = None
        self._recording: Optional[Recording] = None
        self._phases: Sequence[str] = DEFAULT_PHASES
        self._leave_phase = LEAVE_PHASE
        self._last_index = -1

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        mode = config.get("mode", "seats")
        if mode not in MODES:
            raise ValueError(f"interview-round: unsupported mode {mode!r} (one of {MODES})")
        self._mode = mode
        if mode == "recording":
            self._recording = Recording(ctx.clock, self.id)
            return
        ring_size = _int_or(config.get("ring_size"), 5)
        start_seat = config.get("start_seat")
        table, positions = config.get("table"), config.get("positions")
        if start_seat is None and table is not None and isinstance(positions, Mapping):
            spread = spread_start_seats(list(positions) + ([table] if table not in positions else []),
                                        ring_size, positions)
            start_seat = spread[table]
        self._phases = tuple(config.get("phases") or DEFAULT_PHASES)
        self._leave_phase = str(config.get("leave_phase") or LEAVE_PHASE)
        cfg = TableConfig(
            ring_size=ring_size, start_seat=_int_or(start_seat, 1), laps=config.get("laps"),
            max_s=float(config.get("max_s") or 0.0),
            start_from_desk=bool(config.get("start_from_desk", False)),
            roles=list(config.get("roles") or []), icons=dict(config.get("icons") or {}),
            questions=config.get("questions"), language=config.get("language"))
        self._turns = Turns(cfg, ctx.clock, self.id)
        try:
            if ctx.state.read("start_lock.json").get("locked") is False:
                self._turns.start_locked = False   # a restart never re-locks a released table
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._mode == "recording":
            return self._dispatch(self._on_event_recording(ev))
        results = ()
        if ev.kind == "phase":
            results = self._on_phase(ev.payload)
        elif ev.kind == "action":
            results = self._on_action(ev.payload)
        elif ev.kind == "utterance":
            results = self._turns.utterance(ev.payload.get("speaker"), ev.payload.get("text"),
                                            bool(ev.payload.get("fragment")))
        elif ev.kind == "block_output" and "intro_done" in ev.payload:
            results = self._turns.intro_done()
        return self._dispatch(results)

    def _on_event_recording(self, ev: CoreEvent):
        if ev.kind == "action":
            return self._on_action_recording(ev.payload)
        if ev.kind == "utterance":
            return self._recording.utterance(ev.payload.get("speaker"), ev.payload.get("text"),
                                              bool(ev.payload.get("fragment")))
        return ()

    def _on_action_recording(self, ev: Mapping[str, object]):
        intent_id = ev.get("intent_id")
        inner = ev.get("payload") or {}
        if not isinstance(inner, Mapping):
            return ()
        if intent_id == "start_interview":
            return self._recording.start_interview(inner.get("name"))
        if intent_id == "end_interview":
            return self._recording.end_interview()
        if intent_id == "name_interview":
            return self._recording.name_interview(inner.get("id"), inner.get("name"))
        return ()

    def stop(self) -> None:
        pass

    # --- events ---------------------------------------------------------------
    def _on_phase(self, payload: Mapping[str, object]):
        to = payload.get("to")
        if to not in self._phases or INTERVIEW_PHASE not in self._phases:
            return ()
        index, interview = self._phases.index(to), self._phases.index(INTERVIEW_PHASE)
        previous, self._last_index = self._last_index, index
        if self._turns.ended:
            return ()   # an ended interview is never re-entered, rewound or left again by a cue move
        leave = self._phases.index(self._leave_phase) if self._leave_phase in self._phases else None
        if index == interview:
            # a step back into the cue never reopens an interview that moved on
            return self._turns.enter() if previous <= interview else ()
        if index > interview:
            # the cues between (a room overlay) leave the interview running
            return self._turns.leave() if leave is not None and index >= leave else ()
        return self._turns.rewind(True) if self._turns.in_cue else ()

    def _on_action(self, ev: Mapping[str, object]):
        intent_id = ev.get("intent_id")
        inner = ev.get("payload") or {}
        if not isinstance(inner, Mapping):
            return ()
        op = inner.get("op")
        if intent_id == "seat:presence":
            return self._turns.set_presence(inner.get("seat"), bool(inner.get("connected")))
        if intent_id == "turn:control":
            if op == "start":
                return self._turns.turn_start()
            if op == "done":
                return self._turns.turn_done()
            if op == "speak":
                return self._turns.turn_speak(inner.get("seat"))
            if op == "pass":
                results, result = self._turns.pass_turn()
                return list(results) + [("out", {"from": self.id, "pass_turn": result})]
            if op == "reset":
                return self._turns.reset()
            if op == "rewind":
                return self._turns.rewind(False)
        if intent_id == "questions:round":
            if op == "pick":
                return self._turns.pick(inner)
            if op == "swipe":
                return self._turns.swipe(inner.get("question_id"))
        return ()

    # --- results -> intents and events ---------------------------------------
    def _dispatch(self, results) -> Sequence[CoreEvent]:
        events = []
        for kind, payload in results:
            if kind in INTENT_KIND:
                self._ctx.emit(ViewIntent(id=kind, block=self.id, kind=INTENT_KIND[kind],
                                          audience="room", payload=payload))
            elif kind == "out":
                events.append(CoreEvent("block_output", payload))
            elif kind == "archive":
                self._ctx.state.write(payload["name"], payload["data"])
        return events


def make_plugin() -> InterviewRoundPlugin:
    return InterviewRoundPlugin()
