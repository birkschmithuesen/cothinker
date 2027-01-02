#!/usr/bin/env python3
# CoThinker — prologue: the sequencer (dispatch/pick/fallback/repair)
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`PrologueRun`, the `Run` protocol
(prologue_seam.py) the driver (scene.py) performs.

Pure: no I/O, no clock of its own, `now()` is injected. It never reads or
writes a file itself -- the driver performs `WriteInput`/`SendTurn`/
`SnapshotScene` and feeds the result back through `on_turn_done`/`on_tick`.
Turn text comes from the instance's `content/prompts/prologue_turns.md`,
parsed once on first use (repo split 3.10: no instance resolves at import
time any more, so this can no longer happen at module load).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Optional

from shared import instance as _instance

from plugins.write_text.prologue import prologue_check as pc
from plugins.write_text.prologue import prologue_editor as ped
from plugins.write_text.prologue import prologue_premise as pp
from plugins.write_text.prologue.prologue_seam import (CopyDraftToScene, PrologueParams, ReadDrafts, ReadPremises, RunContext,
                                    RunEditor, RunPairwise, RunPremiseCheck, RunSelectEditor, SendTurn,
                                    SnapshotScene, State, Trace, WriteGenreWahl, WriteInput)

# Do item 1: this path's own table agent still writes prose
# itself (dispatch/pick/fallback/repair/revise turns), so every turn pins
# claude-fable-5-1 explicitly instead of relying on the main profile's
# shared `model.default`, which now matches the orchestrating agent's own
# identity (claude-opus-5-5) for the NEW path instead.
LEGACY_MODEL = "claude-fable-5-1"

_SECTION_RE = re.compile(r"^## (\w+)$")


def _parse_sections(text: str) -> dict:
    sections: dict = {}
    current = None
    buf: list = []
    for line in text.split("\n"):
        m = _SECTION_RE.match(line)
        if m:
            if current is not None:
                sections[current] = "\n".join(buf).strip("\n")
            current, buf = m.group(1), []
            continue
        if current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf).strip("\n")
    return sections


def _parse_kv(block: str) -> dict:
    out = {}
    for line in block.split("\n"):
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        out[key.strip()] = value.strip()
    return out


_TURN_KINDS = ("premises", "dispatch", "pick", "fallback", "repair", "revise")


def _load_turns(path: Path) -> tuple:
    sections = _parse_sections(path.read_text(encoding="utf-8"))
    return ({k: sections[k] for k in _TURN_KINDS}, _parse_kv(sections.get("reasons", "")),
            _parse_kv(sections.get("words", "")))


_BY_LANGUAGE: Optional[dict] = None


def _ensure_loaded() -> dict:
    """Parses `prologue_turns.md` (German master + any per-language sibling, same
    sibling scheme as languages.prompt_path) on first use and caches the
    result -- lazy now that no instance means `_instance.load()` can raise."""
    global _BY_LANGUAGE
    if _BY_LANGUAGE is None:
        turns_path = _instance.load().content("prompts/prologue_turns.md")
        by_language = {"de": _load_turns(turns_path)}
        for code in ("en",):
            p = turns_path.with_name(f"prologue_turns.{code}.md")
            if p.is_file():
                by_language[code] = _load_turns(p)
        _BY_LANGUAGE = by_language
    return _BY_LANGUAGE


def turns_for(language: str) -> tuple:
    """(TURNS, REASONS, WORDS) for `language`, German master as the fallback."""
    by_language = _ensure_loaded()
    return by_language.get(language, by_language["de"])


def __getattr__(name: str):
    # Repo split 3.10: no instance resolves at import time any more, so the
    # German master's own (TURNS, REASONS, _WORDS) -- still imported directly
    # by the tests -- are resolved lazily, on first access.
    if name in ("TURNS", "REASONS", "_WORDS"):
        turns, reasons, words = _ensure_loaded()["de"]
        return {"TURNS": turns, "REASONS": reasons, "_WORDS": words}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class PrologueRun:
    """One table's prologue run, `start()` to `ready`/`failed`."""

    def __init__(self, params: PrologueParams, now: Callable[[], float], ctx: RunContext) -> None:
        self.p, self.now, self.ctx = params, now, ctx
        self._turns, self._reasons, self._words = turns_for(getattr(ctx, "language", "de"))
        self.t0 = 0.0
        self.phase = "new"
        self.route = "fallback"
        self.drafts_found = 0
        self.repair_used = False
        self.late_sent = False
        self.done = False
        self._fallback_retries = 0
        # the editor round. `scene_filename` is which file
        # the driver reads each tick (szene.md, or szene-revise.md once the
        # writer is overhauling a copy of it -- never szene.md itself, so a
        # rejected revision leaves the original untouched).
        self.scene_filename = "szene.md"
        self.editor_round = 0
        self.editor_genre: Optional[str] = None
        self.editor_failed_ids: list = []
        self.editor_skip = ""
        self.editor_asked = 0
        self.editor_no = 0
        self.editor_invalid = 0
        self.editor_revised = 0
        self.editor_kept = "original"
        self.editor_ms = 0.0
        self._original_scene = None
        self._revised_scene = None
        # Scope update 7: draft selection moves to the editor round + code.
        self._pending_draft_ids: list = []
        self._pending_entries: dict = {}            # {draft_id: (prologue_text, genre)}
        self._selection_outcomes: dict = {}          # {draft_id: EditorOutcome}, once selection answered
        self._selection_answers: Optional[list] = None   # the winner's round-1 answers, reused for revise
        self.selected: Optional[int] = None
        self.selected_by: str = ""                   # "" | count | pair | single | fallback
        self.pair_inconsistent = 0
        self.per_draft_no: dict = {}
        self.per_draft_invalid: dict = {}
        # the premise step (five premises -> one Opus
        # checker call -> code writes genre-wahl.md), ahead of "dispatch".
        self.premise_count = 0
        self.premise_checker_skip = ""
        self.premise_checker_ms = 0.0
        self.premise_tokens_in = 0
        self.premise_tokens_out = 0
        self.premise_chosen_by = ""
        self.premise_keep_count = 0
        self._premise_chosen_ids: list = []
        self._premise_chosen_genres: list = []
        self._premise_conditions: list = []          # conditions_for_writer, chosen order, "" if none

    def _elapsed(self) -> float:
        return self.now() - self.t0

    def _premises_text(self) -> str:
        return self._turns["premises"].format(skill_path=self.ctx.skill_path, input_path=self.ctx.input_path,
                                        premises_path=self.ctx.premises_path)

    def _conditions_text(self) -> str:
        """The checker's `conditions_for_writer` for the two chosen premises
        (item 2: "their conditions_for_writer go into the
        writer brief for draft 1 and 2") -- "" (no sentence added) unless at
        least one condition exists, e.g. the fallback path never has any."""
        label = self._words.get("condition", "Auflage für Entwurf {n}")
        labels = [f"{label.format(n=i)}: {c}" for i, c in enumerate(self._premise_conditions, 1) if c]
        return (" " + " ".join(labels)) if labels else ""

    def _dispatch_text(self) -> str:
        return self._turns["dispatch"].format(skill_path=self.ctx.skill_path, input_path=self.ctx.input_path,
                                        drafts=self.p.drafts, conditions=self._conditions_text())

    @staticmethod
    def _premise_id_num(pid) -> int:
        return int(pid) if isinstance(pid, str) and pid.isdigit() else 0

    def _pick_text(self, draft_ids) -> str:
        paths = ", ".join(str(self.ctx.dir / f"entwurf-{n}.md") for n in sorted(draft_ids))
        return self._turns["pick"].format(skill_path=self.ctx.skill_path, draft_paths=paths,
                                    scene_path=self.ctx.scene_path)

    def _fallback_text(self) -> str:
        return self._turns["fallback"].format(skill_path=self.ctx.skill_path, input_path=self.ctx.input_path,
                                        scene_path=self.ctx.scene_path)

    def _repair_text(self, violations) -> str:
        reasons = " ".join(self._reasons[v] for v in violations if v in self._reasons)
        return self._turns["repair"].format(scene_path=self.ctx.scene_path, reasons=reasons, skill_path=self.ctx.skill_path)

    def _revise_text(self, recommendations: str) -> str:
        return self._turns["revise"].format(scene_path=self.ctx.scene_path, recommendations=recommendations,
                                      skill_path=self.ctx.skill_path, revise_path=self.ctx.revise_path)

    # ---- Run protocol ----
    def start(self) -> list:
        self.t0 = self.now()
        if self.p.drafts <= 1:
            self.phase, self.route = "await_turn", "fallback"
            return [WriteInput(), SnapshotScene(),
                   SendTurn("fallback", self._fallback_text(), self.p.fallback_timeout_s, model=LEGACY_MODEL)]
        if self.p.skip_premises:
            self.phase = "await_dispatch"
            return [WriteInput(), SendTurn("dispatch", self._dispatch_text(), self.p.dispatch_timeout_s, model=LEGACY_MODEL)]
        self.phase = "await_premises"
        return [WriteInput(), SendTurn("premises", self._premises_text(), self.p.premises_timeout_s, model=LEGACY_MODEL)]

    def on_turn_done(self, kind: str, ok: bool) -> list:
        if self.done:
            return []
        if kind == "premises":
            if ok:
                self.phase = "await_premises_read"
                return [ReadPremises()]
            # The agent never finished writing praemissen.md: skip the
            # checker and code-written genre-wahl.md entirely -- the
            # dispatch turn's own SKILL.md section falls back to the
            # agent choosing its own genre when genre-wahl.md is absent.
            self.premise_checker_skip = "turn_failed"
            self.phase = "await_dispatch"
            return [SendTurn("dispatch", self._dispatch_text(), self.p.dispatch_timeout_s, model=LEGACY_MODEL)]
        if kind == "dispatch":
            if ok:
                self.phase = "wait_drafts"
                return []
            self.phase, self.route = "await_turn", "fallback"
            return [SnapshotScene(), SendTurn("fallback", self._fallback_text(), self.p.fallback_timeout_s, model=LEGACY_MODEL)]
        if kind in ("pick", "fallback"):
            if ok:
                self.phase = "after_turn"
                return []
            return self._retry_or_wait()
        if kind == "repair":
            self.phase = "after_repair"
            return []
        if kind == "revise":
            self.phase = "after_revise"
            return []
        return []

    def on_tick(self, drafts: set, scene, raw_text: str = "") -> list:
        if self.done:
            return []
        out: list = []
        if self.phase == "wait_drafts":
            out += self._tick_wait_drafts(drafts)
        elif self.phase == "after_turn":
            out += self._finish(scene, raw_text) if scene is not None else self._retry_or_wait()
        elif self.phase == "after_repair":
            out += self._after_repair(scene, raw_text) if scene is not None else self._retry_or_wait()
        elif self.phase == "after_revise":
            if scene is not None:
                out += self._after_revise(scene)
            elif self._elapsed() >= self.p.revise_deadline_s and self._original_scene is not None:
                self.editor_skip = "revise_late"
                out += self._ready(self._original_scene)
        if not self.done and not self.late_sent and self._elapsed() >= self.p.late_s:
            self.late_sent = True
            out.append(State("late"))
        if not self.done and self._elapsed() >= self.p.giveup_s:
            self.done = True
            out.append(State("failed"))
            out.append(self._trace("prologue_failed"))
        return out

    def on_editor_done(self, outcome) -> list:
        if self.done:
            return []
        self.editor_ms += getattr(outcome, "ms", 0.0) or 0.0
        answers = list(getattr(outcome, "answers", None) or [])
        skipped = getattr(outcome, "skipped", None)
        if self.editor_round == 1:
            # The headline counts (card's trace fields) describe this first ask;
            # round 2 only re-asks what failed and must not overwrite them.
            summary = ped.summarize(answers)
            self.editor_asked, self.editor_no, self.editor_invalid = (
                summary["asked"], summary["no"], summary["invalid"])
            if skipped:
                self.editor_skip = skipped
                return self._ready(self._original_scene)
            no_answers = [a for a in answers if a.status == "no"]
            if not no_answers:
                return self._ready(self._original_scene)
            self.editor_failed_ids = [a.question_id for a in no_answers]
            self.scene_filename = "szene-revise.md"
            self.phase = "await_turn"
            return [SnapshotScene(), SendTurn("revise", self._revise_text(ped.recommendations_text(answers)),
                                              self.p.revise_timeout_s, model=LEGACY_MODEL)]
        # round 2: the re-ask of what failed, on the revised text (handoff doc Teil C /
        # llm-als-lektor.md §5: keep the revision only if it did not make things worse).
        if skipped:
            self.editor_skip = skipped
            return self._ready(self._original_scene)
        no_after = sum(1 for a in answers if a.status == "no")
        if no_after <= len(self.editor_failed_ids):
            self.editor_revised, self.editor_kept = 1, "revised"
            return self._ready(self._revised_scene, source="szene-revise.md")
        return self._ready(self._original_scene)

    # ---- the premise step, ahead of "dispatch" --------------------------
    def on_premises_read(self, text: str) -> list:
        if self.done:
            return []
        premises = pp.parse_premises(text)
        self.premise_count = len(premises)
        if not premises:
            self.premise_checker_skip = "no_premises"
            self.phase = "await_dispatch"
            return [SendTurn("dispatch", self._dispatch_text(), self.p.dispatch_timeout_s, model=LEGACY_MODEL)]
        self.phase = "await_premise_check"
        return [RunPremiseCheck(premises_text=text, timeout_s=self.p.premise_check_timeout_s)]

    def on_premise_check_done(self, outcome) -> list:
        if self.done:
            return []
        self.premise_checker_ms = getattr(outcome, "ms", 0.0) or 0.0
        self.premise_tokens_in = getattr(outcome, "tokens_in", 0) or 0
        self.premise_tokens_out = getattr(outcome, "tokens_out", 0) or 0
        premises = getattr(outcome, "premises", None) or []
        self.premise_count = len(premises)
        skip = getattr(outcome, "skipped", None)
        if skip:
            self.premise_checker_skip = skip
        choice = pp.choose_pair(premises, getattr(outcome, "ranking", None))
        self.premise_chosen_by = choice.by
        self.premise_keep_count = choice.keep_count
        self.phase = "await_dispatch"
        if len(choice.chosen) < 2:
            if not self.premise_checker_skip:
                self.premise_checker_skip = "insufficient_premises"
            return [SendTurn("dispatch", self._dispatch_text(), self.p.dispatch_timeout_s, model=LEGACY_MODEL)]
        self._premise_chosen_ids = [self._premise_id_num(c.id) for c in choice.chosen]
        self._premise_chosen_genres = [ped.genre_slug(c.genre) for c in choice.chosen]
        self._premise_conditions = pp.chosen_conditions(choice.chosen, getattr(outcome, "ranking", None))
        return [WriteGenreWahl(pp.render_genre_wahl(choice.chosen)),
               SendTurn("dispatch", self._dispatch_text(), self.p.dispatch_timeout_s, model=LEGACY_MODEL)]

    # ---- internals ----
    def _tick_wait_drafts(self, drafts: set) -> list:
        n = len(drafts)
        if n >= self.p.drafts:
            return self._enter_selection(drafts)
        if self._elapsed() < self.p.draft_wait_s:
            return []
        self.drafts_found = n
        if drafts:
            return self._enter_selection(drafts)
        self.route, self.phase = "fallback", "await_turn"
        return [SnapshotScene(), SendTurn("fallback", self._fallback_text(), self.p.fallback_timeout_s, model=LEGACY_MODEL)]

    # ---- scope update 7: draft selection moves to the editor round + code -----------------
    def _degrade_to_pick(self, drafts) -> list:
        """The OLD "pick" turn, unchanged -- the fallback path whenever code-driven
        selection cannot run (editor disabled/late/unreachable, or no content)."""
        self.selected_by = "fallback"
        self.route, self.phase = "pick", "await_turn"
        return [SnapshotScene(), SendTurn("pick", self._pick_text(drafts), self.p.pick_timeout_s, model=LEGACY_MODEL)]

    def _enter_selection(self, drafts: set) -> list:
        self.drafts_found = len(drafts)
        if self.p.editor_rounds < 1 or self._elapsed() >= self.p.editor_before_s:
            self.editor_skip = "disabled" if self.p.editor_rounds < 1 else "late"
            return self._degrade_to_pick(drafts)
        self._pending_draft_ids = sorted(drafts)
        self.phase = "await_drafts_read"
        return [ReadDrafts(tuple(self._pending_draft_ids))]

    def on_drafts_read(self, texts: dict) -> list:
        if self.done:
            return []
        entries: list = []
        for i in self._pending_draft_ids:
            parsed = pc.parse((texts or {}).get(i, ""))
            if parsed is None:
                continue
            text = ped.render_prologue_text(parsed)
            genre = (parsed.meta or {}).get("genre") or None
            entries.append((i, text, genre))
            self._pending_entries[i] = (text, genre)
        if not entries:
            self.editor_skip = "no_content"
            return self._degrade_to_pick(set(self._pending_draft_ids))
        self.route = "select"
        self.phase = "await_select_editor"
        return [RunSelectEditor(drafts=tuple(entries), timeout_s=self.p.editor_timeout_s)]

    def on_select_editor_done(self, outcome) -> list:
        if self.done:
            return []
        self.editor_ms += getattr(outcome, "ms", 0.0) or 0.0
        by_draft = getattr(outcome, "by_draft", None) or {}
        skip = next((o.skipped for o in by_draft.values() if o.skipped), None)
        if skip:
            self.editor_skip = skip
            return self._degrade_to_pick(set(self._pending_draft_ids))
        self._selection_outcomes = by_draft
        ids = sorted(by_draft.keys())
        for i in ids:
            self.per_draft_no[i] = sum(1 for a in by_draft[i].answers if a.status == "no")
            self.per_draft_invalid[i] = sum(1 for a in by_draft[i].answers if a.status == "invalid")
        if len(ids) == 1:
            winner = ids[0]
            self.selected_by = "single"
            return self._finish_selection(winner, by_draft[winner].answers)
        id_a, id_b = ids
        if self.per_draft_no[id_a] != self.per_draft_no[id_b]:
            winner = id_a if self.per_draft_no[id_a] < self.per_draft_no[id_b] else id_b
            self.selected_by = "count"
            return self._finish_selection(winner, by_draft[winner].answers)
        self.phase = "await_pairwise"
        text_a, genre_a = self._pending_entries[id_a]
        text_b, genre_b = self._pending_entries[id_b]
        return [RunPairwise(id_a, text_a, genre_a, id_b, text_b, genre_b, self.p.editor_timeout_s)]

    def on_pairwise_done(self, outcome) -> list:
        if self.done:
            return []
        self.editor_ms += getattr(outcome, "ms", 0.0) or 0.0
        winner, consistent = ped.resolve_pairwise(outcome)
        if winner is None:
            self.editor_skip = getattr(outcome, "skipped", None) or "unreachable"
            return self._degrade_to_pick(set(self._pending_draft_ids))
        self.selected_by = "pair"
        if not consistent:
            self.pair_inconsistent = 1
        return self._finish_selection(winner, self._selection_outcomes[winner].answers)

    def _finish_selection(self, winner_id: int, answers: list) -> list:
        self.selected = winner_id
        self._selection_answers = list(answers)
        self.phase = "after_turn"
        return [CopyDraftToScene(winner_id)]

    def _use_selection_answers(self, scene) -> list:
        """Reuses the winner's already-known round-1 answers (scope update 7
        item 3) instead of asking the editor fresh -- the SAME body as
        `on_editor_done`'s round==1 branch, minus the `skipped` check (a
        skip already sent this run to `_degrade_to_pick` earlier)."""
        self._original_scene = scene
        self.editor_genre = (scene.parsed.meta or {}).get("genre") or None
        answers = self._selection_answers
        summary = ped.summarize(answers)
        self.editor_asked, self.editor_no, self.editor_invalid = (
            summary["asked"], summary["no"], summary["invalid"])
        self.editor_round = 1
        no_answers = [a for a in answers if a.status == "no"]
        if not no_answers:
            return self._ready(self._original_scene)
        self.editor_failed_ids = [a.question_id for a in no_answers]
        self.scene_filename = "szene-revise.md"
        self.phase = "await_turn"
        return [SnapshotScene(), SendTurn("revise", self._revise_text(ped.recommendations_text(answers)),
                                          self.p.revise_timeout_s, model=LEGACY_MODEL)]

    def _retry_or_wait(self) -> list:
        if (self._fallback_retries < 1
                and self._elapsed() + self.p.fallback_timeout_s <= self.p.giveup_s):
            self._fallback_retries += 1
            self.route, self.phase = "fallback", "await_turn"
            return [SnapshotScene(), SendTurn("fallback", self._fallback_text(), self.p.fallback_timeout_s, model=LEGACY_MODEL)]
        self.phase = "wait_giveup"
        return []

    def _finish(self, scene, raw_text: str = "") -> list:
        if not scene.violations:
            return self._maybe_editor(scene, raw_text)
        if not self.repair_used and self._elapsed() <= self.p.repair_before_s:
            self.repair_used = True
            self.phase = "await_repair"
            return [SnapshotScene(), SendTurn("repair", self._repair_text(scene.violations), self.p.repair_timeout_s, model=LEGACY_MODEL)]
        return self._ready(scene)

    def _after_repair(self, scene, raw_text: str = "") -> list:
        if not scene.violations:
            return self._maybe_editor(scene, raw_text)
        return self._ready(scene)                    # the repair did not fix it: ship as-is, no editor

    def _maybe_editor(self, scene, raw_text: str) -> list:
        if self._selection_answers is not None:
            return self._use_selection_answers(scene)
        if self.p.editor_rounds < 1 or self._elapsed() >= self.p.editor_before_s:
            self.editor_skip = "disabled" if self.p.editor_rounds < 1 else "late"
            return self._ready(scene)
        self._original_scene = scene
        self.editor_genre = (scene.parsed.meta or {}).get("genre") or None
        self.editor_round = 1
        self.phase = "await_editor"
        return [RunEditor(round=1, genre=self.editor_genre, question_ids=None,
                          prologue_text=ped.render_prologue_text(scene.parsed), timeout_s=self.p.editor_timeout_s)]

    def _after_revise(self, scene) -> list:
        if scene.violations:
            return self._ready(self._original_scene)       # the revision breaks the check: keep the original
        self._revised_scene = scene
        self.editor_round = 2
        return [RunEditor(round=2, genre=self.editor_genre, question_ids=tuple(self.editor_failed_ids),
                          prologue_text=ped.render_prologue_text(scene.parsed), timeout_s=self.p.editor_timeout_s)]

    def _ready(self, scene, *, source: str = "szene.md") -> list:
        self.done = True
        detail = {} if source == "szene.md" else {"source": source}
        return [SnapshotScene(source=source), State("ready", detail), self._trace("prologue_ready", scene)]

    def _trace(self, cause_type: str, scene=None) -> Trace:
        row = {"event": "prologue", "cause_type": cause_type, "duration_ms": round(self._elapsed() * 1000),
              "route": self.route, "drafts_found": self.drafts_found, "repair": int(self.repair_used),
              "editor_asked": self.editor_asked, "editor_no": self.editor_no,
              "editor_invalid": self.editor_invalid, "editor_revised": self.editor_revised,
              "editor_kept": self.editor_kept, "editor_ms": round(self.editor_ms, 1), "editor_skip": self.editor_skip,
              "premise_count": self.premise_count, "premise_checker_ms": round(self.premise_checker_ms, 1),
              "premise_tokens_in": self.premise_tokens_in, "premise_tokens_out": self.premise_tokens_out}
        if self.selected is not None:
            row["selected"] = self.selected
        if self.selected_by:
            row["selected_by"] = self.selected_by
        if self.pair_inconsistent:
            row["pair_inconsistent"] = self.pair_inconsistent
        if self.premise_checker_skip:
            row["premise_checker_skip"] = self.premise_checker_skip
        if self.premise_chosen_by:
            row["premise_chosen_by"] = self.premise_chosen_by
            row["premise_keep_count"] = self.premise_keep_count
        for i, pid in enumerate(self._premise_chosen_ids, 1):
            row[f"premise_chosen_{i}"] = pid
        for i, slug in enumerate(self._premise_chosen_genres, 1):
            if slug:
                row[f"premise_genre{i}"] = slug
        for i, no_i in self.per_draft_no.items():
            row[f"editor_no_{i}"] = no_i
        for i, invalid_i in self.per_draft_invalid.items():
            row[f"editor_invalid_{i}"] = invalid_i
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
