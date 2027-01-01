# CoThinker — surfaces/inscribe_workshop: the room and its tables
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One session runtime per table plus one for the room.

The room runtime hosts the blocks with `runs_in = "room"`, every table runtime
those with `runs_in = "table"`. A phase change is room-wide: the room runtime
moves first, then every table runtime in table order. Each runtime's sink only
builds messages and enqueues them (`Table.emit`, thread-safe); it never calls
back into a runtime. `Room.feed_final` is the single entry point for recognised
speech: the final is stored in the table's raw transcript before any block
sees it.

Transport-agnostic: a phone socket is a `Connection` with a non-blocking
`send`. The FastAPI app (a later task) bridges real sockets to it."""
from __future__ import annotations

import contextlib
import json
import secrets
import threading
import time
from pathlib import Path
from typing import Callable, Mapping, Sequence

from shared.plugin_registry import load_plugin
from shared.kernel import Plugin
from shared.session_runtime import PHASE_BAR, RuntimeConfig, SessionRuntime
from shared.stt import SttAudioSession, SttConfig
from shared.stt import open_stt as _open_stt
from shared.surface import UserAction, ViewIntent
from shared.templates import Template
from stt.pipeline.speaker_labels.mic_holder import MicHolderStage
from surfaces.inscribe_workshop.audio import (flush_table, open_table_session, seat_status_intent,
                                              start_reader, wire_mic_holder)
from surfaces.external_display import display as display_mod
from surfaces.external_display import render as external_render
from surfaces.external_display import room_source
from surfaces.inscribe_workshop.links import short_link_token, table_token
from surfaces.inscribe_workshop.seats import (SEAT, SeatState, load_object_icons,
                                              load_seat_roles, parse_hello)
from surfaces.inscribe_workshop.wire import (ROOM_MODE_WORK, TableWire,
                                             block_output_message, envelope,
                                             room_mode_live_payload, step_payload)

DESK_LOG = "desk-log.jsonl"    # the operator's room mode, Q0 start and reset marks
DESK_ROW_KEYS = ("kind", "after", "at")
TABLE_SIZE = 5                 # seats per table
CLOSE_BACKED_UP = 1013         # socket close code: the phone cannot keep up
CONNECT_STEPS = ("feedback", "role_finding", "sort", "prologue")
# A phone that connects (or reloads) mid-cue gets the last of these again on its hello; each
# is kept only while the table's step is one it belongs to (issue #344).
REPLAY_STEPS: dict[str, tuple[str, ...]] = {
    "scene_state": ("prologue", "feedback"), "release": ("prologue", "feedback"),
    "mic_off": ("prologue", "feedback"), "discussion_eval": ("sort",),
    "feedback_keywords": ("feedback",), "feedback_talk_share": ("feedback",),
}
REPLAY_TYPES = tuple(REPLAY_STEPS)
INTERVIEW_REPLAY = ("turn", "questions", "picked")    # kept while the interview phase runs
INTERVIEW_PHASE, INTRO_PHASE = "3", "1b"    # the cues that own the interview state / the intro round
SPEAK_KINDS = ("speak_request", "speak_done", "speak_takeover")
SPEAK_OPS = {"speak_request": "request", "speak_done": "done"}
VORSTELLEN_KINDS = ("vorstellen_speak", "vorstellen_done")
VORSTELLEN_OPS = {"vorstellen_speak": "speak", "vorstellen_done": "done"}
INTERVIEW_KINDS = ("turn_start", "turn_speak", "turn_done", "pick", "swipe")
TURN_OPS = {"turn_start": "start", "turn_speak": "speak", "turn_done": "done"}
UTTERANCE_KEYS = ("text", "speaker", "turn_id", "t_start", "t_end", "at")


class Connection:
    """One phone socket. `send` returns False when the socket is backed up."""

    def __init__(self, send: Callable[[str], bool],
                 close: Callable[[int], None] = lambda code: None) -> None:
        self.send = send
        self.close = close
        self.seat: int | None = None


class Table:
    def __init__(self, room: "Room", nn: str, language: str) -> None:
        self.room = room
        self.nn = nn
        self.language = language
        self.dir = Path(room.run_dir) / "tables" / nn
        self.dir.mkdir(parents=True, exist_ok=True)
        self.wire = TableWire(nn, [p.id for p in room.template.phases],
                              start_from_desk=room.start_from_desk)
        self._lock = threading.RLock()
        self._replay: dict[str, dict] = {}
        self._conns: list[Connection] = []
        self._seq = 0
        self._utt = 0                                 # live-transcript utterance counter
        self.intro_words: dict[str, int] = {}         # words per person in the intro round (desk)
        self.desk_conns: list[Connection] = []      # sockets whose hello said `client: desk`
        self.phase_t0_ms = room.wall_ms()           # when the table last entered a step
        self.interview_t0_ms: float | None = None    # when the first interview turn arrived
        self.seats = SeatState(roles=load_seat_roles(room.instance, language),
                               icons=room.object_icons, passive_view=room.passive_view)
        self.runtime = SessionRuntime(
            RuntimeConfig(template=room.template, session_dir=self.dir, instance=room.instance,
                          language=language, sink=self.handle_intent, clock=room.clock,
                          log=room.log),
            load=room.load, select=lambda r: r.config.get("runs_in") == "table")
        self.runtime.on_output(self.handle_block_output)
        # the one in-process STT session for this table (`surfaces.inscribe_workshop.audio`,
        # ADR 0003/0004); None unless `room.stt_config` configures an engine to open it with
        # (engine/api_key choice is instance configuration, made by whoever builds the `Room`).
        self.audio_session: SttAudioSession | None = None
        self.audio_stage = MicHolderStage()
        wire_mic_holder(nn, self.audio_stage, room_runtime=room.room_runtime, table_runtime=self.runtime)
        if room.stt_config is not None:
            self.audio_session = open_table_session(nn, room.stt_config, self.audio_stage,
                                                     open_stt=room.open_stt)
            start_reader(self.audio_session, nn, room.feed_final)

    # --- sockets -------------------------------------------------------------
    def connect(self, conn: Connection) -> None:
        with self._lock:
            self._conns.append(conn)
            if self.wire.step in CONNECT_STEPS:
                self.emit("step", step_payload(self.wire.step))

    def disconnect(self, conn: Connection) -> None:
        """Idempotent. A socket that held a seat frees it and the table hears of it."""
        with self._lock:
            if conn in self._conns:
                self._conns.remove(conn)
            if conn in self.desk_conns:
                self.desk_conns.remove(conn)
            if self.seats.drop(conn):
                conn.seat = None
                self._send_panels(None)
                self._emit_seats(None)

    # --- sending -------------------------------------------------------------
    def relay_final(self, final: Mapping) -> None:
        """A speech-to-text final: count intro words, then send it to the phones as words and terms."""
        speaker, text = final.get("speaker"), str(final.get("text") or "").strip()
        if not isinstance(speaker, str) or not text:
            return
        person = speaker.split(":")[-1]
        turn_id = final.get("turn_id")
        with self._lock:
            self._utt += 1
            utt = turn_id if isinstance(turn_id, str) else f"{self.nn}-u{self._utt}"
            intro = self._replay.get("vorstellen_live") or {}
            if intro.get("speaking") == person:
                self.intro_words[person] = self.intro_words.get(person, 0) + len(text.split())
        cause = self.room.current_cause()
        self.emit("words", {"person": person, "text": text, "final": True, "filtered": False,
                            "utt_id": utt}, cause=cause)
        self.emit("words_confirmed", {"person": person, "text": text, "utt_id": utt}, cause=cause)

    def emit(self, typ: str, payload: dict, *, cause: str | None = None) -> None:
        """Broadcast to every socket; one `seq` per table, taken under the lock."""
        dead: list[Connection] = []
        with self._lock:
            self._seq += 1
            line = envelope(typ, payload, self._seq, self.room.wall_ms(), cause)
            for conn in list(self._conns):
                if not self._deliver(conn, line):
                    dead.append(conn)
        self._close_all(dead)

    def emit_to(self, conn: Connection, typ: str, payload: dict, *,
                cause: str | None = None) -> None:
        """Send to one socket; shares the table's `seq` counter."""
        with self._lock:
            self._seq += 1
            line = envelope(typ, payload, self._seq, self.room.wall_ms(), cause)
            ok = self._deliver(conn, line)
        if not ok:
            self._close_all([conn])

    def _deliver(self, conn: Connection, line: str) -> bool:
        try:
            return bool(conn.send(line))
        except Exception as e:  # noqa: BLE001 -- a broken socket never stops the table
            self.room.log(f"table {self.nn}: send failed: {type(e).__name__}")
            return False

    def _close_all(self, dead: Sequence[Connection]) -> None:
        for conn in dead:
            self.disconnect(conn)
            self.room.log(f"table {self.nn}: socket backed up, closing")
            try:
                conn.close(CLOSE_BACKED_UP)
            except Exception as e:  # noqa: BLE001
                self.room.log(f"table {self.nn}: close failed: {type(e).__name__}")

    # --- intents and input ---------------------------------------------------
    def handle_intent(self, intent: ViewIntent) -> None:
        cause = self.room.current_cause()
        with self._lock:      # two runtime sinks reach one wire; emit re-enters
            before, before_phase = self.wire.step, self.wire.phase_id
            conn = self._conn_for_audience(intent.audience)
            if self.seats.follow_interview(intent.id, intent.payload):
                self._send_panels(cause)      # the interview moved on: whose phone is mic now
            for typ, payload in self.wire.on_intent(intent):
                if typ in REPLAY_STEPS and conn is None:
                    self._replay[typ] = payload
                if (typ in INTERVIEW_REPLAY and conn is None and self.wire.step is None
                        and self.wire.phase_id == INTERVIEW_PHASE):
                    self._replay[typ] = payload
                    if typ == "turn" and self.interview_t0_ms is None:
                        self.interview_t0_ms = self.room.wall_ms()
                if typ == "vorstellen" and conn is None:
                    self._replay["vorstellen_live"] = payload
                if conn is not None:          # a per-seat intent: the one socket, never a broadcast
                    self.emit_to(conn, typ, payload, cause=cause)
                elif intent.audience == "room":
                    self.emit(typ, payload, cause=cause)
                if typ == "speak_queue":      # after any speak_queue: send the changed seat panels
                    self._send_panels(cause)
            if self.wire.step != before or self.wire.phase_id != before_phase:
                phase = self.wire.phase_id
                self._replay = {t: p for t, p in self._replay.items()
                                if t in REPLAY_STEPS and self.wire.step in REPLAY_STEPS[t]
                                or t in INTERVIEW_REPLAY and self.wire.step is None
                                and phase == INTERVIEW_PHASE
                                or t == "vorstellen_live" and phase == INTRO_PHASE}
                if self.wire.step is not None or phase != INTERVIEW_PHASE:
                    self.interview_t0_ms = None
                if phase != INTERVIEW_PHASE and self.seats.leave_interview():
                    self._send_panels(cause)
                if self.wire.step != before:
                    self.phase_t0_ms = self.room.wall_ms()
                if self.room.desk is not None:
                    self.room.desk.send_states([self])

    def handle_block_output(self, payload: Mapping) -> None:
        """A block's own `block_output` event (issue #65: capture-bullets'
        `bullet`), routed through `wire.block_output_message` the
        same way `handle_intent` routes a `ViewIntent` through `wire.on_intent`."""
        got = block_output_message(payload)
        if got is None:
            return
        typ, out = got
        self.emit(typ, out, cause=self.room.current_cause())

    def _conn_for_audience(self, audience: str) -> Connection | None:
        """The seat's own connection for a `person:P<seat>` audience; None for
        anything else (`room`, `operator`, or a seat nobody holds)."""
        prefix = "person:P"
        if not audience.startswith(prefix):
            return None
        try:
            seat = int(audience[len(prefix):])
        except ValueError:
            return None
        return self.seats.conn_for_seat(seat)

    def step(self) -> str:
        with self._lock:
            return self.wire.step

    def poster_bytes(self) -> bytes | None:
        """The table's composed poster (`plugins/poster`'s `poster-<nn>.png`
        artefact), or None before it exists."""
        try:
            return (self.dir / "artefacts" / f"poster-{self.nn}.png").read_bytes()
        except OSError:
            return None

    def on_text(self, conn: Connection, raw: str) -> None:
        try:
            msg = json.loads(raw)
            if not isinstance(msg, dict):
                return
            kind = msg.get("type")
            if kind == "hello" and msg.get("client") == "desk":
                if self.room.desk is not None:
                    self.room.desk.on_hello(self, conn, msg)
            elif kind == "hello":
                with self._lock:
                    if conn in self.desk_conns:
                        self.desk_conns.remove(conn)
                self._on_hello(conn, msg)
            elif kind == "desk_control":
                if self.room.desk is not None:
                    self.room.desk.on_control(self, conn, msg)
                else:
                    self.emit_to(conn, "desk_control_result", {"ok": False, "error": "not_desk"})
            elif kind == "mic_permission":
                self._on_mic_permission(conn, msg)
            elif kind == "vad":
                self._on_vad(conn, msg)
            elif kind in SPEAK_KINDS and conn.seat is not None:
                cid = msg.get("id")
                self.room.speak_tap(self.nn, conn.seat, kind,
                                    cause=cid if isinstance(cid, str) else None)
            elif kind in VORSTELLEN_KINDS and conn.seat is not None:
                cid = msg.get("id")
                self.room.vorstellen_tap(self.nn, conn.seat, kind,
                                         cause=cid if isinstance(cid, str) else None)
            elif kind in INTERVIEW_KINDS and conn.seat is not None:
                cid = msg.get("id")
                self.room.interview_tap(self.nn, conn.seat, kind, msg,
                                        cause=cid if isinstance(cid, str) else None)
        except Exception as e:  # noqa: BLE001 -- the socket stays open
            self.room.log(f"table {self.nn}: message failed: {type(e).__name__}")

    # --- audio -----------------------------------------------------------------
    def on_pcm(self, data: bytes) -> None:
        """One binary frame from any phone: forwarded to this table's single
        STT session (`self.audio_session`), a no-op while none is open."""
        if self.audio_session is not None:
            self.audio_session.send_pcm(data)

    def _on_vad(self, conn: Connection, msg: dict) -> None:
        if conn.seat is not None:
            self.handle_intent(seat_status_intent(conn.seat, msg))

    # --- seats ---------------------------------------------------------------
    def _send_panels(self, cause: str | None) -> None:
        """Each seat's view_state, only where it changed (login order)."""
        with self._lock:
            for conn, (view, mic, person) in self.seats.changed_panels(self.wire.step).items():
                self.emit_to(conn, "view_state", {"view": view, "mic": mic, "person": person},
                             cause=cause)

    def seats_payload(self) -> dict:
        room = self.room
        with self._lock:
            return self.seats.seats_payload(
                token=room.token_for(self.nn), base_url=room.base_url,
                short_token=room.short_token(self.nn), step=self.wire.step,
                small_tables=room.small_tables)

    def _emit_seats(self, cause: str | None) -> None:
        with self._lock:
            self.emit("seats", self.seats_payload(), cause=cause)

    def _on_hello(self, conn: Connection, msg: dict) -> None:
        """A phone's hello naming a seat. Other hellos (views, desk) are not served here."""
        hello = parse_hello(msg)
        if hello.view != SEAT:
            return
        cid = msg.get("id")
        cause = cid if isinstance(cid, str) else None
        with self._lock:                  # one hello is one uninterrupted run of seq numbers
            if conn not in self._conns:
                return
            outcome, demoted = self.seats.hello(conn, hello.seat, hello.device,
                                                self.room.wall_ms())
            if outcome == "busy":
                self.emit_to(conn, "view_state",
                             {"view": "seat_taken", "mic": None, "reason": "busy"}, cause=cause)
                return
            if demoted is not None:       # the same device, another socket: that one stays open
                demoted.seat = None
                self.emit_to(demoted, "view_state",
                             {"view": "seat_taken", "mic": None, "reason": "reclaimed"},
                             cause=cause)
            conn.seat = hello.seat
            self.emit_to(conn, "start_lock", self.wire.start_lock_payload(), cause=cause)
            self._send_panels(cause)
            self._emit_seats(cause)
            self.emit_to(conn, "room_mode", self.room.room_mode(), cause=cause)
            self.emit_to(conn, "goodbye", self.wire.goodbye_payload(), cause=cause)
            snapshot = self.wire.speak_queue_snapshot()
            self.emit_to(conn, "speak_queue", snapshot, cause=cause)
            self.wire.note_speak_queue_sent(snapshot)
            for typ in REPLAY_TYPES + INTERVIEW_REPLAY:
                if typ in self._replay:
                    self.emit_to(conn, typ, self._replay[typ], cause=cause)

    def _on_mic_permission(self, conn: Connection, msg: dict) -> None:
        cid = msg.get("id")
        with self._lock:
            if self.seats.set_mic(conn, msg.get("allowed") is True, msg.get("busy") is True):
                self._emit_seats(cid if isinstance(cid, str) else None)


class Room:
    def __init__(self, *, template: Template, run_dir: Path, tables: Sequence[str],
                 instance=None, language: str = "en",
                 table_languages: Mapping[str, str] = {},
                 secret: str | None = None, token: str | None = None,
                 base_url: str | None = None, passive_view: str = "combined",
                 small_tables: bool = True, start_from_desk: bool = True,
                 clock: Callable[[], float] = time.time,
                 log: Callable[[str], None] = print,
                 load: Callable[[str], Plugin] = load_plugin,
                 stt_config: SttConfig | None = None,
                 open_stt: Callable[[SttConfig], SttAudioSession] = _open_stt) -> None:
        self.template = template
        self.run_dir = Path(run_dir)
        self.instance = instance
        self.language = language
        self.secret = secret
        self.token = token
        self.base_url = base_url
        self.passive_view = passive_view
        self.small_tables = small_tables
        self.start_from_desk = start_from_desk
        self.clock = clock
        self.log = log
        self.load = load
        # audio (`surfaces.inscribe_workshop.audio`): None means no table opens a session,
        # today's behaviour; `open_stt` is a test seam (`shared.stt.open_stt`'s own signature).
        self.stt_config = stt_config
        self.open_stt = open_stt
        self.object_icons = load_object_icons(instance)
        self._local = threading.local()
        self._op_lock = threading.RLock()   # operator calls; taken outside the runtime locks
        self.tables: dict[str, Table] = {}
        self.desk = None                    # the operator desk, once one is made for this room
        self.room_runtime = SessionRuntime(
            RuntimeConfig(template=template, session_dir=self.run_dir / "room",
                          instance=instance, language=language, sink=self._room_sink,
                          clock=clock, log=log),
            load=load, select=lambda r: r.config.get("runs_in") == "room")
        self._desk_path = self.run_dir / "room" / DESK_LOG
        self._desk_rows = self._read_desk_rows()
        for nn in tables:
            self.tables[nn] = Table(self, nn, table_languages.get(nn, language))
        self.display = display_mod.attach(
            self.room_runtime, instance, board_source=lambda: room_source.room_intents(self),
            poster_source=self._poster_for)

    def _poster_for(self, nn: str) -> bytes | None:
        """The wall's poster source: a table's composed poster, None for an unknown table."""
        table = self.tables.get(nn)
        return table.poster_bytes() if table is not None else None

    # --- access --------------------------------------------------------------
    def table(self, nn: str) -> Table:
        return self.tables[nn]

    # --- tokens --------------------------------------------------------------
    def token_for(self, nn: str) -> str | None:
        """The table's token: the literal one for every table, else derived
        from the secret; None for an unknown table or when neither is set."""
        if nn not in self.tables:
            return None
        if self.token:
            return self.token
        return table_token(self.secret, nn) if self.secret else None

    def token_ok(self, nn: str, given: str) -> bool:
        want = self.token_for(nn)
        if want is None or not given:
            return False
        return secrets.compare_digest(given.encode("utf-8"), want.encode("utf-8"))

    def short_token(self, nn: str) -> str | None:
        tok = self.token_for(nn)
        return None if tok is None else short_link_token(tok, nn)

    def wall_ms(self) -> float:
        return self.clock() * 1000.0

    def current_cause(self) -> str | None:
        return getattr(self._local, "cause", None)

    def current_phase(self) -> str:
        return self.room_runtime.phases.current().id

    # --- the desk log and the room mode ----------------------------------------
    def _read_desk_rows(self) -> list[dict]:
        """The rows of the desk log, read once; a damaged line is skipped."""
        try:
            lines = self._desk_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        rows: list[dict] = []
        for line in lines:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and all(k in row for k in DESK_ROW_KEYS):
                rows.append(row)
        return rows

    def write_desk_row(self, kind: str, cause: str, **fields) -> dict:
        """Append one row: what the operator did, and how long the phase
        history was at that moment (`after`) so it can be placed in it."""
        with self._op_lock:
            row = {"kind": kind, "cause": cause, "at": self.clock(),
                   "after": len(self.room_runtime.phases.history()), **fields}
            self._desk_path.parent.mkdir(parents=True, exist_ok=True)
            with self._desk_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            self._desk_rows.append(row)
            return row

    def desk_rows(self) -> list[dict]:
        return list(self._desk_rows)

    def _cue_table_room_mode(self) -> dict | None:
        """The instance layout's cue-table mode for the current phase (what the wall shows),
        or None when the layout names no transition at all (the desk alone decides then)."""
        display = self.display
        if display is None or not any(isinstance(c, Mapping) and c.get("room_mode")
                                      for c in display.layout.cues.values()):
            return None
        # Straight from the layout and the room phase: no display lock (a wall poll holds it
        # and then takes table locks, while a hello holds a table lock) and no runtime lock.
        found = external_render.cue_transition(display.layout, self.current_phase(),
                                               display.colours)
        if found is None:
            return dict(ROOM_MODE_WORK)
        found = dict(found)
        if self.current_phase() == display.layout.milestone("grid_hidden"):
            found["grid_fade"] = True       # same flag the wall's own room mode carries
        return found

    def room_mode(self) -> dict:
        """The room mode in force: the desk's last mode row unless a phase change came after
        it, else the layout cue table's mode for this phase, else work."""
        cue_mode = self._cue_table_room_mode()
        for row in reversed(self.desk_rows()):
            if row["kind"] == "room_mode":
                # `after` is the phase-history length when the row was written, so a longer
                # history now means a phase change came later (also after a hub restart).
                if cue_mode is None or row.get("after") == len(self.room_runtime.phases.history()):
                    found = {k: row.get(k) for k in ("mode", "label_key", "colour")}
                    if row.get("grid_fade") is True:
                        found["grid_fade"] = True
                    return found
                break
        return cue_mode or dict(ROOM_MODE_WORK)

    def set_room_mode(self, mode: str, label_key: str | None, colour: str | None,
                      cause: str, grid_fade: bool = False) -> None:
        extra = {"grid_fade": True} if grid_fade else {}
        self.write_desk_row("room_mode", cause, mode=mode, label_key=label_key, colour=colour,
                            **extra)

    # --- lifecycle and phases ------------------------------------------------
    def start(self) -> None:
        self.room_runtime.start()
        for table in self.tables.values():
            table.runtime.start()

    def stop(self) -> None:
        for table in self.tables.values():
            table.runtime.stop()
            if table.audio_session is not None:
                table.audio_session.close()
        self.room_runtime.stop()

    def advance(self, to: str, cause: str) -> bool:
        """Room-wide: the room runtime moves first, then every table runtime. A move that
        changes the room mode (the layout's cue table) tells every table's phones."""
        with self._op_lock:
            before = self.room_mode()
            moved = self.room_runtime.advance(to, cause)
            for table in self.tables.values():
                table.runtime.advance(to, cause)
            if moved and self._cue_table_room_mode() is not None:
                after = self.room_mode()
                if after != before:
                    payload = room_mode_live_payload(after)
                    for table in self.tables.values():
                        table.emit("room_mode", payload)
            return moved

    def inject(self, intent: ViewIntent, nn: str | None = None) -> None:
        """What a block's `ctx.emit` does, for a fixture scenario or a test: the intent goes on
        table `nn`'s board (the room's without `nn`) and to that runtime's sink."""
        if nn is None:
            with getattr(self.room_runtime, "_lock", None) or contextlib.nullcontext():
                self.room_runtime.intents.put(intent)
            self._room_sink(intent)
            return
        table = self.table(nn)
        with getattr(table.runtime, "_lock", None) or contextlib.nullcontext():
            table.runtime.intents.put(intent)
        table.handle_intent(intent)

    def back(self, cause: str = "back") -> bool:
        """One phase earlier in template order per call; False at the first phase."""
        with self._op_lock:
            ids = [p.id for p in self.template.phases]
            index = ids.index(self.current_phase())
            if index == 0:
                return False
            return self.advance(ids[index - 1], cause)

    def undo(self, cause: str = "undo") -> bool:
        """Reverse the last recorded phase change room-wide: move to the phase it
        came from. The change stays in the history, the undo is a new entry."""
        with self._op_lock:
            history = self.room_runtime.phases.history()
            if not history:
                return False
            return self.advance(history[-1].from_id, cause)

    def act(self, action: UserAction, cause: str | None = None) -> bool:
        """One operator tap on the room. A tap on the phase bar moves every
        runtime (`payload["back"]` or `payload["to"]`; the person is the recorded
        cause); any other tap goes to the room runtime, with `cause` (the id of the
        message that asked) on every message it makes."""
        with self._op_lock:
            if action.intent_id == PHASE_BAR:
                recorded = action.person or "person"
                if action.payload.get("back"):
                    return self.back(recorded)
                return self.advance(str(action.payload["to"]), recorded)
            previous = self.current_cause()
            self._local.cause = cause
            try:
                self.room_runtime.act(action)
            finally:
                self._local.cause = previous
            return True

    def act_table(self, nn: str, action: UserAction, cause: str | None = None) -> None:
        """One operator tap on one table's runtime, with `cause` on every message it makes."""
        with self._op_lock:
            previous = self.current_cause()
            self._local.cause = cause
            try:
                self.table(nn).runtime.act(action)
            finally:
                self._local.cause = previous

    def _room_sink(self, intent: ViewIntent) -> None:
        if intent.id == "phase:bar":      # wall and desk consume it later
            return
        for table in self.tables.values():
            table.handle_intent(intent)

    # --- speech --------------------------------------------------------------
    def feed_final(self, nn: str, final: Mapping) -> None:
        """The one entry point for recognised speech: raw transcript first, then the live
        transcript relay to the table's sockets (the previous implementation's `words` /
        `words_confirmed`), then blocks."""
        table = self.table(nn)
        line = (json.dumps(dict(final), ensure_ascii=False) + "\n").encode("utf-8")
        with open(table.dir / "raw.jsonl", "ab") as f:
            f.write(line)
            f.flush()
        table.relay_final(final)
        table.runtime.dispatch("utterance", {k: final.get(k) for k in UTTERANCE_KEYS})

    def speak_tap(self, nn: str, seat: int, kind: str, cause: str | None = None) -> None:
        table = self.table(nn)
        with self._op_lock:
            if table.step() != "feedback" or not 1 <= seat <= TABLE_SIZE:
                self.log(f"table {nn}: speak tap ignored")
                return
            op = SPEAK_OPS.get(kind)
            if op is None:
                self.log(f"table {nn}: speak tap dropped ({kind})")
                return
            if op == "done" and table.audio_session is not None:
                # the turn's own open utterance is final now, before the holder changes
                flush_table(table.audio_session, nn, self.feed_final)
            person = f"{nn}:P{seat}"
            previous = self.current_cause()
            self._local.cause = cause
            try:
                self.room_runtime.act(UserAction("participant:name", "edit", person,
                                                 {"name": f"P{seat}"}, self.clock()))
                self.room_runtime.act(UserAction("queue:room", "tap", person,
                                                 {"op": op}, self.clock()))
            finally:
                self._local.cause = previous

    def interview_tap(self, nn: str, seat: int, kind: str, msg: Mapping,
                      cause: str | None = None) -> None:
        """A phone's interview control (the asker's pick or swipe, the turn's start, speak and
        done) to the table's interview-round block, as the previous hub took it from the phone."""
        if kind in ("pick", "swipe"):
            payload = {"op": kind, "question_id": msg.get("question_id")}
            if kind == "pick":
                payload["option_id"] = msg.get("option_id")
            action = UserAction("questions:round", "tap", f"P{seat}", payload, self.clock())
        else:
            op = TURN_OPS[kind]
            payload = {"op": op, "seat": seat} if op == "speak" else {"op": op}
            action = UserAction("turn:control", "tap", f"P{seat}", payload, self.clock())
        self.act_table(nn, action, cause=cause)

    def vorstellen_tap(self, nn: str, seat: int, kind: str, cause: str | None = None) -> None:
        """A phone's Speak/Done tap for the intro round -- intro-round
        `runs_in = "table"`, so unlike `speak_tap` this goes to the table's
        own runtime, never the room's."""
        table = self.table(nn)
        person = f"P{seat}"
        with self._op_lock:
            previous = self.current_cause()
            self._local.cause = cause
            try:
                table.runtime.act(UserAction("vorstellen:room", "tap", person,
                                             {"op": VORSTELLEN_OPS[kind]}, self.clock()))
            finally:
                self._local.cause = previous
