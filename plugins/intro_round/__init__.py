# CoThinker — plugins/intro_round: mic check, role finding, introduction round
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `intro-round` building block (issue #90): the first cues of the
one-day format -- role finding by seat (`roles.py`), the fixed seat-order
introduction round (`intro.py`), and its per-seat mic check (`mic_check.py`).
Ported from the previous one-day implementation's hub; golden files under
`tests/golden/intro_round/` pin the payloads this block reproduces.

Consumes `phase` CoreEvents (payload `{"to", ...}`): `"0b"` resets the
block to a fresh table (nothing bound yet); `"1"` emits this table's role
cards (`role_finding_card`, `role_names`, `role_prompt`) once, from the
config's role roster; `"1b"` starts the introduction round. Any other
phase while the round is still running ends it (`IntroRound.force_end`) --
the room moved on without every seat getting its turn.

Consumes `action` CoreEvents with `intent_id == "vorstellen:room"`:
`payload {"op": "speak" | "done"}` (by `person`, a phone's own tap) drives
`IntroRound.on_speak`/`on_done`; `payload {"op": "skip"}` is the desk's
"Next person"; `payload {"op": "force_end"}` is the same forced end a
phase change triggers, as its own explicit control.

Also consumes `action` with `intent_id == "desk:vorstellen_skip"` (the desk's
"Next person"), handled as `op: "skip"`; `desk:skip_roles` is ignored (role
finding keeps no running state to skip).

Consumes `utterance` CoreEvents (payload `{"speaker", "text"}`) while that
speaker holds the floor, to feed the mic check once their turn ends.

Emits the view intents `role_finding_card:<person>` (kind `status`,
audience `person:<person>`), `role_names` (kind `status`, audience
`room`), `role_prompt:<person>` (kind `status`, audience `person:<person>`,
payload `{"key": "roleDetected", "role": ...}` -- the voice-driven prompts
the previous implementation also sent under this event name,
`sayYourRole`/`roleNotRecognised`, belong to the fuzzy-match fallback
`roles.py`'s docstring explains is not ported here), `vorstellen_points`
(kind `status`, audience `room`), `vorstellen:room` (kind `queue`, audience
`room`, `IntroRound.payload()`) and `intro:desk` (kind `status`, audience
`operator`, the round's payload plus per-seat `stt`/`stt_tick`).

Emits `block_output {"intro": {"done", "order"}}` once the round ends
(naturally or forced) -- the interview clock starts from here -- and
`block_output {"intro_speaker": {"person", "at"}}` on every change of who
currently holds the floor (E.5.8's own future STT mic-holder stage reads
this).

Config (`[[plugins]] id = "intro-round"`): `persons` (the fixed seat order,
e.g. `["P1", "P2", "P3"]`), `per_person_s`, `blink_s`, `roles` (the role
roster, each entry carrying its own `seat_order`) and `icons` (object
string -> icon id).
"""
from __future__ import annotations

import re
import threading
from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

from . import mic_check as mic_check_mod
from . import roles as roles_mod
from .intro import DEFAULT_BLINK_S, DEFAULT_PER_PERSON_S, IntroRound, IntroRoundEnded, MicGranted, MicReleased

BLOCK_ID = "intro-round"
_SEAT_RE = re.compile(r"\AP(\d+)\Z")


def _seat_of(person: str) -> Optional[int]:
    m = _SEAT_RE.match(person)
    return int(m.group(1)) if m else None


class IntroRoundPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._agent = None
        self._persons: list = []
        self._per_person_s = DEFAULT_PER_PERSON_S
        self._blink_s = DEFAULT_BLINK_S
        self._roles: list = []
        self._icons: dict = {}
        self._round: Optional[IntroRound] = None
        self._texts: dict = {}
        self._word_counts: dict = {}
        self._ticks: dict = {}
        self._job_counter = 0
        self._lock = threading.Lock()

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._agent = ctx.agent
        self._persons = [str(p) for p in config.get("persons", [])]
        self._per_person_s = float(config.get("per_person_s", DEFAULT_PER_PERSON_S))
        self._blink_s = float(config.get("blink_s", DEFAULT_BLINK_S))
        self._roles = list(config.get("roles", []))
        self._icons = dict(config.get("icons", {}))
        self._round = None
        self._texts, self._word_counts, self._ticks = {}, {}, {}

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "phase":
            return self._on_phase(ev.payload)
        if ev.kind == "action":
            return self._on_action(ev.payload)
        if ev.kind == "utterance":
            self._on_utterance(ev.payload)
        return ()

    def stop(self) -> None:
        pass

    # --- phase -----------------------------------------------------------
    def _on_phase(self, payload: Mapping[str, object]) -> Sequence[CoreEvent]:
        to = payload.get("to")
        if to == "0b":
            self._reset()
            return ()
        if to == "1":
            self._enter_role_finding()
            return ()
        if to == "1b":
            self._enter_intro_round()
            return ()
        if self._round is not None and not self._round.finished:
            return self._call(self._round.force_end)
        return ()

    def _reset(self) -> None:
        self._round = None
        self._texts, self._word_counts, self._ticks = {}, {}, {}

    def _enter_role_finding(self) -> None:
        if not self._roles:
            return
        names: dict = {}
        for person in self._persons:
            seat = _seat_of(person)
            role = roles_mod.role_for_seat(self._roles, seat) if seat is not None else None
            if role is None:
                continue
            card = roles_mod.role_finding_card_payload(role, self._icons)
            names[person] = card["label"]
            self._ctx.emit(ViewIntent(id=f"role_finding_card:{person}", block=self.id, kind="status",
                                      audience=f"person:{person}", payload={"card": card}))
            self._ctx.emit(ViewIntent(id=f"role_prompt:{person}", block=self.id, kind="status",
                                      audience=f"person:{person}",
                                      payload={"key": "roleDetected", "role": card["label"]}))
        if names:
            self._ctx.emit(ViewIntent(id="role_names", block=self.id, kind="status", audience="room",
                                      payload={"names": names}))

    def _enter_intro_round(self) -> None:
        if not self._persons:
            return    # unconfigured table: no seats to introduce, same as timer with no items
        self._round = IntroRound(tuple(self._persons), self._ctx.clock, self._per_person_s, self._blink_s)
        self._texts, self._word_counts, self._ticks = {}, {}, {}
        if self._roles:
            self._ctx.emit(ViewIntent(id="vorstellen_points", block=self.id, kind="status",
                                      audience="room", payload=roles_mod.points_payload(self._roles, self._icons)))
        self._emit_round()
        self._emit_desk()

    # --- action ------------------------------------------------------------
    def _on_action(self, payload: Mapping[str, object]) -> Sequence[CoreEvent]:
        if self._round is None:
            return ()
        if payload.get("intent_id") == "desk:vorstellen_skip":
            return self._call(self._round.skip)     # the desk's "Next person"
        if payload.get("intent_id") != "vorstellen:room":
            return ()
        op = (payload.get("payload") or {}).get("op")
        person = payload.get("person")
        if op == "speak" and person:
            return self._call(self._round.on_speak, person)
        if op == "done" and person:
            return self._call(self._round.on_done, person)
        if op == "skip":
            return self._call(self._round.skip)
        if op == "force_end":
            return self._call(self._round.force_end)
        return ()

    def _call(self, fn, *args) -> Sequence[CoreEvent]:
        prev_speaking = self._round.speaking if self._round is not None else None
        effects = fn(*args)
        return self._apply(effects, prev_speaking)

    def _apply(self, effects, prev_speaking: Optional[str]) -> Sequence[CoreEvent]:
        if not effects:
            return ()
        out: list = []
        for e in effects:
            if isinstance(e, MicGranted):
                self._texts[e.person] = ""
            elif isinstance(e, MicReleased):
                text = self._texts.get(e.person, "").strip()
                if text:
                    self._fire_mic_check(e.person, text)
            elif isinstance(e, IntroRoundEnded):
                out.append(CoreEvent("block_output", {
                    "intro": {"done": True, "order": list(self._round.order)}}))
        self._emit_round()
        self._emit_desk()
        now_speaking = self._round.speaking if self._round is not None else None
        if now_speaking != prev_speaking:
            out.append(CoreEvent("block_output", {
                "intro_speaker": {"person": now_speaking, "at": self._ctx.clock()}}))
        return tuple(out)

    # --- utterance -----------------------------------------------------------
    def _on_utterance(self, payload: Mapping[str, object]) -> None:
        if self._round is None or payload.get("speaker") != self._round.speaking:
            return
        text = str(payload.get("text") or "")
        if not text:
            return
        speaker = self._round.speaking
        with self._lock:
            self._texts[speaker] = (self._texts.get(speaker, "") + " " + text).strip()
            self._word_counts[speaker] = self._word_counts.get(speaker, 0) + len(text.split())

    # --- mic check -----------------------------------------------------------
    def _fire_mic_check(self, person: str, text: str) -> None:
        if self._agent is None:
            return
        self._job_counter += 1
        job_id = f"mic-check-{person}-{self._job_counter}"
        self._agent.submit(job_id, mic_check_mod.build_prompt(text),
                           on_result=lambda result, duration: self._on_mic_check_result(person, result),
                           on_dropped=lambda: None)

    def _on_mic_check_result(self, person: str, result: Mapping[str, object]) -> None:
        tick = mic_check_mod.tick_for(mic_check_mod.parse_reply(result))
        if tick is None:
            return
        with self._lock:
            self._ticks[person] = tick
        self._emit_desk()

    # --- view intents -----------------------------------------------------------
    def _emit_round(self) -> None:
        if self._round is None:
            return
        self._ctx.emit(ViewIntent(id="vorstellen:room", block=self.id, kind="queue",
                                  audience="room", payload=self._round.payload()))

    def _desk_payload(self) -> Optional[dict]:
        if self._round is None:
            return None
        payload = dict(self._round.payload())
        seen = list(self._round.done)
        if self._round.speaking:
            seen.append(self._round.speaking)
        with self._lock:
            payload["stt"] = {p: (f"STT ok ({self._word_counts.get(p, 0)} words)"
                                  if self._word_counts.get(p, 0) > 0 else "no text") for p in seen}
            payload["stt_tick"] = {p: self._ticks.get(p, mic_check_mod.TICK_PENDING) for p in seen}
        return payload

    def _emit_desk(self) -> None:
        payload = self._desk_payload()
        if payload is None:
            return
        self._ctx.emit(ViewIntent(id="intro:desk", block=self.id, kind="status",
                                  audience="operator", payload=payload))


def make_plugin() -> IntroRoundPlugin:
    return IntroRoundPlugin()
