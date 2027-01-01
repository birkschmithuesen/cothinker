#!/usr/bin/env python3
# CoThinker — prologue: the profile-orchestrated path
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`ProfileOrchestratedRun`: the NEW prologue path's sequencer, selected by
`COTHINKER_PROLOGUE_PATH=profiles` (scene.py's `make_run`, default
stays `legacy` -- `prologue_run.py`'s `PrologueRun` -- until this
path passes the sim).

Where `PrologueRun` drives dispatch/pick/fallback/repair/editor/revise as
many separate turns (CODE decides every step), this Run sends exactly ONE
turn to the main profile ("write the prologue for table NN") and
waits for `szene.md` to become usable. The whole dispatch
(`stoffentwickler`) / premise-check (`lektor`) / draft (2x `writer`) /
check-script / editor (`lektor` per question) / count-script / revise
(`writer`) / recheck loop runs INSIDE that one turn, driven by the skill
at `SKILL_PATH` via `delegate_task(rolle=...)` -- invisible to this
module, which only waits for the file and ships whatever the skill
produced (no outer repair/retry turn: the quality loop already ran).

Pure: no I/O, no clock of its own, `now()` injected -- same shape as
`prologue_run.py`'s `PrologueRun`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, Optional

from shared import instance as _instance

from plugins.write_text.prologue.prologue_seam import PrologueParams, RunContext, SendTurn, SnapshotScene, State, Trace, WriteInput

# Not yet language-aware (unlike languages.skill_path): the new
# orchestration skill ships German-only for now, same gap
# prologue_editor.py's English questions have until
# prologue_editor.en.md lands.
# `prolog` is the umbrella skill (scope update 3): it owns
# the flow and the file contract, and hands every craft step to a role
# profile via `delegate_task(rolle=...)` -- it never inlines the craft
# skills' own prose (stoffentwicklung/szene-schreiben/lektorat).
def skill_path() -> Path:
    return _instance.load().profile("main") / "skills" / "prolog" / "SKILL.md"


# The main profile is a pure orchestrator now (no writing), so this one
# turn pins Opus explicitly instead of relying on the profile's shared
# `model.default`.
ORCHESTRATOR_MODEL = "claude-opus-5-5"


def __getattr__(name: str):
    # No instance resolves at import time, so
    # `SKILL_PATH` (a module attribute callers read) is lazy.
    if name == "SKILL_PATH":
        return skill_path()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

START_TEXT = (
    "Schreibe den Prolog für Tisch {table}. Folge dem Skill unter {skill_path}. "
    "Eingabe: {input_path}. Zeitbudget insgesamt: {giveup_s:.0f}s. Schreibe das Ergebnis nach "
    "{scene_path}. Antworte danach mit genau einer Zeile: done oder fallback: <Grund>"
)


class ProfileOrchestratedRun:
    """One table's prologue run over the NEW path. Implements the same
    `Run` protocol (prologue_seam.py) `PrologueRun` does, so
    `scene.py`'s `SceneHook` can hold either without caring
    which. `on_editor_done`/`on_drafts_read`/`on_select_editor_done`/
    `on_pairwise_done` are never triggered on this path (those effects
    are `PrologueRun`-only) and return [] if ever called, same as the
    stub `Run`s in the scene tests."""

    def __init__(self, params: PrologueParams, now: Callable[[], float], ctx: RunContext) -> None:
        self.p, self.now, self.ctx = params, now, ctx
        self.t0 = 0.0
        self.phase = "new"
        self.route = "profiles"
        self.done = False
        self.late_sent = False

    def _elapsed(self) -> float:
        return self.now() - self.t0

    def _start_text(self) -> str:
        return START_TEXT.format(table=self.ctx.table, skill_path=skill_path(), input_path=self.ctx.input_path,
                                 giveup_s=self.p.giveup_s, scene_path=self.ctx.scene_path)

    # ---- Run protocol ----
    def start(self) -> list:
        self.t0 = self.now()
        self.phase = "await_turn"
        return [WriteInput(), SendTurn("start", self._start_text(), self.p.giveup_s, model=ORCHESTRATOR_MODEL)]

    def on_turn_done(self, kind: str, ok: bool) -> list:
        if self.done:
            return []
        if kind != "start":
            return []
        if not ok:
            self.done = True
            return [State("failed"), self._trace("prologue_failed")]
        self.phase = "after_turn"
        return []

    def on_tick(self, drafts: set, scene, raw_text: str = "") -> list:
        if self.done:
            return []
        out: list = []
        if self.phase == "after_turn" and scene is not None:
            return self._ready(scene)
        if not self.late_sent and self._elapsed() >= self.p.late_s:
            self.late_sent = True
            out.append(State("late"))
        if self._elapsed() >= self.p.giveup_s:
            self.done = True
            out.append(State("failed"))
            out.append(self._trace("prologue_failed"))
        return out

    def on_editor_done(self, outcome) -> list:
        return []

    def on_drafts_read(self, texts: Dict[int, str]) -> list:
        return []

    def on_select_editor_done(self, outcome) -> list:
        return []

    def on_pairwise_done(self, outcome) -> list:
        return []

    # ---- internals ----
    def _ready(self, scene) -> list:
        self.done = True
        return [SnapshotScene(), State("ready"), self._trace("prologue_ready", scene)]

    def _trace(self, cause_type: str, scene=None) -> Trace:
        row = {"event": "prologue", "cause_type": cause_type, "duration_ms": round(self._elapsed() * 1000),
              "route": self.route}
        if scene is not None:
            row.update({
                "violations": len(scene.violations), "lang_mismatch": int(scene.lang_mismatch),
                "lang_checked": int(scene.lang_checked), "links_verified": scene.links_verified,
                "verbatim_unverified": scene.verbatim_unverified,
                "placeholder_leak": int("placeholder" in scene.violations or "name" in scene.violations),
                "cliche_count": scene.cliche_count, "repeat_word_count": scene.repeat_word_count,
                "over_length": scene.over_length,
            })
        return Trace(row)
