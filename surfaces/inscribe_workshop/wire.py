# CoThinker — surfaces/inscribe_workshop: wire map from block intents to phone messages
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The wire map of the InScribe Workshop surface: the message envelope, the
rule tables that tie phase ids to the phone's step, and `TableWire`, the
per-table state that turns `phase:bar` and `queue:room` intents into messages.

`BLOCK_OUTPUT` is the analogous, stateless map for a block's own
`block_output` events (not a `ViewIntent`): the one-day table format's
capture-bullets block (issue #65) is the first user -- its `bullet` and
`echo` kinds.

Pure: no sockets, no clock, no files. Phase ids come from the template (the
`TableWire` constructor gets them); only the rule tables below name ids. The
bytes of every message are pinned by the golden files under
`tests/fixtures/inscribe_workshop/golden/`."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable, Mapping, Sequence

from shared.surface import ViewIntent

FEEDBACK_MODE = "live"
GOODBYE_PHASE = "9"
ROLE_FINDING_PHASE = "1"
# Phases that keep the role-finding step; backing out of the first one before
# `ROLE_FINDING_PHASE` ends it.
ROLE_FINDING_PHASES = ("1", "1b")
# From this phase on the table is past role finding; from `FEEDBACK_RESTORE_PHASE`
# on a restored table is in the feedback step.
PAST_ROLE_FINDING_PHASE = "2"
FEEDBACK_RESTORE_PHASE = "8"

# Step set when a phase is entered going forward ("3" ends role finding).
STEP_ON_ENTER: dict[str, str | None] = {
    "1": "role_finding", "3": None, "5": "sort", "6": "prologue", "8": "feedback",
}
# Step set when a phase is entered going back; other targets keep the step.
STEP_ON_BACK: dict[str, str] = {
    "5": "sort", "6": "prologue", "7": "prologue", "8": "feedback", "9": "feedback",
}
# Moving forward into one of these phases releases the start lock, before the
# step change. A move that crosses one of them releases it too (the previous
# implementation released it on the Go that entered the phase; a batched move
# stands for those Gos). Moving back never touches the lock.
START_LOCK_RELEASE = ("3", "5", "6", "8")

ROOM_MODE_WORK = {"mode": "work", "label_key": None, "colour": None}
TABLE_QUEUE_EMPTY = {"speaking": None, "queue": []}
# Types the surface builds from its own state, not from an intent.
SURFACE_TYPES = ("view_state", "seats", "start_lock", "room_mode")


def envelope(typ: str, payload: Mapping, seq: int, t_emit_ms: float,
             cause: str | None = None, t_audio_end: float | None = None) -> str:
    """One message as the JSON line the phone receives."""
    return json.dumps({"type": typ, **payload, "seq": seq, "t_emit": round(t_emit_ms, 1),
                       "cause": cause, "t_audio_end": t_audio_end}, ensure_ascii=False)


def step_payload(step: str | None) -> dict:
    payload: dict = {"step": step}
    if step == "feedback":
        payload["feedback_mode"] = FEEDBACK_MODE
    return payload


def _bare(pid: str, nn: str) -> str:
    table, sep, person = pid.partition(":")
    return person if sep and table == nn else pid


def room_queue_payload(block_payload: Mapping, nn: str,
                       role_of: Callable[[str], str | None]) -> dict:
    """The room speak queue as table `nn`'s phones see it: own-table entries
    bare (`P2`), other tables' qualified (`02:P1`)."""
    speaking = block_payload.get("speaking")
    waiting = block_payload.get("waiting") or []
    identity = None
    if speaking:
        pid = speaking["pid"]
        table, _, person = pid.partition(":")
        identity = {"name": speaking.get("name") or person, "role": role_of(pid),
                    "table": table}
    return {"speaking": _bare(speaking["pid"], nn) if speaking else None,
            "queue": [_bare(w["pid"], nn) for w in waiting],
            "scope": "room", "speaking_from": identity}


@dataclass(frozen=True)
class WireRule:
    prefix: str
    type: str
    to_payload: Callable[[ViewIntent, "TableWire"], dict | None]


def _step_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    return step_payload(wire.step) if wire._step_changed else None


def _goodbye_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    return wire.goodbye_payload() if wire._phase_changed else None


def _speak_queue_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    if wire.step != "feedback":
        return None
    payload = wire.speak_queue_snapshot()
    return None if payload == wire._last_speak_queue else payload


def _sort_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    """The contrast-pairs block's `sort:*` intent (issue #96), straight
    through to the phone while the table is in the sort step. Rendering
    the wall's own `graph:*` intent is a different surface, not wired here."""
    if wire.step != "sort":
        return None
    return dict(intent.payload)


def _scene_state_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    return dict(intent.payload)
def _setting_hint_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    return dict(intent.payload) if intent.id == "setting:hint" else None


def _setting_check_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    if intent.id != "setting:check":
        return None
    payload = dict(intent.payload)
    payload.pop("type", None)         # the rule's own `type` field supplies this
    return payload


# Append-only: later issues add their rules here. One rule per message type.
WIRE: list[WireRule] = [
    WireRule("phase:bar", "step", _step_rule),
    WireRule("phase:bar", "goodbye", _goodbye_rule),
    WireRule("queue:room", "speak_queue", _speak_queue_rule),
    WireRule("sort:", "sort", _sort_rule),
    WireRule("write-text:scene_state", "scene_state", _scene_state_rule),
    WireRule("setting:hint", "setting_hint", _setting_hint_rule),
    WireRule("setting:check", "setting_check", _setting_check_rule),
]


def _bullet_rule(payload: Mapping) -> dict | None:
    """One closed interview answer's shown notes (issue #65), batched by
    `blocks/capture_bullets/__init__.py` into one `block_output` per
    answer -- the same `{bullets, terms}` array shape the phone's own
    `"bullets_live"` handler (`table-state.js`) already reads for the
    meeting-mode block, so no client change was needed, only this rule's
    output shape. `answer_id` is this format's own key, absent from a
    meeting-mode "bullet" (which carries `section`/`topic_id`/`turn`
    instead) -- that shape is not this surface's and is left for `None`
    here, same as an unknown prefix above."""
    if "answer_id" not in payload:
        return None
    return {"answer_id": payload.get("answer_id"), "person": payload.get("person"),
            "bullets": list(payload.get("bullets") or []),
            "terms": list(payload.get("terms") or []),
            "final": bool(payload.get("final", True))}


def _echo_rule(payload: Mapping) -> dict | None:
    """One accepted addition of the sort step's rolling echo (issue #65).
    Left as a standalone "echo" wire message for now -- the phone client
    has no handler for it (confirmed harmless/dead: `applyEvent`'s
    `default` case drops it). Which channel echo should actually ride on
    for this surface is a separate, still-open question for a follow-up
    card, not this one's to solve."""
    return {"text": payload.get("text"), "pair": payload.get("pair"),
            "persons": list(payload.get("persons") or [])}


# Append-only, like WIRE above, but for a block's `block_output` payload
# (`{"from", "kind", ...}`, not a `ViewIntent`) -- later issues add their
# block's own rule here, one rule per (from, kind) pair. The third column
# is the WIRE message type sent to the phone, which need not match the
# block's own `kind` (a "bullet" block_output becomes a "bullets_live"
# wire message, the shape the client already renders).
BLOCK_OUTPUT: list[tuple[str, str, str, Callable[[Mapping], dict | None]]] = [
    ("capture-bullets", "bullet", "bullets_live", _bullet_rule),
    ("capture-bullets", "echo", "echo", _echo_rule),
]


def block_output_message(payload: Mapping) -> tuple[str, dict] | None:
    """One phone message for one `block_output` payload, or `None` for a
    `block_output` this surface does not render (another block's, or a kind
    the owning block above does not map here)."""
    for from_id, kind, wire_type, to_payload in BLOCK_OUTPUT:
        if payload.get("from") == from_id and payload.get("kind") == kind:
            out = to_payload(payload)
            return None if out is None else (wire_type, out)
    return None


class TableWire:
    """Phase and speak-queue state of one table, and the messages it implies."""

    def __init__(self, nn: str, phase_ids: Sequence[str], *, start_from_desk: bool,
                 role_of: Callable[[str], str | None] = lambda pid: None) -> None:
        self._nn = nn
        self._ids = list(phase_ids)
        self._start_from_desk = start_from_desk
        self._role_of = role_of
        self._index: int | None = None
        self._step: str | None = None
        self._past_role_finding = False
        self._start_locked = False
        self._block_payload: Mapping | None = None
        self._last_speak_queue: dict | None = None
        # What the intent being handled changed; read by the rules.
        self._phase_changed = False
        self._step_changed = False
        self._backward = False

    # --- state -------------------------------------------------------------
    @property
    def step(self) -> str | None:
        return self._step

    @property
    def past_role_finding(self) -> bool:
        return self._past_role_finding

    @property
    def start_locked(self) -> bool:
        return self._start_locked

    @property
    def phase_id(self) -> str | None:
        return None if self._index is None else self._ids[self._index]

    def _at(self, phase: str) -> int:
        return self._ids.index(phase)

    def _set_step(self, step: str | None) -> None:
        if step == self._step:
            return
        if self._step == "role_finding":
            self._past_role_finding = True
        self._step = step
        self._step_changed = True

    def restore(self, phase_id: str) -> None:
        """Silent: the first `phase:bar` after start only tells where we are."""
        index = self._at(phase_id)
        self._index = index
        if index >= self._at(FEEDBACK_RESTORE_PHASE):
            self._step, self._past_role_finding = "feedback", True
        elif index >= self._at(PAST_ROLE_FINDING_PHASE):
            self._past_role_finding = True
        elif phase_id in ROLE_FINDING_PHASES:
            self._step = "role_finding"
        self._start_locked = self._start_from_desk and index < self._at("3")

    # --- messages ----------------------------------------------------------
    def speak_queue_snapshot(self) -> dict:
        if self._step != "feedback":
            return dict(TABLE_QUEUE_EMPTY)
        return room_queue_payload(self._block_payload or {}, self._nn, self._role_of)

    def note_speak_queue_sent(self, payload: dict) -> None:
        self._last_speak_queue = payload

    def start_lock_payload(self) -> dict:
        return {"locked": self._start_locked}

    def goodbye_payload(self) -> dict:
        index = self._index if self._index is not None else 0
        return {"active": index >= self._at(GOODBYE_PHASE)}

    def room_mode_payload(self) -> dict:
        return dict(ROOM_MODE_WORK)

    def on_intent(self, intent: ViewIntent) -> list[tuple[str, dict]]:
        """Ordered (type, payload) messages for one intent; [] if nothing."""
        if intent.id == "phase:bar":
            return self._on_phase_bar(intent)
        if intent.id == "queue:room":
            self._block_payload = intent.payload
        elif not any(intent.id.startswith(rule.prefix) for rule in WIRE):
            return []
        return self._run_rules(intent, [])

    def _run_rules(self, intent: ViewIntent, out: list[tuple[str, dict]]
                   ) -> list[tuple[str, dict]]:
        rules = WIRE
        if self._backward:
            # Going back, the previous implementation sends goodbye before the step
            # change; going forward the entry action (lock, step) comes first.
            rules = ([r for r in WIRE if r.type == "goodbye"]
                     + [r for r in WIRE if r.type != "goodbye"])
        for rule in rules:
            if not intent.id.startswith(rule.prefix):
                continue
            payload = rule.to_payload(intent, self)
            if payload is None:
                continue
            out.append((rule.type, payload))
            if rule.type == "step":     # every step change re-sends the queue
                out.append(("speak_queue", self.speak_queue_snapshot()))
        for typ, payload in out:
            if typ == "speak_queue":
                self.note_speak_queue_sent(payload)
        return out

    def _on_phase_bar(self, intent: ViewIntent) -> list[tuple[str, dict]]:
        current = intent.payload.get("current")
        if current not in self._ids:
            return []
        if self._index is None:
            self.restore(current)
            return []
        new, old = self._at(current), self._index
        self._phase_changed = new != old
        self._step_changed = False
        self._backward = new < old
        if not self._phase_changed:
            return []
        self._index = new
        out: list[tuple[str, dict]] = []
        if new > old:
            if self._start_locked and any(
                    self._at(p) in range(old + 1, new + 1) for p in START_LOCK_RELEASE):
                self._start_locked = False
                out.append(("start_lock", self.start_lock_payload()))
            if current in STEP_ON_ENTER:
                target = STEP_ON_ENTER[current]
                if current != ROLE_FINDING_PHASE or not self._past_role_finding:
                    self._set_step(target)
        elif new < self._at(ROLE_FINDING_PHASE) and self._step == "role_finding":
            self._set_step(None)
        elif current in STEP_ON_BACK:
            self._set_step(STEP_ON_BACK[current])
        return self._run_rules(intent, out)
