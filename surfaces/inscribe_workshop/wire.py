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
capture-bullets block (issue #65) is the first user -- its `bullet` kind.
Its `echo` kind has no row here: the contrast-pairs block keeps the sort
step's echo list and sends it inside its `sort:pairs` intent (rule `sort:`).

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


def _condense_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    """The one-day format's `condense` block (modes "discussion"/"feedback",
    `block:condense`): passes its artefact payload (`{"mode", "points"}`)
    straight through, unchanged."""
    return dict(intent.payload)


def _seat_status_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    return dict(intent.payload)


def _number(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _discussion_eval_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    """condense's discussion rows (`plugins/condense/discussion.py:row_to_payload`) as the
    phone's `discussion_eval`: the W-answers under the W-questions (cue 5)."""
    points = intent.payload.get("points") if isinstance(intent.payload, Mapping) else None
    if intent.id != "condense:discussion" or not isinstance(points, list):
        return None
    return {"rows": [dict(p) for p in points if isinstance(p, Mapping)], "busy": False}


def _poster_offer(intent: ViewIntent) -> Mapping | None:
    p = intent.payload
    return p if isinstance(p, Mapping) and isinstance(p.get("artefact"), str) and p["artefact"] else None


def _poster_version(p: Mapping) -> int:
    v = p.get("version")
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 1 else 1


def _poster_release_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    """The poster exists: the phone's own release state, which gates its poster slot
    (`table-state.js:posterReleaseKey`)."""
    p = _poster_offer(intent)
    if p is None:
        return None
    v = _poster_version(p)
    return {"state": "released", "mode": "auto", "version": v, "quote": None, "released_at": v}


def _poster_title_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    """The poster exists: this table is finished; the poster's title rides along."""
    p = _poster_offer(intent)
    if p is None:
        return None
    title = p.get("title") if isinstance(p.get("title"), str) else ""
    return {"title": title, "title_status": "ok" if title else "none"}


def _feedback_keywords_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    words = intent.payload.get("keywords") if isinstance(intent.payload, Mapping) else None
    if intent.id != "feedback-round:status" or not isinstance(words, list):
        return None
    return {"items": [w for w in words if isinstance(w, str)]}


def _talk_share_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    """The room's feedback talk time (`speaking-share`, keys `<nn>:P<k>`) for this table's
    seats; each phone picks its own seat (`table-state.js:talkShareForSeat`)."""
    p = intent.payload if isinstance(intent.payload, Mapping) else {}
    seconds = p.get("seconds")
    if intent.id != "talk:feedback" or not isinstance(seconds, Mapping):
        return None
    prefix = f"{wire._nn}:P"
    seats = {}
    for key, value in seconds.items():
        n = _number(value)
        if isinstance(key, str) and key.startswith(prefix) and key[len(prefix):].isdigit() \
                and n is not None:
            seats[key[len(prefix):]] = round(n, 1)
    avg = _number(p.get("average_seconds"))
    count = p.get("participants")
    return {"seats": seats, "average_seconds": round(avg, 1) if avg is not None else 0.0,
            "participants": count if isinstance(count, int) and not isinstance(count, bool) else 0}


def _terms_rule(intent: ViewIntent, wire: "TableWire") -> dict | None:
    """capture-terms' confirmed words, in the previous implementation's `terms` shape
    (`{terms: [{term, persons}]}`; the phone lists those named by two or more persons)."""
    if intent.id != "words-confirmed":
        return None
    rows = intent.payload.get("confirmed") or []
    return {"terms": [{"term": r["word"], "persons": list(r.get("persons") or [])}
                      for r in rows if isinstance(r, Mapping) and isinstance(r.get("word"), str)]}


# Append-only: later issues add their rules here. One rule per message type.
WIRE: list[WireRule] = [
    WireRule("phase:bar", "step", _step_rule),
    WireRule("phase:bar", "goodbye", _goodbye_rule),
    WireRule("queue:room", "speak_queue", _speak_queue_rule),
    WireRule("sort:", "sort", _sort_rule),
    WireRule("write-text:scene_state", "scene_state", _scene_state_rule),
    WireRule("seat:status", "seat_status", _seat_status_rule),
    WireRule("setting:hint", "setting_hint", _setting_hint_rule),
    WireRule("setting:check", "setting_check", _setting_check_rule),
    WireRule("condense:", "condense", _condense_rule),
    # interview-round: payload passthrough. Its `seats` and `start_lock` intents
    # get no rule: the surface owns those message types (SURFACE_TYPES). The
    # block's rotated start seat (the `start_seat` of its `seats` intent) is
    # therefore not forwarded to the phones yet; follow-up.
    WireRule("turn", "turn", lambda intent, wire: dict(intent.payload)),
    WireRule("questions", "questions", lambda intent, wire: dict(intent.payload)),
    WireRule("picked", "picked", lambda intent, wire: dict(intent.payload)),
    # issue #344: the W-answers (cue 5), the poster (cue 6) and the feedback round (cue 8).
    WireRule("condense:discussion", "discussion_eval", _discussion_eval_rule),
    WireRule("poster:", "release", _poster_release_rule),
    WireRule("poster:", "mic_off", _poster_title_rule),
    WireRule("feedback-round:status", "feedback_keywords", _feedback_keywords_rule),
    WireRule("talk:feedback", "feedback_talk_share", _talk_share_rule),
    # issue #383: the confirmed terms of the interview and discussion (capture-terms).
    WireRule("words-confirmed", "terms", _terms_rule),
]

# intro-round (issue #90): this block's own room-wide broadcasts -- straight
# passthrough, no per-table state, so they need no WireRule of their own.
# `role_finding_card`/`role_prompt` are NOT here: their audience is one
# seat's own phone, not every phone at the table. Each has its own prefix
# below (`SEAT_CARD_PREFIX`, `SEAT_PROMPT_PREFIX`); `Table.handle_intent` sends
# it to the one socket of that seat.
SEAT_CARD_PREFIX = "role_finding_card:"
SEAT_PROMPT_PREFIX = "role_prompt:"   # the seat's own detection prompt (say / detected / not recognised)
ROOM_BROADCAST_TYPES: dict[str, str] = {
    "vorstellen:room": "vorstellen",
    "vorstellen_points": "vorstellen_points",
    "role_names": "role_names",
}


def _bullet_rule(payload: Mapping) -> dict | None:
    """One closed interview answer's shown notes (issue #65), batched by
    `plugins/capture_bullets/__init__.py` into one `block_output` per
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


# Append-only, like WIRE above, but for a block's `block_output` payload
# (`{"from", "kind", ...}`, not a `ViewIntent`) -- later issues add their
# block's own rule here, one rule per (from, kind) pair. The third column
# is the WIRE message type sent to the phone, which need not match the
# block's own `kind` (a "bullet" block_output becomes a "bullets_live"
# wire message, the shape the client already renders).
BLOCK_OUTPUT: list[tuple[str, str, str, Callable[[Mapping], dict | None]]] = [
    ("capture-bullets", "bullet", "bullets_live", _bullet_rule),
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
        elif intent.id.startswith(SEAT_CARD_PREFIX):
            # the seat's own role card: the `card` the phone's role-finding panel reads
            return [("role_finding_card", dict(intent.payload))]
        elif intent.id.startswith(SEAT_PROMPT_PREFIX):
            return [("role_prompt", dict(intent.payload))]
        elif intent.id == "role_names":
            # the phone's headings show the bare role, as the original did: the
            # block's "Given · Role" label is cut to the part after the last " · "
            names = intent.payload.get("names") or {}
            bare = {seat: str(label).rsplit(" · ", 1)[-1] for seat, label in names.items()}
            return [("role_names", {**intent.payload, "names": bare})]
        elif intent.id in ROOM_BROADCAST_TYPES:
            # intro-round (issue #90): no per-table state to combine with --
            # every table's phones get the same payload, unchanged.
            return [(ROOM_BROADCAST_TYPES[intent.id], dict(intent.payload))]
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


# --- the desk (appended): operator and room overview ---------------------------------
# The desk's messages are built by the surface from the room's state; they reach
# desk sockets only, never a phone. Their bytes (field set, order, number formats,
# envelope) are pinned by `tests/golden/inscribe_workshop/`.
# `grid_fade` marks the transition at which the pages fade the grid (the layout's
# grid milestone); the phone starts its grid ride on that flag, never on a label.
ROOM_MODE_TRANSITIONS = {
    "welcome": {"label_key": "room.welcome", "colour": "#444444"},
    "time_travel": {"label_key": "room.timeTravel", "colour": "#4A3ABF", "grid_fade": True},
    "envision": {"label_key": "room.envision", "colour": "#8A2F4F"},
    "feedback": {"label_key": "room.backPresent", "colour": "#C98A3E"},
}
# The room look's keys, in the order the desk message lists them (every value unset).
DESK_ROOM_LOOK_KEYS = (
    "CHAIR_R_M", "MARKER_R_M", "QR_CM", "LIGHT_RADIUS_M", "LIGHT_BRIGHTNESS", "RING_ALPHA",
    "RING_WIDTH_PX", "CHAIR_MARK_WIDTH_CM", "CHAIR_MARK_HEIGHT_CM", "CHAIR_MARK_BRIGHTNESS",
    "CHAIR_MARK_FEATHER_CM", "SKY_BRIGHTNESS", "SKY_FULL_HEIGHT_M", "SKY_FADE_HEIGHT_M",
    "GRID_BRIGHTNESS", "GRID_LINE_WIDTH_PX", "GRID_PITCH_M", "TERM_FONT_FACTOR",
    "THEME_FONT_FACTOR", "TERM_GROWTH_FACTOR", "EDGE_PERSON_WIDTH_FACTOR",
    "EDGE_PERSON_OPACITY_FACTOR", "EDGE_THEME_WIDTH_FACTOR", "EDGE_THEME_OPACITY_FACTOR",
    "RING_MARGIN_FACTOR", "LABEL_GAP_FACTOR", "CLOUD_WIDTH_FACTOR", "PERSON_SYMBOL_FACTOR",
    "GRID_TRANSITION_ENABLED", "GRID_TRANSITION_DURATION_S", "GRID_TRANSITION_SPEED",
    "GRID_TRANSITION_DIRECTION_DEG", "GRID_TRANSITION_FADE_IN_S", "GRID_TRANSITION_FADE_OUT_S",
    "GRID_TRANSITION_BRIGHTNESS", "GRID_TRANSITION_EASING", "BIG_RING_A_M", "BIG_RING_B_M",
    "BIG_RING_BAND_WIDTH_M", "BIG_RING_FEATHER_M", "BIG_RING_BRIGHTNESS",
    "BIG_RING_INNER_FILL_FACTOR", "BIG_RING_INNER_FILL_FACTOR_Q8", "BIG_RING_FADE_IN_S",
    "POSTER_SIZE_FACTOR", "HINT_SIZE_FACTOR", "HINT_T_M", "GOODBYE_QR_START_S_M",
    "LEGEND_FRONT_S_M", "FEEDBACK_SPEAKER_DOT_PX", "FEEDBACK_SPEAKER_LINE_WIDTH_PX",
    "FEEDBACK_SPEAKER_LINE_OPACITY", "POSTER_TITLE_STROKE_EM", "SKY_COLOR",
    "BIG_RING_EDGE_COLOR", "BIG_RING_CORE_COLOR", "FB_SKY_BRIGHTNESS", "FB_SKY_FULL_HEIGHT_M",
    "FB_SKY_FADE_HEIGHT_M", "FB_SKY_COLOR", "FB_GRID_ON", "FB_GRID_BRIGHTNESS",
    "FB_LIGHT_FACTOR", "FB_LIGHT_BRIGHTNESS", "FB_LIGHT_RADIUS_M", "FB_RING_ALPHA",
    "FB_RING_WIDTH_PX", "FB_BIG_RING_BRIGHTNESS", "FB_BIG_RING_INNER_FILL_FACTOR",
)


def room_mode_live_payload(mode: Mapping) -> dict:
    """The room mode as broadcast live: the mode, then the room look (all unset here)."""
    return {**mode, "room_look": dict.fromkeys(DESK_ROOM_LOOK_KEYS)}


def _planned_cumulative_ms(cumulative: Sequence[float], index: int) -> float:
    if not cumulative:
        return 0.0
    return cumulative[min(max(index, 0), len(cumulative) - 1)] * 60_000.0


def drift_s(cue_index: int, anchor_ms: float | None, actual: Mapping[int, float],
            cumulative: Sequence[float], now_ms: float) -> float | None:
    """Seconds behind (+) or ahead (-) of the plan: the current cue's actual start
    minus the anchor minus its planned start, plus the live overrun inside the cue.
    None before the anchor exists."""
    if anchor_ms is None:
        return None
    start = actual.get(cue_index, anchor_ms)
    planned_start_ms = _planned_cumulative_ms(cumulative, cue_index - 1) if cue_index > 0 else 0.0
    cue_len_ms = _planned_cumulative_ms(cumulative, cue_index) - planned_start_ms
    overrun_ms = max(0.0, (now_ms - start) - cue_len_ms)
    return (start - anchor_ms - planned_start_ms + overrun_ms) / 1000.0


def projected_end_ms(cue_index: int, anchor_ms: float | None, actual: Mapping[int, float],
                     cumulative: Sequence[float], now_ms: float) -> float | None:
    """The plan's end (anchor plus the planned minutes) moved by the drift."""
    drift = drift_s(cue_index, anchor_ms, actual, cumulative, now_ms)
    if drift is None:
        return None
    total_ms = cumulative[-1] * 60_000.0 if cumulative else 0.0
    return anchor_ms + total_ms + drift * 1000.0


def ops_snapshot(connected: int, ring_size: int, recognized: int = 0) -> dict:
    """The operator's health indicators of one table with nothing recorded:
    every level idle, every threshold at its fixed value, only `people` live."""
    return {
        "audio_doubled": {"level": "n/a", "ratio": None, "green_max": 1.1, "red_min": 1.2},
        "speech_discarded": {"level": "n/a", "rate": None, "amber_min": 0.3, "red_min": 0.5},
        "stt_lag": {"level": "n/a", "median_s": None, "amber_s": 5.0, "red_s": 10.0},
        "turn_stuck": {"level": "green", "stuck_s": None, "seat": None, "red_s": 180.0},
        "turn_no_ack": {"level": "green", "stuck_s": None, "seat": None, "amber_s": 20.0},
        "reconnects": {"level": "green", "per_seat": {}, "amber_min": 3},
        "seat_conflict": {"level": "green", "seats": []},
        "tap_bursts": {"level": "green", "per_person": {}, "amber_min": 3},
        "voiceprint_short": {"level": "green", "short_clips": {}, "min_s": 5.0},
        "nonmic_pcm": {"level": "green", "count": 0, "amber_min": 100},
        "model_calls": {"level": "green", "module": None, "duration_s": None,
                        "outcome": None, "amber_s": 10.0},
        "people": {"connected": connected, "ring_size": ring_size, "recognized": recognized,
                   "empty": connected == 0},
        "discussion_filter": {"level": "n/a", "kept": None, "discarded": None,
                              "latency_ms": None},
        "loop_lag": {"level": "green", "lag_ms": None, "jobs": [], "ago_s": None},
    }


def desk_state_payload(*, manual: bool, pending: str | None, step: str | None,
                       phase_t0: float, interview_t0: float | None, block_s: float,
                       interview_max_s: float, room_started: bool, cue_index: int,
                       reset_at: float | None, anchor_ms: float | None,
                       actual_start_ms: Mapping[str, float], planned_minutes: Mapping,
                       drift_s: float | None, projected_end_ms: float | None,
                       probe_mode: bool, demo_active: bool, seat_qr_gate_open: bool,
                       room_look: Mapping, reading_s: float, vorstellen: Mapping | None,
                       ops: Mapping, mic_gate: Mapping, speaking_seat: int | None,
                       mic_live: bool, asker_without_phone: bool,
                       textfile_errors: Sequence[str], poster: Mapping) -> dict:
    """The desk's state of one table, the fields in the order the desk reads them."""
    return {
        "manual": manual, "pending": pending, "step": step, "phase_t0": phase_t0,
        "interview_t0": interview_t0, "block_s": block_s, "interview_max_s": interview_max_s,
        "room_started": room_started, "cue_index": cue_index, "reset_at": reset_at,
        "anchor_ms": anchor_ms, "actual_start_ms": dict(actual_start_ms),
        "planned_minutes": dict(planned_minutes), "drift_s": drift_s,
        "projected_end_ms": projected_end_ms, "probe_mode": probe_mode,
        "demo_active": demo_active, "seat_qr_gate_open": seat_qr_gate_open,
        "room_look": dict(room_look), "reading_s": reading_s, "vorstellen": vorstellen,
        "ops": dict(ops), "mic_gate": dict(mic_gate), "speaking_seat": speaking_seat,
        "mic_live": mic_live, "asker_without_phone": asker_without_phone,
        "textfile_errors": list(textfile_errors), "poster": dict(poster),
    }


def desk_result_payload(action: object, target: object, result: Mapping) -> dict:
    """The answer to one desk tap: the action and target echoed, then the result."""
    return {"action": action, "target": target, **result}


def _desk_payload(intent: ViewIntent, wire: "TableWire | None") -> dict | None:
    return dict(intent.payload)


# One rule per message type; the desk intents never match a phone's `WIRE`.
DESK_WIRE: list[WireRule] = [
    WireRule("desk:state", "desk_state", _desk_payload),
    WireRule("desk:result", "desk_control_result", _desk_payload),
]


def desk_messages(intent: ViewIntent) -> list[tuple[str, dict]]:
    """Ordered (type, payload) messages for one desk intent; [] if nothing."""
    out: list[tuple[str, dict]] = []
    for rule in DESK_WIRE:
        if intent.id.startswith(rule.prefix):
            payload = rule.to_payload(intent, None)
            if payload is not None:
                out.append((rule.type, payload))
    return out
