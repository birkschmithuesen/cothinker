# CoThinker — plugins/setting_round: the setting round of the one-day format
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `setting-round` block (ADR 0008, issue #92): a free discussion of a
fixed set of questions (the "setting" — where, when, who), followed by one
timed slot per still-open question, ported from a private prototype's
state machine (`round.py`) onto this repository's block contract.

Consumes `phase` (`payload["to"]` matching config `enter_phase` starts the
round), `utterance` (`payload["text"]`, collected while a slot's window is
open), `action` (`intent_id` `"setting:next"`, any kind, `payload["at"]`
must match the round's current `at` label — the same staleness guard the
speaker-queue block uses for a stale render) and `block_output` carrying a
string `"out"` key (a condensed summary of the discussion from another
block, appended to the model context — this block never reads a raw
transcript). `tick` drives both the round's own deadlines and the
background setting-check cadence.

Emits the view intent `setting:round` (kind `artefact`, audience `room`,
not yet wired to a surface — see the issue's "Out: rendering"), `setting:hint`
(kind `status`) and `setting:check` (kind `artefact`) — the latter two are
wired in `surfaces/inscribe_workshop/wire.py`. Once every question is
`logged` or `open`, emits `block_output {"from": "setting-round", "setting":
{...}}` (the Global Constraint shape) with the final question answers.

Model calls (one slot's answer, one background check) go through
`ctx.agent` (`shared/lane_port.py`, the block's only door to the Agent
API) — never a direct model client, never a worker thread. `LanePort`'s
callbacks run on the lane's own thread and cannot re-enter the block
host's dispatch themselves (`BlockContext` has no such door either), so a
`block_output` a callback produces (`RoundDone`) is queued and only
returned from this block's next `on_event` call, whichever CoreEvent kind
that happens to be — the host's `tick` keeps that prompt.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

from . import answer, check
from .round import AnswerResult, AskModel, BlockParams, BlockRound, Hint, RoundDone, Show, make_questions

__all__ = ["SettingRoundPlugin", "make_plugin"]

BLOCK_ID = "setting-round"


def _block_params(config: Mapping[str, object]) -> BlockParams:
    defaults = BlockParams()
    return BlockParams(
        block_s=float(config.get("block_s", defaults.block_s)),
        tail_s=float(config.get("tail_s", defaults.tail_s)),
        slot_s=float(config.get("slot_s", defaults.slot_s)),
        stt_lag_s=float(config.get("stt_lag_s", defaults.stt_lag_s)),
        answer_timeout_s=float(config.get("answer_timeout_s", defaults.answer_timeout_s)),
        answer_max_chars=int(config.get("answer_max_chars", defaults.answer_max_chars)),
        context_max_chars=int(config.get("context_max_chars", defaults.context_max_chars)),
    )


class SettingRoundPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._round: Optional[BlockRound] = None
        self._enter_phase: Optional[str] = None
        self._agent = None
        self._context_text = ""
        self._context_max_chars = 6000
        self._check: Optional[check.SettingCheck] = None
        self._check_params = check.SettingCheckParams()
        self._check_words = 0
        self._check_lines: list[str] = []
        self._check_seq = 0
        self._answer_seq = 0
        self._done_emitted = False
        self._pending: list[CoreEvent] = []

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._agent = ctx.agent
        self._enter_phase = config.get("enter_phase")
        raw_questions = list(config.get("questions", ()))
        if not raw_questions:
            # The template declares the block, the instance supplies the
            # questions. Without them stay inert instead of failing the start.
            self._round = None
            self._check = None
            return
        questions = make_questions(raw_questions)
        params = _block_params(config)
        language = str(config.get("language", "en"))
        self._context_max_chars = params.context_max_chars
        self._round = BlockRound(questions, params, ctx.clock, language=language)
        self._check_params = check.SettingCheckParams(
            check_s=float(config.get("check_s", 60.0)),
            min_new_words=int(config.get("min_new_words", 40)),
            context_max_chars=params.context_max_chars,
            answer_max_chars=int(config.get("check_answer_max_chars", 60)),
        )
        self._check = check.SettingCheck(questions, ctx.clock)

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._round is None:
            return ()
        if ev.kind == "phase":
            self._on_phase(ev.payload)
        elif ev.kind == "utterance":
            self._on_utterance(ev.payload)
        elif ev.kind == "action":
            self._on_action(ev.payload)
        elif ev.kind == "block_output":
            self._on_block_output(ev.payload)
        elif ev.kind == "tick":
            self._on_tick()
        return self._drain()

    def stop(self) -> None:
        pass

    def _drain(self) -> Sequence[CoreEvent]:
        out, self._pending = self._pending, []
        return tuple(out)

    # ------------------------------------------------------------------ in
    def _on_phase(self, payload: Mapping[str, object]) -> None:
        if self._enter_phase is None or payload.get("to") != self._enter_phase:
            return
        self._apply(self._round.enter())

    def _on_utterance(self, payload: Mapping[str, object]) -> None:
        text = str(payload.get("text", ""))
        self._round.on_utterance(text)
        if text.strip():
            self._check_words += len(text.split())
            self._check_lines.append(text)

    def _on_action(self, payload: Mapping[str, object]) -> None:
        if payload.get("intent_id") != "setting:next":
            return
        at = (payload.get("payload") or {}).get("at")
        self._apply(self._round.setting.on_next(at))

    def _on_block_output(self, payload: Mapping[str, object]) -> None:
        out = payload.get("out")
        if isinstance(out, str) and out:
            text = (self._context_text + "\n" + out) if self._context_text else out
            self._context_text = text[-self._context_max_chars:]

    def _on_tick(self) -> None:
        self._apply(self._round.on_timer())
        self._maybe_check()

    # ------------------------------------------------------------------ effects
    def _apply(self, effects: Sequence[object]) -> None:
        for effect in effects:
            if isinstance(effect, Show):
                self._emit_round(effect)
            elif isinstance(effect, Hint):
                self._emit_hint(effect)
            elif isinstance(effect, RoundDone):
                self._queue_done()
            elif isinstance(effect, AskModel):
                self._ask_model(effect.qid)

    def _emit_round(self, show: Show) -> None:
        self._ctx.emit(ViewIntent(
            id="setting:round", block=self.id, kind="artefact", audience="room",
            payload=show.payload,
        ))

    def _emit_hint(self, hint: Hint) -> None:
        self._ctx.emit(ViewIntent(
            id="setting:hint", block=self.id, kind="status", audience="room",
            payload={"level": hint.level, "open": hint.open, "text": hint.text},
        ))

    def _queue_done(self) -> None:
        if self._done_emitted:
            return
        self._done_emitted = True
        self._pending.append(CoreEvent("block_output", {
            "from": self.id,
            "setting": {qid: self._round.setting.q[qid].answer
                       for qid in self._round.setting.order},
        }))

    # ------------------------------------------------------------------ model: answer
    def _ask_model(self, qid: str) -> None:
        if self._agent is None:
            return
        round_ = self._round.setting
        user = answer.build_user_message(
            qid, round_.question_text(qid), round_.overview(), round_.slot_text(qid),
            self._context_text)
        prompt = answer.system_prompt() + "\n\n" + user
        self._answer_seq += 1
        job_id = f"setting-answer:{qid}:{self._answer_seq}"
        max_chars = round_.params.answer_max_chars

        def on_result(result: Mapping[str, object], duration: float) -> None:
            self._on_answer_result(qid, result, max_chars)

        def on_dropped() -> None:
            self._on_answer_result(qid, {"ok": False}, max_chars)

        self._agent.submit(job_id, prompt, on_result=on_result, on_dropped=on_dropped)

    def _on_answer_result(self, qid: str, result: Mapping[str, object], max_chars: int) -> None:
        text = str(result.get("final") or "")
        if result.get("timed_out") or not result.get("ok") or not text:
            outcome = AnswerResult(ok=False)
        else:
            outcome = answer.parse_reply(text, answer_max_chars=max_chars)
        self._apply(self._round.on_answer(qid, outcome))

    # ------------------------------------------------------------------ model: check
    def _maybe_check(self) -> None:
        if self._agent is None or not self._check.due(self._check_params, self._check_words):
            return
        overview = self._round.setting.overview()
        pending_lines = list(self._check_lines)
        self._check.begin_call(self._check_words)
        prompt = check.build_check_prompt(overview, pending_lines)
        self._check_seq += 1
        job_id = f"setting-check:{self._check_seq}"

        def on_result(result: Mapping[str, object], duration: float) -> None:
            self._on_check_result(result, len(pending_lines))

        def on_dropped() -> None:
            self._on_check_result({"ok": False}, len(pending_lines))

        self._agent.submit(job_id, prompt, on_result=on_result, on_dropped=on_dropped)

    def _on_check_result(self, result: Mapping[str, object], sent_count: int) -> None:
        text = str(result.get("final") or "")
        if result.get("timed_out") or not result.get("ok") or not text:
            event = self._check.on_failure()
        else:
            parsed = check.parse_check_reply(text)
            if parsed.ok:
                event = self._check.on_result(parsed, self._check_params)
                self._check_lines = self._check_lines[sent_count:]
            else:
                event = self._check.on_failure()
        if event is not None:
            self._ctx.emit(ViewIntent(
                id="setting:check", block=self.id, kind="artefact", audience="room",
                payload=event,
            ))
            self._round.on_setting_check(event)


def make_plugin() -> SettingRoundPlugin:
    return SettingRoundPlugin()
