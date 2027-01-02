# CoThinker — plugins/write_text: text writing, first user: the one-day prologue
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `write-text` block (ADR 0008). `mode = "prologue"` (config `mode`, the default) is the prologue of the one-day
format: from the table's setting, terms and condensed bullets it has the writer agent write one
short scene, runs the editor round, and keeps the phones informed while it waits.

Consumes `phase` (the table is in the prologue phase, config `phase`, default `6`; leaving it
backwards, config `previous_phase`, default `5`, abandons a run still in flight; the run starts
once there is material to write from), `block_output`
carrying `setting` (the setting questions with their answers), `terms` and `condensed` (person ->
bullets) and `action` on the intent `write-text:scene_state` with `{"name": "write_scene"}`.
Emits the view intent `write-text:scene_state` (kind `status`): `{"state": "waiting" | "late" |
"ready" | "failed", "version", "prologue"?, "started_at"?, "wall_terms"?}`.

The run itself is `prologue/scene.py`'s `SceneHook`, ported as it last ran, driven here through
a small table adapter (`_TableAdapter`) instead of the previous hub. The block's files live in
`ctx.session_dir/tisch-<table>/`; the table agent writes `szene.md` and `entwurf-*.md` there, the
block only reads them and writes its own snapshots and `prolog.json`.

Tools (read-only, `tools.py`): `pick_questions(genre)` and `collect_answers(scene_filename, answers)`,
exposed to the writer agent over the session's MCP server.

`mode = "long"` is the long format (`long/`): scene text and stage script from the confirmed
scene cards, revision, shortening, acceptance per language, script notes and the stage card;
see `long/__init__.py` for its tools, events and config (`chat_text_is_script`, `change_in_chat`,
`bilingual`, `writer_model`, ...). The prologue's behaviour is unchanged.

Config: `table` (two digits, default the session folder's own name, else `01`), `language` (default the session's), `params`
(`PrologueParams` overrides), `phase`, `previous_phase`.
"""
from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent, ToolSpec
from shared.surface import ViewIntent

from .long import LongFormat
from .prologue.prologue_seam import PrologueParams
from .prologue.scene import SceneHook
from .prologue.table_files import TableFiles
from .tools import tool_specs

__all__ = ["WriteTextPlugin", "make_plugin", "mode"]

mode = "prologue"

SCENE_INTENT = "write-text:scene_state"
SUPPORTED_MODES = ("prologue", "long")


class _Later:
    """`call_later` handle: a daemon timer whose callback runs under the block's lock."""

    def __init__(self, delay: float, fn: Callable[[], None], run: Callable[[Callable[[], None]], None]) -> None:
        self._timer = threading.Timer(delay, lambda: run(fn))
        self._timer.daemon = True
        self._timer.start()

    def cancel(self) -> None:
        self._timer.cancel()


class _Latency:
    def __init__(self, trace: Optional[Callable[[str, Mapping], None]]) -> None:
        self._trace = trace

    def record(self, event: str, **fields) -> None:
        if self._trace is not None:
            self._trace(event, fields)


class _TableAdapter:
    """The slice of the previous hub's table object `SceneHook` uses."""

    def __init__(self, block_id: str, nn: str, language: str, files: TableFiles, ctx: PluginContext) -> None:
        self.nn, self.language, self.files = nn, language, files
        self.step: Optional[str] = None
        self.listeners: list = []
        self.last_button_recv: Optional[float] = None
        self.latency = _Latency(ctx.trace)
        self._block_id, self._ctx = block_id, ctx

    def emit(self, kind: str, payload: Mapping, cause=None, cause_type=None, t_input=None) -> None:
        if kind != "scene_state":      # the step reaches the phones through the phase bar
            return
        self._ctx.emit(ViewIntent(id=SCENE_INTENT, block=self._block_id, kind="status", audience="room",
                                  payload=dict(payload)))

    def enter_step(self, step: str, cause=None) -> None:
        self.step = step


class WriteTextPlugin:
    id = "write-text"
    api_version = PLUGIN_API_VERSION
    mode = mode

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._lock = threading.RLock()
        self._depth = 0                 # handlers running; a result posted meanwhile waits for them
        self._deferred: list = []
        self._table: Optional[_TableAdapter] = None
        self._hook: Optional[SceneHook] = None
        self._phase = "6"
        self._previous_phase = "5"
        self._resumed = False
        self._in_phase = False          # the table is in the prologue phase right now
        self._material = False          # setting, terms or condensed bullets have arrived
        self.long: Optional[LongFormat] = None      # set in `mode = "long"`

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        wanted = str(config.get("mode", mode))
        if wanted not in SUPPORTED_MODES:
            raise ValueError(f"write-text: unsupported mode {wanted!r}")
        self._ctx = ctx
        self.mode = wanted
        if wanted == "long":
            self.long = LongFormat()
            self.long.start(ctx, config)
            return
        self._phase = str(config.get("phase", "6"))
        self._previous_phase = str(config.get("previous_phase", "5"))
        folder = Path(ctx.session_dir).name
        nn = str(config.get("table") or (folder if re.fullmatch(r"\d{2}", folder) else "01"))
        language = str(config.get("language") or ctx.language)
        files = TableFiles(ctx.session_dir, nn)
        self._table = _TableAdapter(self.id, nn, language, files, ctx)
        params = PrologueParams(**dict(config.get("params") or {}))
        trace = ctx.trace
        self._hook = SceneHook(
            ctx.agent, params, now=ctx.clock, wall=lambda: ctx.clock() * 1000.0,
            call_later=lambda delay, fn: _Later(delay, fn, self._locked),
            post=self._post, log=(lambda m: trace("log", {"message": m})) if trace else (lambda m: None))

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self.long is not None:
            return self.long.on_event(ev)
        if self._hook is None:
            return ()
        if ev.kind == "phase":
            self._locked(lambda: self._on_phase(ev.payload))
        elif ev.kind == "block_output":
            self._locked(lambda: self._on_output(ev.payload))
        elif ev.kind == "action":
            self._locked(lambda: self._on_action(ev.payload))
        return ()

    def tools(self) -> Sequence[ToolSpec]:
        """The prologue's two read-only editor tools, or the long format's six writing tools,
        reached over the session's MCP server."""
        if self.long is not None:
            return self.long.tools()
        return tool_specs(self._table.files.dir) if self._table is not None else ()

    def stop(self) -> None:
        if self.long is not None:
            return
        if self._hook is not None:
            with self._lock:
                self._hook.close()

    # --- inputs --------------------------------------------------------------------------
    def _locked(self, fn: Callable[[], None]) -> None:
        """Runs `fn` as one handler under the block's lock; results posted by run threads while a
        handler runs are applied after it, never nested inside it."""
        with self._lock:
            self._depth += 1
            try:
                fn()
            finally:
                self._depth -= 1
            while self._depth == 0 and self._deferred:
                self._locked(self._deferred.pop(0))

    def _post(self, fn: Callable[[], None]) -> None:
        with self._lock:
            if self._depth > 0:
                self._deferred.append(fn)
            else:
                self._locked(fn)

    def _resume_once(self) -> None:
        if not self._resumed:
            self._resumed = True
            self._hook.on_connect(self._table)

    def _on_phase(self, payload: Mapping[str, object]) -> None:
        to, frm = payload.get("to"), payload.get("from")
        self._in_phase = to == self._phase
        if self._in_phase:
            self._resume_once()
            self._start_when_material()
        elif frm == self._phase and to == self._previous_phase:
            self._hook.on_step_abandoned(self._table, "prologue")

    def _start_when_material(self) -> None:
        """The run starts once the table is in the prologue phase and there is material to write
        from; without any (no block has reported yet) the phase alone starts nothing."""
        if self._in_phase and self._material:
            self._hook.on_step_done(self._table, "setting")

    def _on_action(self, payload: Mapping[str, object]) -> None:
        if payload.get("intent_id") != SCENE_INTENT:
            return
        body = payload.get("payload") or {}
        name = body.get("name") if isinstance(body, Mapping) else None
        if isinstance(name, str):
            self._table.last_button_recv = (payload.get("at") or self._ctx.clock()) * 1000.0
            self._resume_once()
            self._hook.on_button(self._table, name, dict(body), payload.get("person") or None)

    def _on_output(self, payload: Mapping[str, object]) -> None:
        """The material the input builder reads: setting answers, terms, condensed bullets."""
        if payload.get("from") == self.id:
            return
        files, language = self._table.files, self._table.language
        setting = payload.get("setting")
        if isinstance(setting, list):
            files.write_json("rahmen.json", {"language": language, "questions": [
                dict(q) for q in setting if isinstance(q, Mapping)]})
        terms = payload.get("terms")
        if isinstance(terms, list):
            files.write_json("begriffe.json", {"terms": [
                dict(t) if isinstance(t, Mapping) else {"term": t} for t in terms
                if isinstance(t, (str, Mapping))]})
        condensed = payload.get("condensed")
        if isinstance(condensed, Mapping):
            final = {f"c{i}": {"person": person, "bullets": list(bullets)}
                     for i, (person, bullets) in enumerate(condensed.items(), 1)
                     if isinstance(person, str) and isinstance(bullets, (list, tuple))}
            files.write_json("stichpunkte.json", {"final": final})
        if any(isinstance(payload.get(k), (list, Mapping)) for k in ("setting", "terms", "condensed")):
            self._material = True
            self._start_when_material()


def make_plugin() -> WriteTextPlugin:
    return WriteTextPlugin()
