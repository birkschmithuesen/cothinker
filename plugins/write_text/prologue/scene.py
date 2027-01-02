#!/usr/bin/env python3
# CoThinker — prologue flow: the hub side of the table agent's prologue
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Start the table agent's prologue run, keep the phones in a staged wait,
freeze the result as szene.v<N>.md, emit scene_state, tell the other listeners.

Single writer: szene.md and entwurf-*.md belong to the table agent -- this
module only reads them, by plain path. It writes szene.v<N>.md (its own atomic
copies, never overwritten) and prolog.json (through TableFiles.write_json).

Threads: every agent turn runs in its own daemon thread. The thread touches no
table state and hands its result back with `post` (loop.call_soon_threadsafe in
the hub); everything else runs on the hub loop. No conversation text reaches a
log line or latency.jsonl.
"""
from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path
from typing import Callable, Optional

from shared import instance as _instance

from plugins.write_text.prologue import languages, prologue_check, prologue_editor, prologue_input, prologue_orchestrator, prologue_premise
from plugins.write_text.prologue.prologue_editor import EditorOutcome, EditorRunner, PairwiseOutcome, SelectionOutcome
from plugins.write_text.prologue.prologue_orchestrator import CodeOrchestratedRun, PipelineOutcome
from plugins.write_text.prologue.prologue_premise import PremiseCheckOutcome, PremiseChecker
from plugins.write_text.prologue.prologue_fast import FastRun
from plugins.write_text.prologue.prologue_run import PrologueRun
from plugins.write_text.prologue.prologue_run_profiles import ProfileOrchestratedRun
from plugins.write_text.prologue.prologue_seam import (STATES, CopyDraftToScene, PrologueParams, ReadDrafts, ReadPremises,
                                    RunCodePipeline, RunContext, RunEditor, RunPairwise, RunPremiseCheck,
                                    RunSelectEditor, SendTurn, SnapshotScene, State, Trace, WriteGenreWahl,
                                    WriteInput)
from plugins.write_text.prologue.table_files import TableFiles

ANONYMOUS = "Anonymous"           # the joker display value the hub's role enrolment binds


class TableListener:
    """No-op base of a table listener: override what you need."""

    def on_step_done(self, table, step: str) -> None:
        return None

    def on_button(self, table, name: str, payload: dict, cause) -> None:
        return None

    def on_scene_ready(self, table, version: int) -> None:
        return None

    def on_step_abandoned(self, table, step: str) -> None:
        return None

    def on_connect(self, table) -> None:
        return None

    def close(self) -> None:
        return None


STATE_FILE = "prolog.json"
# "What to build" §6: the fallback switch between the OLD
# code-driven path (PrologueRun, many turns, CODE drives every step) and
# the NEW profile-orchestrated path (ProfileOrchestratedRun, one turn, the
# main profile's skill drives every step). Default stays "legacy"
# until the new path passes the sim -- an unrecognised value also falls
# back to "legacy", never silently to the unproven new path.
PROLOGUE_PATH_ENV = "COTHINKER_PROLOGUE_PATH"
# ("Speed A"): underneath COTHINKER_PROLOGUE_PATH=profiles,
# which Run drives the profiles -- the LLM narrator (`agent`, default,
# ProfileOrchestratedRun) or the fixed Python orchestrator (`code`,
# CodeOrchestratedRun). An unrecognised value also falls back to `agent`,
# the same "never silently to the unproven path" rule PROLOGUE_PATH_ENV
# itself already follows.
PROLOGUE_ORCH_ENV = "COTHINKER_PROLOGUE_ORCH"
SCENE = "szene.md"
DRAFT_FILES = ("entwurf-1.md", "entwurf-2.md")
PREMISES_FILE = "praemissen.md"
GENRE_WAHL_FILE = "genre-wahl.md"
SNAPSHOT = re.compile(r"^szene\.v(\d+)\.md$")


# ---- files: agent files are read by plain path, snapshots are this module's own copies
def read_agent_file(d: Path, name: str) -> str:
    """An agent file's text, or "" (missing or unreadable). Never writes."""
    try:
        return (Path(d) / name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def snapshot_path(d: Path, n: int) -> Path:
    return Path(d) / f"szene.v{n}.md"


def snapshot_numbers(d: Path) -> list:
    out = []
    for p in Path(d).iterdir():
        m = SNAPSHOT.match(p.name)
        if m:
            out.append(int(m.group(1)))
    return sorted(out)


def write_snapshot(d: Path, text: str) -> int:
    """Copy `text` to the next free szene.v<N>.md (temp file + os.replace); return N."""
    nums = snapshot_numbers(d)
    n = (nums[-1] if nums else 0) + 1
    target = snapshot_path(d, n)
    tmp = target.with_name(f".{target.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, target)
    return n


# ---- wiring: prologue_input / prologue_check / prologue_run ---------
def make_run(params: PrologueParams, now: Callable[[], float], ctx: RunContext):
    if _instance.getenv("PROLOGUE_PATH", "legacy") == "fast":
        return FastRun(params, now, ctx)
    if _instance.getenv("PROLOGUE_PATH", "legacy") == "profiles":
        if _instance.getenv("PROLOGUE_ORCH", "agent") == "code":
            return CodeOrchestratedRun(params, now, ctx)
        return ProfileOrchestratedRun(params, now, ctx)
    return PrologueRun(params, now, ctx)


def write_input(ctx: RunContext, params: PrologueParams) -> None:
    prologue_input.write_input(ctx, params)


def drafts_present(d: Path) -> set:
    """A draft "is there" once `prologue_check.parse()` can read a narration
    and the ending line out of it -- a child mid-write is not."""
    out = set()
    for i, name in enumerate(DRAFT_FILES, 1):
        if prologue_check.parse(read_agent_file(d, name)) is not None:
            out.add(i)
    return out


def _is_role_display(value: str, roles: list) -> bool:
    """Seat/role mode's `personen.json` holds a role's `short` or the "Anonymous"
    joker as a placeholder's display value (the hub's `_bind_role()`
    binds `RoleEnrolled.role`/`AnonymousAssigned.display`) -- never a real
    person's name, so it must never reach `prologue_check.check()`'s `names`
    (MUST 3)."""
    if value == ANONYMOUS or value.startswith(f"{ANONYMOUS} "):
        return True
    return any(value in (r.get("short"), r.get("given")) for r in roles if isinstance(r, dict))


def _display_names(stored: dict, roles: list) -> list:
    return [v for v in stored.values() if isinstance(v, str) and not _is_role_display(v, roles)]


def _check(text: str, ctx: RunContext):
    files = TableFiles(ctx.dir.parent, ctx.table)
    inp = files.read_json("prolog-eingabe.json", {}) or {}
    stored = files.read_json("personen.json", {}) or {}
    names = _display_names(stored, inp.get("roles") or [])
    return prologue_check.check(text, inp, names), inp


def check_scene(text: str, ctx: RunContext):
    """None = not usable (never ready): an unparseable or empty file."""
    if not text.strip():
        return None
    result, _ = _check(text, ctx)
    return result if result.parsed is not None else None


def render_scene(text: str, ctx: RunContext) -> dict:
    """The `prologue` field of the scene state."""
    result, inp = _check(text, ctx)
    return prologue_check.render(result, inp)
# ---- end of wiring --------------------------------------------------------------------


# fb 289 (cue-sheet-feedback-2026-11-02.md row 289): every term that was on the wall for this
# table (+ its applied themes), most recent first, for the phone's writing scene to cycle
# through. Read-only: wand.json / wand-themen.json belong to the wall process, begriffe.json
# to the hub's terms hook (the fallback when the wall has not written this table yet).
WALL_TERMS_MAX = 40
_WALL_PLACEHOLDER = re.compile(r"\bP\d+")


def _read_json_file(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def wall_terms(table_dir, nn: str) -> list:
    run = Path(table_dir).parent
    rows = []                                     # (at_ms, label), newest first after the sort
    wall = _read_json_file(run / "wand.json")
    for t in (wall.get("terms") if isinstance(wall, dict) else None) or []:
        if not isinstance(t, dict) or not isinstance(t.get("label"), str):
            continue
        slot, hub_ids, tables = t.get("slot"), t.get("hub_ids"), t.get("tables")
        mine = (isinstance(hub_ids, dict) and nn in hub_ids) or (isinstance(tables, dict) and nn in tables) \
            or (isinstance(slot, dict) and slot.get("table") == nn)
        if mine:
            at = t.get("added_at")
            rows.append((at if isinstance(at, (int, float)) and not isinstance(at, bool) else 0, t["label"]))
    themes = _read_json_file(run / "wand-themen.json")
    scope = ((themes.get("scopes") or {}) if isinstance(themes, dict) else {}).get(nn)
    applied = scope.get("applied") if isinstance(scope, dict) else None
    if isinstance(applied, dict):
        at = applied.get("at_ms") if isinstance(applied.get("at_ms"), (int, float)) else 0
        for th in applied.get("themes") or []:
            if isinstance(th, dict) and isinstance(th.get("name"), str):
                rows.append((at, th["name"]))
    rows.sort(key=lambda r: -r[0])                # stable: equal stamps keep file order
    labels = [lb for _at, lb in rows]
    if not labels:                                # the wall never wrote this table: the hub's own list
        b = _read_json_file(Path(table_dir) / "begriffe.json")
        for t in (b.get("terms") if isinstance(b, dict) else None) or []:
            if isinstance(t, dict) and isinstance(t.get("term"), str) and not t.get("demo") \
                    and t.get("phases") != ["feedback"]:
                labels.append(t["term"])
    out, seen = [], set()
    for lb in labels:
        lb = lb.strip()
        if not lb or _WALL_PLACEHOLDER.search(lb) or lb.casefold() in seen:
            continue
        seen.add(lb.casefold())
        out.append(lb)
    return out[:WALL_TERMS_MAX]


class SceneHook(TableListener):
    """One per table (the hub's `default_listeners`). Runs on the hub loop."""

    def __init__(self, port, params: PrologueParams = PrologueParams(), *, now: Callable[[], float],
                 wall: Callable[[], float], call_later: Callable, post: Callable,
                 log: Callable[[str], None] = print, run_factory: Optional[Callable] = None,
                 editor: Optional[EditorRunner] = None, premise_checker: Optional[PremiseChecker] = None,
                 trace: Optional[Callable[..., None]] = None) -> None:
        self.port, self.p = port, params
        self.now, self.wall, self.call_later, self.post, self.log = now, wall, call_later, post, log
        self.run_factory = run_factory or make_run
        # only reaches the editor when SceneHook builds its OWN default one --
        # an injected `editor` (tests, a shared instance) keeps whatever trace it was built with.
        self.editor = editor if editor is not None else prologue_editor.default_runner(trace=trace)
        self.premise_checker = premise_checker if premise_checker is not None else prologue_premise.default_checker(trace=trace)
        self._call_trace = trace
        self.run = None
        self._run_id = 0
        self.state: Optional[str] = None          # None | waiting | late | ready | failed
        self.version = 0                          # N of the ready snapshot; 0 before ready
        self.prologue: Optional[dict] = None
        self.runs = 0
        self.started_at: Optional[float] = None   # wall ms of the run start (trace t_input)
        self.session = None
        self._session_lock = threading.Lock()
        self._gen = 0
        self._live = None                         # (generation, kind, deadline) of the turn in flight
        self._timer = None
        self._restored = False
        self._run_t0 = 0.0                        # monotonic start of the current run (GIVEUP backstop)
        self._pending_table = None                # the one table this hook serves (for posted results)

    # --- listener inputs ---
    def on_step_done(self, table, step: str) -> None:
        if step != "setting" or not self.p.autostart:
            return
        self._resume(table)
        if self.state is None:
            self._start(table, cause=None, cause_type="prologue_start", t_input=self.wall())

    def on_button(self, table, name: str, payload: dict, cause: Optional[str]) -> None:
        if name != "write_scene":
            return                                # write_ourselves / edit: no effect, not shown
        self._resume(table)
        t_input = getattr(table, "last_button_recv", None) or self.wall()
        if self.state in (None, "failed"):
            self._start(table, cause=cause, cause_type="button", t_input=t_input)
        else:
            self._emit_state(table, cause=cause, cause_type="button", t_input=t_input)

    def on_step_abandoned(self, table, step: str) -> None:
        """Fb 210 (cue-sheet-feedback-2026-11-02.md row 210): the desk's "Cue zurück"
        just backed `table` OUT of "prologue" (Table._desk_back_step) -- a run still
        in flight must not land its result on a table that has since moved back into
        the discussion. Only the one turn in flight is cancelled (`_abandon()`, the
        same call a timeout already makes -- see `tick()`'s own GIVEUP backstop);
        `self.state`/the tick timer are left alone, so a later forward re-entry into
        "prologue" resumes exactly where this run's own state machine left off, same
        posture as a hub restart's `_resume()`."""
        if step == "prologue":
            self._abandon()

    def on_connect(self, table) -> None:
        self._resume(table)
        if self.state is None:
            return
        if table.step == "prologue":
            table.emit("step", {"step": "prologue"})
        self._emit_state(table)

    # --- the tick (every TICK_S while waiting/late) ---
    def tick(self, table) -> None:
        self._timer = None
        try:
            if self._live is not None and self.now() >= self._live[2] and self.run is not None:
                kind = self._live[1]
                self.log(f"scene: table={table.nn} turn {kind} timed out")
                self._abandon()
                self._apply(table, self.run.on_turn_done(kind, False))
            if self.state in ("waiting", "late") and self.run is not None:
                d = table.files.dir
                scene_name = getattr(self.run, "scene_filename", SCENE)
                text = read_agent_file(d, scene_name)
                self._apply(table, self.run.on_tick(drafts_present(d), check_scene(text, self._ctx(table)), text))
        except Exception as e:                    # noqa: BLE001 -- a broken tick never ends the ticking
            self.log(f"scene: table={table.nn} tick failed: {type(e).__name__}")
        try:                                      # GIVEUP backstop: independent of what the run returned
            if self.state in ("waiting", "late") and self.now() - self._run_t0 >= self.p.giveup_s:
                self._apply(table, [State("failed"), Trace({
                    "event": "prologue", "cause_type": "prologue_failed",
                    "duration_ms": round((self.now() - self._run_t0) * 1000), "route": "fallback"})])
        except Exception as e:                    # noqa: BLE001
            self.log(f"scene: table={table.nn} giveup failed: {type(e).__name__}")
        self._arm(table)

    # --- internals ---
    def _ctx(self, table) -> RunContext:
        return RunContext(table.nn, table.language, table.files.dir, languages.skill_path(table.language))

    def _resume(self, table) -> None:
        """Hub restart: once per hook, at the table's first input. prolog.json is
        the precondition: a table without it never reached the prologue (design §6)."""
        if self._restored:
            return
        self._restored = True
        st = table.files.read_json(STATE_FILE)
        if not isinstance(st, dict) or st.get("state") not in STATES:
            return
        runs, started = st.get("runs"), st.get("started_at")
        self.runs = runs if isinstance(runs, int) and not isinstance(runs, bool) else 0
        self.started_at = started if isinstance(started, (int, float)) and not isinstance(started, bool) else None
        d, ctx, state = table.files.dir, self._ctx(table), st["state"]
        if state == "ready":
            n = st.get("version")
            if isinstance(n, int) and n >= 1 and snapshot_path(d, n).is_file():
                self.state, self.version = "ready", n
                self.prologue = render_scene(read_agent_file(d, snapshot_path(d, n).name), ctx)
                self._enter(table)
                self._announce(table, n)
                return
            state = "waiting"                     # the frozen copy is gone: an interrupted run
        if state == "failed":
            self.state = "failed"
            self._enter(table)
            return
        if check_scene(read_agent_file(d, SCENE), ctx) is not None:
            self.state = "waiting"
            self._enter(table)
            self._on_state(table, State("ready"))
            return
        self._start(table, cause=None, cause_type=None, t_input=self.wall())

    def _enter(self, table, cause: Optional[str] = None) -> None:
        if table.step != "feedback":              # the closing step is the operator's; never left from here
            table.enter_step("prologue", cause)

    def _start(self, table, *, cause: Optional[str], cause_type: Optional[str], t_input: float) -> None:
        self._abandon()
        self.runs += 1
        self.state, self.version, self.prologue = "waiting", 0, None
        self.started_at = t_input
        self._enter(table, cause)
        self._emit_state(table, cause=cause, cause_type=cause_type, t_input=t_input)   # the <= 0.3 s reply
        self._persist(table, ended_at=None)
        self._run_t0 = self.now()
        self._run_id += 1
        try:
            self.run = self.run_factory(self.p, self.now, self._ctx(table))
            self._apply(table, self.run.start())
        except Exception as e:                    # noqa: BLE001 -- a run that fails to start still ends (backstop)
            self.log(f"scene: table={table.nn} run start failed: {type(e).__name__}")
        finally:
            self._arm(table)

    def _payload(self) -> dict:
        out = {"state": self.state, "version": self.version}
        if self.state == "ready" and self.prologue is not None:
            out["prologue"] = self.prologue
        # MUST 6 (GP finding 30): threaded through so table.js's
        # prologueSeenKey() can tell a real desk reset (a fresh SceneHook, a new
        # started_at) apart from a reconnect within the same run (same started_at) --
        # additive, absent before the first _start() ever ran.
        if self.started_at is not None:
            out["started_at"] = self.started_at
        return out

    def _emit_state(self, table, *, cause: Optional[str] = None, cause_type: Optional[str] = None,
                    t_input: Optional[float] = None) -> None:
        payload = self._payload()
        if self.state in ("waiting", "late"):
            # fb 289: the writing scene cycles through this table's wall terms -- additive,
            # read-only file reads, no model call; a broken read only drops the list.
            try:
                payload["wall_terms"] = wall_terms(table.files.dir, table.nn)
            except Exception as e:                # noqa: BLE001 -- the scene state itself must still go out
                self.log(f"scene: table={table.nn} wall_terms failed: {type(e).__name__}")
        table.emit("scene_state", payload, cause=cause, cause_type=cause_type, t_input=t_input)

    def _apply(self, table, effects) -> None:
        refused = False                           # a ready that was not applied leaves no trace row
        for e in effects:
            if isinstance(e, WriteInput):
                write_input(self._ctx(table), self.p)
            elif isinstance(e, SnapshotScene):
                self._snapshot(table, e.source)
            elif isinstance(e, SendTurn):
                self._send(table, e)
            elif isinstance(e, RunEditor):
                self._run_editor(table, e)
            elif isinstance(e, ReadDrafts):
                self._read_drafts(table, e)
            elif isinstance(e, RunSelectEditor):
                self._run_select_editor(table, e)
            elif isinstance(e, RunPairwise):
                self._run_pairwise(table, e)
            elif isinstance(e, CopyDraftToScene):
                self._copy_draft_to_scene(table, e.draft_id)
            elif isinstance(e, ReadPremises):
                self._read_premises(table)
            elif isinstance(e, RunPremiseCheck):
                self._run_premise_check(table, e)
            elif isinstance(e, WriteGenreWahl):
                self._write_genre_wahl(table, e.text)
            elif isinstance(e, RunCodePipeline):
                self._run_code_pipeline(table, e)
            elif isinstance(e, State):
                if self._on_state(table, e) is False:
                    refused = True
            elif isinstance(e, Trace):
                row = dict(e.row)
                if row.get("cause_type") in ("prologue_ready", "prologue_failed"):
                    row.update(self._trace_genres(table))
                if not (refused and row.get("cause_type") == "prologue_ready"):
                    self._trace(table, row)

    def _snapshot(self, table, source: str = SCENE) -> int:
        """Copy `source` (szene.md, or szene-revise.md once a revision is being
        evaluated) if non-empty and different from the newest snapshot; return
        the N that holds the current text (0: nothing to copy)."""
        d = table.files.dir
        text = read_agent_file(d, source)
        if not text.strip():
            return 0
        nums = snapshot_numbers(d)
        if nums and read_agent_file(d, snapshot_path(d, nums[-1]).name) == text:
            return nums[-1]
        return write_snapshot(d, text)

    def _trace_genres(self, table) -> dict:
        """`genre1`/`genre2`: the stoffentwickler's two
        choices, read from the draft files' own `genre:` front matter --
        the latency log's token filter cannot carry a list, so each
        draft gets its own slug field (prologue_editor.genre_slug)."""
        d = table.files.dir
        out: dict = {}
        for i, name in enumerate(DRAFT_FILES, 1):
            parsed = prologue_check.parse(read_agent_file(d, name))
            slug = prologue_editor.genre_slug(parsed.meta.get("genre")) if parsed is not None else ""
            if slug:
                out[f"genre{i}"] = slug
        return out

    def _on_state(self, table, e: State) -> Optional[bool]:
        """False: a `ready` that was refused (no usable szene.md)."""
        if e.state == "ready":
            n = self._snapshot(table, e.detail.get("source", SCENE))
            if n == 0:
                self.log(f"scene: table={table.nn} ready without a usable szene.md ignored")
                return False
            self.state, self.version = "ready", n
            self.prologue = render_scene(read_agent_file(table.files.dir, snapshot_path(table.files.dir, n).name),
                                         self._ctx(table))
            self._finish(table)
            self._emit_state(table)
            self._announce(table, n)
        elif e.state == "failed":
            self.state, self.version, self.prologue = "failed", 0, None
            self._finish(table)
            self._emit_state(table)
        elif e.state in STATES:                   # waiting | late
            self.state = e.state
            self._persist(table, ended_at=None)
            self._emit_state(table)

    def _finish(self, table) -> None:
        self._abandon()
        self._disarm()
        self._persist(table, ended_at=self.wall())

    def _announce(self, table, n: int) -> None:
        """After the snapshot exists, every listener hears `ready`."""
        for listener in list(getattr(table, "listeners", [])):
            try:
                listener.on_scene_ready(table, n)
            except Exception as e:                # noqa: BLE001 -- one listener never costs the others
                self.log(f"scene: table={table.nn} on_scene_ready {type(listener).__name__} failed: "
                         f"{type(e).__name__}")

    def _persist(self, table, *, ended_at: Optional[float]) -> None:
        table.files.write_json(STATE_FILE, {
            "schema": 1, "state": self.state, "version": self.version, "runs": self.runs,
            "started_at": self.started_at, "ended_at": ended_at,
            "source": snapshot_path(table.files.dir, self.version).name if self.state == "ready" else None})

    def _trace(self, table, row: dict) -> None:
        row = dict(row)
        event, cause_type = row.pop("event", "prologue"), row.pop("cause_type", None)
        if cause_type:
            table.latency.record(event, cause_type=cause_type, t_emit=self.wall(), t_input=self.started_at, **row)

    # --- agent turns: one daemon thread per turn, result posted back to the loop ---
    def _send(self, table, turn: SendTurn) -> None:
        if self._live is not None:                # never more than one turn per table
            self.log(f"scene: table={table.nn} turn refused (one at a time)")
            run = self.run
            self.post(lambda: run is self.run and self._apply(table, run.on_turn_done(turn.kind, False)))
            return
        self._gen += 1
        gen = self._gen
        self._live = (gen, turn.kind, self.now() + turn.timeout_s)
        self._pending_table = table
        threading.Thread(target=self._run_turn, args=(table.nn, gen, turn), daemon=True,
                         name=f"scene-{table.nn}").start()

    def _run_turn(self, nn: str, gen: int, turn: SendTurn) -> None:
        ok = False
        try:
            if self.port is None:
                raise RuntimeError("no agent configured")
            session = self._session_for(nn)
            last = None
            for ev in self.port.send_turn(session, turn.text, model=turn.model):
                last = ev.kind
                if ev.kind == "failed":
                    break
            ok = last == "done"
        except Exception as e:                    # noqa: BLE001 -- a failed turn is a result, not a crash
            self.log(f"scene: table={nn} turn {turn.kind} failed: {type(e).__name__}")
        try:
            self.post(lambda: self._turn_done(gen, turn.kind, ok))
        except RuntimeError:
            pass                                  # the hub loop is gone (shutdown)

    def _session_for(self, nn: str):
        with self._session_lock:
            if self.session is None:
                self.session = self.port.open_session(f"tisch-{nn}", "")
            return self.session

    def _turn_done(self, gen: int, kind: str, ok: bool) -> None:
        if self._live is None or self._live[0] != gen:
            return                                # an abandoned turn: its result is discarded
        self._live = None
        if self.run is not None and self.state in ("waiting", "late"):
            self._apply(self._pending_table, self.run.on_turn_done(kind, ok))

    # --- the editor round: a network call, same "own thread, post the result back" shape
    # as a turn, but through on_editor_done rather than on_turn_done -- it is not a turn
    # sent to the table agent, the port never sees it.
    def _run_editor(self, table, effect: RunEditor) -> None:
        run_id = self._run_id
        threading.Thread(target=self._run_editor_thread, args=(table, run_id, effect), daemon=True,
                         name=f"scene-editor-{table.nn}").start()

    def _run_editor_thread(self, table, run_id: int, effect: RunEditor) -> None:
        try:
            outcome = self.editor.run(effect.question_ids, effect.prologue_text, effect.genre,
                                      timeout_s=effect.timeout_s, language=table.language)
        except Exception as e:                    # noqa: BLE001 -- the editor must never crash the run
            self.log(f"scene: table={table.nn} editor round failed: {type(e).__name__}")
            outcome = EditorOutcome(skipped=f"error_{type(e).__name__}")
        try:
            self.post(lambda: self._editor_done(table, run_id, outcome))
        except RuntimeError:
            pass                                  # the hub loop is gone (shutdown)

    def _editor_done(self, table, run_id: int, outcome) -> None:
        if run_id != self._run_id or self.run is None or self.state not in ("waiting", "late"):
            return                                 # a stale round from an abandoned/restarted run
        self._apply(table, self.run.on_editor_done(outcome))

    # --- scope update 7: draft selection moves to the editor round + code ------------------
    def _read_drafts(self, table, effect: ReadDrafts) -> None:
        """Local file reads only (no network) -- performed inline, same as `SnapshotScene`,
        so its result chains straight into the next effect batch."""
        d = table.files.dir
        texts = {i: read_agent_file(d, DRAFT_FILES[i - 1]) for i in effect.draft_ids}
        self._apply(table, self.run.on_drafts_read(texts))

    def _copy_draft_to_scene(self, table, draft_id: int) -> None:
        """CODE writes `szene.md` with the selected draft's own content, verbatim --
        the table agent never wrote this file for a code-picked draft."""
        d = table.files.dir
        text = read_agent_file(d, DRAFT_FILES[draft_id - 1])
        target = d / SCENE
        tmp = target.with_name(f".{target.name}.tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, target)

    # --- the premise step, ahead of "dispatch" --------------------------
    def _read_premises(self, table) -> None:
        """Local file read only (no network), same style as `_read_drafts`."""
        text = read_agent_file(table.files.dir, PREMISES_FILE)
        self._apply(table, self.run.on_premises_read(text))

    def _run_premise_check(self, table, effect: RunPremiseCheck) -> None:
        run_id = self._run_id
        threading.Thread(target=self._run_premise_check_thread, args=(table, run_id, effect), daemon=True,
                         name=f"scene-premise-{table.nn}").start()

    def _run_premise_check_thread(self, table, run_id: int, effect: RunPremiseCheck) -> None:
        try:
            material = table.files.read_json("prolog-eingabe.json", {}) or {}
            outcome = self.premise_checker.run(effect.premises_text, material, language=table.language,
                                               timeout_s=effect.timeout_s)
        except Exception as e:                    # noqa: BLE001 -- the checker must never crash the run
            self.log(f"scene: table={table.nn} premise check failed: {type(e).__name__}")
            outcome = PremiseCheckOutcome(skipped=f"error_{type(e).__name__}")
        try:
            self.post(lambda: self._premise_check_done(table, run_id, outcome))
        except RuntimeError:
            pass                                  # the hub loop is gone (shutdown)

    def _premise_check_done(self, table, run_id: int, outcome) -> None:
        if run_id != self._run_id or self.run is None or self.state not in ("waiting", "late"):
            return                                 # a stale round from an abandoned/restarted run
        self._apply(table, self.run.on_premise_check_done(outcome))

    def _write_genre_wahl(self, table, text: str) -> None:
        """CODE writes `genre-wahl.md` from the checker's chosen pair -- the
        table agent no longer picks the two genres itself."""
        target = table.files.dir / GENRE_WAHL_FILE
        tmp = target.with_name(f".{target.name}.tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, target)

    # --- the fixed-code orchestrator's one pipeline effect ------------
    def _run_code_pipeline(self, table, effect: RunCodePipeline) -> None:
        run_id = self._run_id
        threading.Thread(target=self._run_code_pipeline_thread, args=(table, run_id, effect), daemon=True,
                         name=f"scene-pipeline-{table.nn}").start()

    def _run_code_pipeline_thread(self, table, run_id: int, effect: RunCodePipeline) -> None:
        try:
            pipeline = getattr(self.run, "pipeline", None)
            if pipeline is not None:
                outcome = pipeline(self._ctx(table), self.p, trace=self._call_trace)
            else:
                outcome = prologue_orchestrator.run_pipeline(self._ctx(table), self.p)
        except Exception as e:                # noqa: BLE001 -- the pipeline must never crash the run
            self.log(f"scene: table={table.nn} code pipeline failed: {type(e).__name__}")
            outcome = PipelineOutcome(ready=False, reason=f"error_{type(e).__name__}")
        try:
            self.post(lambda: self._code_pipeline_done(table, run_id, outcome))
        except RuntimeError:
            pass                                # the hub loop is gone (shutdown)

    def _code_pipeline_done(self, table, run_id: int, outcome) -> None:
        if run_id != self._run_id or self.run is None or self.state not in ("waiting", "late"):
            return                              # a stale pipeline from an abandoned/restarted run
        self._apply(table, self.run.on_pipeline_done(outcome))

    def _run_select_editor(self, table, effect: RunSelectEditor) -> None:
        run_id = self._run_id
        threading.Thread(target=self._run_select_editor_thread, args=(table, run_id, effect), daemon=True,
                         name=f"scene-select-{table.nn}").start()

    def _run_select_editor_thread(self, table, run_id: int, effect: RunSelectEditor) -> None:
        try:
            outcome = self.editor.run_selection(effect.drafts, timeout_s=effect.timeout_s,
                                                language=table.language)
        except Exception as e:                    # noqa: BLE001 -- the editor must never crash the run
            self.log(f"scene: table={table.nn} selection round failed: {type(e).__name__}")
            outcome = SelectionOutcome(by_draft={i: EditorOutcome(skipped=f"error_{type(e).__name__}")
                                                 for i, _, _ in effect.drafts})
        try:
            self.post(lambda: self._select_editor_done(table, run_id, outcome))
        except RuntimeError:
            pass                                  # the hub loop is gone (shutdown)

    def _select_editor_done(self, table, run_id: int, outcome) -> None:
        if run_id != self._run_id or self.run is None or self.state not in ("waiting", "late"):
            return
        self._apply(table, self.run.on_select_editor_done(outcome))

    def _run_pairwise(self, table, effect: RunPairwise) -> None:
        run_id = self._run_id
        threading.Thread(target=self._run_pairwise_thread, args=(table, run_id, effect), daemon=True,
                         name=f"scene-pair-{table.nn}").start()

    def _run_pairwise_thread(self, table, run_id: int, effect: RunPairwise) -> None:
        try:
            outcome = self.editor.run_pairwise(effect.draft_a, effect.text_a, effect.genre_a,
                                               effect.draft_b, effect.text_b, effect.genre_b,
                                               timeout_s=effect.timeout_s, language=table.language)
        except Exception as e:                    # noqa: BLE001 -- the editor must never crash the run
            self.log(f"scene: table={table.nn} pairwise round failed: {type(e).__name__}")
            outcome = PairwiseOutcome(draft_a=effect.draft_a, draft_b=effect.draft_b,
                                      skipped=f"error_{type(e).__name__}")
        try:
            self.post(lambda: self._pairwise_done(table, run_id, outcome))
        except RuntimeError:
            pass                                  # the hub loop is gone (shutdown)

    def _pairwise_done(self, table, run_id: int, outcome) -> None:
        if run_id != self._run_id or self.run is None or self.state not in ("waiting", "late"):
            return
        self._apply(table, self.run.on_pairwise_done(outcome))

    def _abandon(self) -> None:
        if self._live is None:
            return
        self._live = None
        if self.port is not None and self.session is not None:
            try:
                self.port.stop(self.session)
            except Exception as e:                # noqa: BLE001
                self.log(f"scene: stop failed: {type(e).__name__}")

    def _arm(self, table) -> None:
        if self._timer is None and self.state in ("waiting", "late"):
            self._timer = self.call_later(self.p.tick_s, lambda: self.tick(table))

    def _disarm(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def close(self) -> None:
        """Table.close(): a run still waiting/late must not keep ticking against
        a table whose files may already be gone (its temp dir removed, a hub
        restart elsewhere) -- that is how one leftover timer started failing
        unrelated later runs in the simulator tests."""
        self._disarm()
