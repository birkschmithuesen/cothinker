#!/usr/bin/env python3
# CoThinker — prologue: the contract between the hub's driver and the sequencer
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The seam between the driver (scene.py) and the sequencer
(prologue_run.py).

A run is pure: no I/O, no clock of its own (it gets `now`). Its inputs are
`start()`, `on_turn_done(kind, ok)` and `on_tick(drafts, scene)`; each returns
a list of effects, which the driver performs in order:

    WriteInput()                 build prolog-eingabe.json (the input builder)
    SendTurn(kind, text, t)      one agent turn; the driver enforces timeout t
                                  (+ optional `model`: a per-request override)
    SnapshotScene()              hub copy of szene.md as szene.v<N>.md (if non-empty and changed)
    State(state, detail)         waiting | late | ready | failed
    Trace(row)                   one latency.jsonl row: tokens and numbers only

Both the driver and the sequencer import this module, so neither imports the other.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional, Protocol, Tuple

from plugins.write_text.prologue.prologue_input import BLOCK_TALK_MAX_CHARS

STATES = ("waiting", "late", "ready", "failed")
TURN_KINDS = ("premises", "dispatch", "pick", "fallback", "repair", "revise")


@dataclass(frozen=True)
class WriteInput:
    pass


@dataclass(frozen=True)
class SendTurn:
    kind: str
    text: str
    timeout_s: float
    # Do item 1: an explicit per-request model for this one
    # turn (`shared.agent.AgentPort.send_turn`'s own `model` param).
    # `None` sends no override -- the session falls back to the profile's
    # `model.default`. `ProfileOrchestratedRun` pins `claude-opus-5-5` here;
    # `PrologueRun` pins `claude-fable-5-1`, so neither depends on the
    # shared profile default for correctness.
    model: Optional[str] = None


@dataclass(frozen=True)
class SnapshotScene:
    source: str = "szene.md"          # "szene-revise.md" to snapshot the writer's revised file instead


@dataclass(frozen=True)
class ReadPremises:
    """the driver reads `praemissen.md` (the table agent's
    five premises, written by the new "premises" turn) and feeds the text
    back through `on_premises_read` -- the sequencer never reads a file
    itself, same rule as `ReadDrafts`."""
    pass


@dataclass(frozen=True)
class RunPremiseCheck:
    """ONE Opus call, FRESH context: the driver reads this
    table's own material (`prolog-eingabe.json`) itself and calls
    `prologue_premise.run_premise_check()` -- never the agent seam,
    never the table agent's session. `premises_text` is `praemissen.md`'s
    raw text, exactly as `ReadPremises` delivered it."""
    premises_text: str
    timeout_s: float


@dataclass(frozen=True)
class WriteGenreWahl:
    """CODE writes `genre-wahl.md` from the checker's chosen pair (card
    this card) -- the table agent no longer picks the two genres itself.
    `text` is already rendered (`prologue_premise.render_genre_wahl`),
    pure; the driver only performs the atomic file write."""
    text: str


@dataclass(frozen=True)
class RunEditor:
    """One editor round: `question_ids=None` asks every
    question `prologue_editor.questions_for(genre)` names (round 1); a
    tuple asks only those ids (round 2's re-ask of what failed). The
    sequencer renders `prologue_text` itself from the checked `scene` it
    already has -- the driver never reads a file for this effect."""
    round: int
    genre: Optional[str]
    question_ids: Optional[Tuple[str, ...]]
    prologue_text: str
    timeout_s: float


@dataclass(frozen=True)
class ReadDrafts:
    """scope update 7: the sequencer decided >=1 draft is
    ready to enter selection and names which ids; the driver reads
    `entwurf-<id>.md` for each (the sequencer never reads a file itself)
    and feeds the text back through `on_drafts_read`."""
    draft_ids: Tuple[int, ...]


@dataclass(frozen=True)
class RunSelectEditor:
    """One shared editor round across every draft named in `drafts`
    (`(draft_id, prologue_text, genre)` tuples) -- a single thread pool
    caps total concurrency at one `max_workers`, the same budget a lone
    draft's round already used (scope update 7 item 5). Replaces the
    table agent's old "pick" turn whenever >=1 draft exists and the
    editor is available; the driver performs it off the hub loop and
    posts the result back through `on_select_editor_done`."""
    drafts: Tuple[Tuple[int, str, Optional[str]], ...]
    timeout_s: float


@dataclass(frozen=True)
class RunPairwise:
    """The count tie-break (scope update 7 item 2): one call per order,
    (draft_a as "A", draft_b as "B") and the reverse. CODE resolves the
    winner from both orders (`prologue_editor.resolve_pairwise`), never
    the model alone."""
    draft_a: int
    text_a: str
    genre_a: Optional[str]
    draft_b: int
    text_b: str
    genre_b: Optional[str]
    timeout_s: float


@dataclass(frozen=True)
class RunCodePipeline:
    """("Speed A"): the ENTIRE deterministic pipeline
    (stoffentwickler -> premise check -> 2 parallel writer drafts ->
    per-draft check -> per-draft lektor, pipelined -> winner in code ->
    revision only if the winner has >= 1 "no" -> recheck), run inside ONE
    background thread by `prologue_orchestrator.run_pipeline()`.
    Only `CodeOrchestratedRun` emits this effect; the driver performs it
    off the hub loop and posts the result back through `on_pipeline_done`,
    same shape as `RunPremiseCheck`/`RunEditor`."""
    timeout_s: float


@dataclass(frozen=True)
class CopyDraftToScene:
    """CODE copies the selected draft's own file content into `szene.md`
    verbatim (scope update 7 item 3: "Copy the winner to szene.md") --
    no agent turn, the table agent never wrote this file for this draft
    in the first place, only `entwurf-<draft_id>.md`."""
    draft_id: int


@dataclass(frozen=True)
class State:
    state: str
    detail: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Trace:
    row: dict


@dataclass(frozen=True)
class PrologueParams:
    """The prologue's named parameters, one place. Hub flags and tests override them."""
    autostart: bool = True
    drafts: int = 2
    quote_mode: str = "paraphrase"         # the operator 2026-10-26
    interview_raw: bool = False            # K10 (the operator 2026-10-28): debug-only, off by default
    block_talk_max_chars: int = BLOCK_TALK_MAX_CHARS      # K10: a safety cap only
    setting_wait_s: float = 15.0
    tick_s: float = 2.0
    dispatch_timeout_s: float = 45.0
    # Measured at the dress rehearsal on table 01: drafts land at +222/+275 s and +298/+323 s
    # from run start (premise step included); 130 s sent every run to the
    # fallback, 300 s still lost one draft. 400 s = latest measured + buffer.
    # Selection starts as soon as both drafts are there, so this only costs time
    # when a draft is missing.
    draft_wait_s: float = 400.0
    pick_timeout_s: float = 60.0
    fallback_timeout_s: float = 120.0
    repair_timeout_s: float = 45.0
    # shifted repair_before_s/late_s/editor_before_s/giveup_s
    # all by the SAME +240.0 (= premises_timeout_s + premise_check_timeout_s
    # below, the new premise step's own worst-case budget ahead of
    # "dispatch") -- every gap between these four numbers is unchanged from
    # before the card, the whole post-dispatch timeline just starts later.
    repair_before_s: float = 450.0
    late_s: float = 390.0
    giveup_s: float = 600.0
    # ("Stufe 2"): the Lektor round. `editor_rounds < 1`
    # disables the editor entirely (ships the checked prologue as-is);
    # otherwise exactly one ask-and-possibly-revise cycle runs ("Max 1
    # Runde now" -- the handoff doc's own scope cut, llm-als-lektor.md
    # §5). `editor_timeout_s` is the per-question request budget;
    # `editor_before_s` skips the round once the run is already past it,
    # so a slow writer never pushes the whole thing past `giveup_s`.
    editor_rounds: int = 1
    editor_timeout_s: float = 45.0     # Claude via plan proxy: measured p50 6 s, max ~25 s (30.10.)
    # editor_before_s shifted +240.0 by (same shift as
    # repair_before_s/late_s/giveup_s above, the premise step's own budget
    # ahead of "dispatch") on top of the pre-shift 300.0 from c86eb11.
    editor_before_s: float = 540.0
    revise_timeout_s: float = 45.0
    # the operator 01.11.: the revision is written by a writer sub-agent (same brief and
    # examples as the drafts), measured 130-160 s per writer text. If it is not
    # back by `revise_deadline_s`, the checked original ships -- the revision
    # must never cost the whole prologue at `giveup_s`.
    revise_deadline_s: float = 570.0
    # the premise step (five premises -> one Opus checker
    # call -> code writes genre-wahl.md), sitting before "dispatch". the operator
    # measured 2026-10-30: one checker call through the plan proxy took 42s
    # wall, 12.6k input / 3.8k output tokens (a second, lighter-material
    # measurement in this environment on 2026-10-30 took 22-24s wall, 2.9k
    # input / ~2.3k output -- consistent, smaller material, faster call).
    # The premise-writing turn itself is unmeasured, estimated 60-90s
    # (card's own numbers). Both timeouts carry headroom over that.
    premises_timeout_s: float = 150.0
    premise_check_timeout_s: float = 90.0
    # Tests only: True restores the behaviour from before the premise step (start()
    # sends "dispatch" directly) so the dispatch/pick/fallback/repair state
    # machine's own acceptance tests can keep testing exactly that, in
    # isolation from the new premise step.
    skip_premises: bool = False


@dataclass(frozen=True)
class RunContext:
    table: str
    language: str
    dir: Path
    skill_path: Path

    @property
    def scene_path(self) -> Path:
        return self.dir / "szene.md"

    @property
    def revise_path(self) -> Path:
        return self.dir / "szene-revise.md"

    @property
    def input_path(self) -> Path:
        return self.dir / "prolog-eingabe.json"

    @property
    def premises_path(self) -> Path:
        return self.dir / "praemissen.md"


class Run(Protocol):
    def start(self) -> list: ...

    def on_turn_done(self, kind: str, ok: bool) -> list: ...

    def on_tick(self, drafts: set, scene, raw_text: str = "") -> list: ...

    def on_editor_done(self, outcome) -> list: ...

    # scope update 7: draft-selection moves to the editor
    # round + code. Only `PrologueRun` implements these three; the stub
    # `Run`s in the scene tests never return the effects that
    # would trigger them.
    def on_drafts_read(self, texts: Dict[int, str]) -> list: ...

    def on_select_editor_done(self, outcome) -> list: ...

    def on_pairwise_done(self, outcome) -> list: ...

    # the premise step, ahead of "dispatch". Only
    # `PrologueRun` implements these two; the stub `Run`s in
    # the scene tests never return the effects that would
    # trigger them.
    def on_premises_read(self, text: str) -> list: ...

    def on_premise_check_done(self, outcome) -> list: ...

    # the one new effect/callback the fixed-code
    # orchestrator mode needs. Only `CodeOrchestratedRun` emits
    # `RunCodePipeline` and implements this; every other `Run` never
    # receives a call here.
    def on_pipeline_done(self, outcome) -> list: ...
