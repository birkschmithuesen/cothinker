# CoThinker — surfaces/inscribe_workshop: the operator desk and the room overview desk
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The operator's controls on the room.

A desk is a table socket whose hello says `client: "desk"`; it speaks
`desk_control` and hears `desk_state`, `desk_control_result` and every message
the table sends. The overview desk is one such socket per table.

Every tap is a `UserAction`. A move of the cue goes through `Room.act` on the
phase bar, so every runtime moves, the phase engine records the move with its
cause (`operator`, `operator:jump`, ...) and `Room.undo` or a back reverses it.
Nothing here keeps a cue pointer: the cue is the last row of the phase history.
Actions that are not a cue move (next step, skip, pass turn, evaluate now) never
change the phase: they reach the block that does the work (`intro-round`,
`interview-round`, `condense`) as an action with a `desk:` intent id on the
table's runtime. Where no such block runs in the current phase, nothing happens.
The room mode, the Q0 start and the reset are rows of the room's desk log.

Credential: as in the previous implementation, a desk page and a desk socket
are reached with the table's token, and the socket declares its role in its
hello. A separate desk credential is a follow-up."""
from __future__ import annotations

from typing import Callable, Mapping, Sequence

from shared.surface import UserAction, ViewIntent
from surfaces.inscribe_workshop.room import (INTERVIEW_REPLAY, REPLAY_TYPES, Connection, Room,
                                            Table)
from surfaces.inscribe_workshop.seats import ALLOWED
from surfaces.inscribe_workshop.wire import (DESK_ROOM_LOOK_KEYS, ROOM_MODE_TRANSITIONS,
                                             desk_messages, desk_result_payload,
                                             desk_state_payload, drift_s, ops_snapshot,
                                             projected_end_ms, room_mode_live_payload)

OPERATOR = "operator"
INTRO_PHASE = "1b"            # the introductions round: vorstellen_skip only here
TIME_TRAVEL_FROM = "1b"       # a forced next step here raises the time-travel transition
FIRST_STEP_PHASE = "0b"       # from this cue on the room is started and the seat QR open
DESK_JUMP_PHASES = {"interview_start": "3", "interview_turn": "3", "sort": "5",
                    "prologue": "6", "feedback": "8", "release": "9"}
INTRO_BLOCK, INTERVIEW_BLOCK, CONDENSE_BLOCK = "intro-round", "interview-round", "condense"
STEP_TARGETS = ("sort", "prologue", "feedback")
DERIVED_OK = ("open_seat_qr_gate", "close_seat_qr_gate", "start_wall", "room_start")
# These move the cue: every table's desk hears the new state.
CUE_ACTIONS = ("cue_advance", "cue_q0_start", "cue_back", "cue_reset", "jump")
QUEUE_INTENT = "queue:room"
TIMER_INTENT = "timer:current"


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_bool_or_none(value: object) -> bool:
    return value is None or isinstance(value, bool)


class Desk:
    def __init__(self, room: Room, *, manual_phases: bool = False, block_s: float = 1200.0,
                 interview_max_s: float = 1080.0, reading_s: float = 180.0) -> None:
        self.room = room
        self.manual_phases = manual_phases
        self.block_s = block_s
        self.interview_max_s = interview_max_s
        self.reading_s = reading_s
        self._handlers: dict[str, Callable[[str, Mapping, str | None], dict]] = {
            "cue_advance": self._cue_advance, "cue_q0_start": self._cue_q0_start,
            "cue_back": self._cue_back, "cue_reset": self._cue_reset, "jump": self._jump,
            "next_step": self._next_step, "skip_roles": self._skip_roles,
            "vorstellen_skip": self._vorstellen_skip, "pass_turn": self._pass_turn,
            "evaluate_now": self._evaluate_now, "room_transition": self._room_transition,
            "room_mode_end": self._room_work, "room_go": self._room_work,
            "room_enter_step": self._room_enter_step, "undo": self._undo,
            **{name: self._derived for name in DERIVED_OK},
        }
        room.desk = self

    # --- state ---------------------------------------------------------------
    def _ids(self) -> list[str]:
        return [p.id for p in self.room.template.phases]

    def _cue_index(self) -> int:
        return self._ids().index(self.room.current_phase())

    def _cue_clock(self) -> tuple[float | None, dict[int, float]]:
        """The anchor (when the room first left the opening cue) and the actual
        start of every cue reached, in ms, derived from the phase history and the
        Q0 marks since the last reset."""
        ids = self._ids()
        rows = self.room.desk_rows()
        last_reset = max((i for i, r in enumerate(rows) if r["kind"] == "reset"), default=-1)
        marks = [r for r in rows[last_reset + 1:] if r["kind"] == "q0_start"]
        start = rows[last_reset]["after"] if last_reset >= 0 else 0
        history = self.room.room_runtime.phases.history()
        anchor: float | None = None
        actual: dict[int, float] = {}

        def q0(row: Mapping) -> None:
            nonlocal anchor
            at_ms = row["at"] * 1000.0
            if anchor is None:
                anchor = at_ms
            actual.setdefault(0, at_ms)

        for j in range(start, len(history)):
            while marks and marks[0]["after"] <= j:
                q0(marks.pop(0))
            change = history[j]
            old, new = ids.index(change.from_id), ids.index(change.to_id)
            if new > old and new not in actual:
                at_ms = change.at * 1000.0
                actual[new] = at_ms
                if anchor is None and old == 0:
                    anchor = at_ms
        for row in marks:
            q0(row)
        return anchor, actual

    def _planned_minutes(self) -> list:
        for intent in self.room.room_runtime.intents.current():
            if intent.id == TIMER_INTENT:
                plan = intent.payload.get("planned_cumulative_min") or []
                return [int(m) if float(m).is_integer() else m for m in plan]
        return []

    def _holder(self) -> str | None:
        """The person on the room speak queue's floor, if any."""
        for intent in self.room.room_runtime.intents.current():
            if intent.id == QUEUE_INTENT:
                speaking = intent.payload.get("speaking")
                return speaking["pid"] if speaking else None
        return None

    def state(self, nn: str) -> dict:
        """The `desk_state` payload of table `nn`'s desk."""
        room, table = self.room, self.room.table(nn)
        ids = self._ids()
        cue_index = ids.index(room.current_phase())
        started = FIRST_STEP_PHASE in ids and cue_index >= ids.index(FIRST_STEP_PHASE)
        anchor, actual = self._cue_clock()
        cumulative = self._planned_minutes()
        now_ms = room.wall_ms()
        resets = [r for r in room.desk_rows() if r["kind"] == "reset"]
        step = table.step()
        connected = table.seats_payload()["connected"]
        blocked = [s for s in connected if table.seats.gate.status(s) != ALLOWED]
        holder = self._holder()
        seat = None
        if step == "feedback" and holder and holder.startswith(f"{nn}:P"):
            seat = int(holder[len(nn) + 2:])
        turn = table._replay.get("turn") or {}
        person = str(turn.get("person", ""))
        if step is None and turn.get("state") == "answering" and person[:1] == "P" \
                and person[1:].isdigit():
            seat = int(person[1:])
        live = table._replay.get("vorstellen_live")
        vorstellen = None
        if live:
            vorstellen = dict(live)
            seen = list(live.get("done") or []) + ([live["speaking"]] if live.get("speaking") else [])
            vorstellen["stt"] = {p: (f"STT ok ({table.intro_words[p]} words)"
                                     if table.intro_words.get(p, 0) > 0 else "no text") for p in seen}
            vorstellen["stt_tick"] = {p: "·" for p in seen}
        poster_title = table._replay.get("mic_off")
        poster = ({"status": "ok", "title": poster_title.get("title"), "title_notes": []}
                  if poster_title else {"status": None, "title": None, "title_notes": []})
        return desk_state_payload(
            manual=self.manual_phases, pending=None, step=step,
            phase_t0=round(table.phase_t0_ms, 1), interview_t0=table.interview_t0_ms, block_s=self.block_s,
            interview_max_s=self.interview_max_s, room_started=started, cue_index=cue_index,
            reset_at=resets[-1]["at"] * 1000.0 if resets else None, anchor_ms=anchor,
            actual_start_ms={str(k): v for k, v in actual.items()},
            planned_minutes={str(i): m for i, m in enumerate(cumulative)},
            drift_s=drift_s(cue_index, anchor, actual, cumulative, now_ms),
            projected_end_ms=projected_end_ms(cue_index, anchor, actual, cumulative, now_ms),
            probe_mode=False, demo_active=False, seat_qr_gate_open=started,
            room_look=dict.fromkeys(DESK_ROOM_LOOK_KEYS), reading_s=self.reading_s,
            vorstellen=vorstellen, ops=ops_snapshot(len(connected), table.seats.ring_size),
            mic_gate={"ok": not blocked, "blocked": blocked, "override": False},
            speaking_seat=seat, mic_live=False, asker_without_phone=False,
            textfile_errors=[], poster=poster)

    # --- sockets -------------------------------------------------------------
    def attach(self, nn: str, conn: Connection) -> None:
        """Register `conn` as a desk socket of table `nn`; sends nothing."""
        table = self.room.table(nn)
        table.connect(conn)
        with table._lock:
            if conn not in table.desk_conns:
                table.desk_conns.append(conn)

    def on_hello(self, table: Table, conn: Connection, msg: Mapping) -> None:
        """A desk's hello: what a phone's hello gets, then the desk state and the seats."""
        with table._lock:               # one hello is one uninterrupted run of seq numbers
            if conn not in table.desk_conns:
                table.desk_conns.append(conn)
            snapshot = table.wire.speak_queue_snapshot()
            table.emit_to(conn, "speak_queue", snapshot)
            table.wire.note_speak_queue_sent(snapshot)
            table.emit_to(conn, "room_mode", self.room.room_mode())
            table.emit_to(conn, "goodbye", table.wire.goodbye_payload())
            table.emit_to(conn, "start_lock", table.wire.start_lock_payload())
            self.send_state(table.nn, conn)
            table.emit_to(conn, "seats", table.seats_payload())
            for typ in REPLAY_TYPES + INTERVIEW_REPLAY:
                if typ in table._replay:
                    table.emit_to(conn, typ, table._replay[typ])

    def send_state(self, nn: str, conn: Connection) -> None:
        intent = ViewIntent(id="desk:state", block="desk", kind="status", audience="operator",
                            payload=self.state(nn))
        for typ, body in desk_messages(intent):
            self.room.table(nn).emit_to(conn, typ, body)

    def send_states(self, tables: Sequence[Table] | None = None) -> None:
        """The desk state to every desk socket of `tables` (default: all)."""
        for table in list(self.room.tables.values()) if tables is None else tables:
            for conn in list(table.desk_conns):
                try:
                    self.send_state(table.nn, conn)
                except Exception as e:  # noqa: BLE001 -- a broken desk never stops the room
                    self.room.log(f"desk: state failed: {type(e).__name__}")

    def on_control(self, table: Table, conn: Connection, msg: Mapping) -> None:
        """One `desk_control` message: refuse a socket that is no desk, else apply it,
        tell the desks the new state, and answer with a `desk_control_result`."""
        if conn not in table.desk_conns:
            self.room.log(f"table {table.nn}: desk_control refused: socket is not a desk client")
            table.emit_to(conn, "desk_control_result", {"ok": False, "error": "not_desk"})
            return
        with self.room._op_lock:
            result = self.apply(msg, table.nn)
            if msg.get("action") in CUE_ACTIONS and (
                    result.get("ok") or result.get("error") == "cue_mismatch"):
                self.send_states()
            elif msg.get("action") == "vorstellen_skip" and result.get("ok"):
                self.send_states([table])
        table.emit_to(conn, "desk_control_result",
                      desk_result_payload(msg.get("action"), msg.get("target"), result))

    # --- actions -------------------------------------------------------------
    def apply(self, msg: Mapping, nn: str | None = None) -> dict:
        """Run one `desk_control` message on table `nn` (default: the first); the
        result a `desk_control_result` carries. Refusals are results (`ok` false,
        an `error`), never exceptions."""
        action = msg.get("action")
        raw_cid = msg.get("id")
        cid = raw_cid if isinstance(raw_cid, str) else None
        nn = nn if nn is not None else next(iter(self.room.tables))
        with self.room._op_lock:
            handler = self._handlers.get(action) if isinstance(action, str) else None
            if handler is None:
                result = {"ok": False, "error": "bad_action"}
            else:
                try:
                    result = handler(nn, msg, cid)
                except Exception as e:  # noqa: BLE001 -- a desk tap never stops the room
                    self.room.log(f"desk: action failed: {type(e).__name__}")
                    result = {"ok": False, "error": "failed"}
            self.room.log(f"desk: action={action if isinstance(action, str) else '?'} "
                          f"ok={result.get('ok')}")
            return result

    def _tap(self, person: str, **payload) -> bool:
        """One phase-bar tap as a user action on the room."""
        return self.room.act(UserAction("phase:bar", "tap", person, payload, self.room.clock()))

    def _to_table(self, nn: str, intent_id: str, payload: Mapping, cid: str | None) -> None:
        self.room.act_table(nn, UserAction(intent_id, "tap", OPERATOR, dict(payload),
                                           self.room.clock()), cause=cid)

    def _delivered(self, nn: str, block_id: str) -> bool:
        """The current phase runs `block_id` and the table's runtime holds it."""
        phase = next(p for p in self.room.template.phases if p.id == self.room.current_phase())
        return block_id in phase.blocks and self.room.table(nn).runtime.get(block_id) is not None

    def _set_room_mode(self, mode: str, target: str | None, cause: str) -> None:
        """Set the room mode and tell every table's sockets, changed or not."""
        look = ROOM_MODE_TRANSITIONS.get(target) or {}
        self.room.set_room_mode(mode, look.get("label_key"), look.get("colour"), cause,
                                grid_fade=bool(look.get("grid_fade")))
        payload = room_mode_live_payload(self.room.room_mode())
        for table in self.room.tables.values():
            table.emit("room_mode", payload)

    def _cue_advance(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        expected = msg.get("expected")
        if expected is not None and not _is_int(expected):
            return {"ok": False, "error": "bad_expected"}
        ids, index = self._ids(), self._cue_index()
        if expected is not None and expected != index:
            return {"ok": False, "error": "cue_mismatch"}
        if index < len(ids) - 1:
            self._tap(OPERATOR, to=ids[index + 1])
        return {"ok": True}

    def _cue_q0_start(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        anchor, _ = self._cue_clock()
        if self._cue_index() != 0 or anchor is not None:
            return {"ok": False, "error": "cue_mismatch"}
        self.room.write_desk_row("q0_start", f"{OPERATOR}:q0_start")
        return {"ok": True}

    def _cue_back(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        """Validates step_target/seat_qr_gate_open/room_started like the previous desk, but
        intentionally ignores their effects: those are derived from the cue the move lands on."""
        target, step_target = msg.get("room_target"), msg.get("step_target")
        if target is not None and (not isinstance(target, str) or target not in ROOM_MODE_TRANSITIONS):
            return {"ok": False, "error": "bad_target"}
        if step_target is not None and step_target not in STEP_TARGETS:
            return {"ok": False, "error": "bad_target"}
        for flag in ("seat_qr_gate_open", "room_started"):
            if not _is_bool_or_none(msg.get(flag)):
                return {"ok": False, "error": "bad_value"}
        self._tap(f"{OPERATOR}:back", back=True)
        if target is None:
            self._set_room_mode("work", None, f"{OPERATOR}:back")
        else:
            self._set_room_mode("transition", target, f"{OPERATOR}:back")
        return {"ok": True}

    def _cue_reset(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        self._tap(f"{OPERATOR}:reset", to=self._ids()[0])
        self.room.write_desk_row("reset", f"{OPERATOR}:reset")
        self._set_room_mode("work", None, f"{OPERATOR}:reset")
        for table in self.room.tables.values():
            table.phase_t0_ms = self.room.wall_ms()
        return {"ok": True}

    def _jump(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        target = msg.get("target")
        phase = DESK_JUMP_PHASES.get(target) if isinstance(target, str) else None
        if phase is None:
            return {"ok": False, "error": "bad_target"}
        self._tap(f"{OPERATOR}:jump", to=phase)
        self._to_table(nn, "desk:jump", {"target": target, "turn": msg.get("turn")}, cid)
        return {"ok": True, "demo_material": False}

    def _next_step(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        force = msg.get("force") is True
        self._to_table(nn, "desk:next_step", {"force": force}, cid)
        if force and self.room.current_phase() == TIME_TRAVEL_FROM:
            self._set_room_mode("transition", "time_travel", f"{OPERATOR}:next_step")
        return {"ok": True, "demo_material": False}

    def _skip_roles(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        if self._delivered(nn, INTRO_BLOCK):
            self._to_table(nn, "desk:skip_roles", {}, cid)
        return {"ok": True, "assigned": []}

    def _vorstellen_skip(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        if self.room.current_phase() != INTRO_PHASE or not self._delivered(nn, INTRO_BLOCK):
            return {"ok": False, "error": "not_vorstellen"}
        self._to_table(nn, "desk:vorstellen_skip", {}, cid)
        return {"ok": True, "skipped": None}

    def _pass_turn(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        step = self.room.table(nn).step()
        if step is None:
            if self._delivered(nn, INTERVIEW_BLOCK):
                self._to_table(nn, "desk:pass_turn", {}, cid)
        elif step == "feedback":
            holder = self._holder()
            if holder:
                self.room.act(UserAction(QUEUE_INTENT, "tap", holder, {"op": "done"},
                                         self.room.clock()), cause=cid)
        return {"ok": True, "from_seat": None, "to_seat": None}

    def _evaluate_now(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        if not self._delivered(nn, CONDENSE_BLOCK):
            return {"ok": False, "error": "not_due"}
        self._to_table(nn, "desk:evaluate", {}, cid)
        return {"ok": True}

    def _room_transition(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        target = msg.get("target")
        if not isinstance(target, str) or target not in ROOM_MODE_TRANSITIONS:
            return {"ok": False, "error": "bad_target"}
        self._set_room_mode("transition", target, f"{OPERATOR}:room_transition")
        return {"ok": True}

    def _room_work(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        """`room_mode_end` and `room_go`: the mode goes back to work. The start lock
        and role finding are released by the cue's own phase move (the table wire)."""
        self._set_room_mode("work", None, f"{OPERATOR}:{msg.get('action')}")
        return {"ok": True}

    def _room_enter_step(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        if msg.get("target") not in STEP_TARGETS:
            return {"ok": False, "error": "bad_target"}
        self._set_room_mode("work", None, f"{OPERATOR}:room_enter_step")
        return {"ok": True}

    def _undo(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        if self.room.undo(f"{OPERATOR}:undo"):
            return {"ok": True}
        return {"ok": False, "error": "nothing_to_undo"}

    def _derived(self, nn: str, msg: Mapping, cid: str | None) -> dict:
        """Gate, wall start and room start follow from the cue here: nothing to do."""
        return {"ok": True}
