# CoThinker — plugins/condense: condense what was said per topic
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The condense block (ADR 0010): one short text per topic, quotes anchored
in the transcript, no topic dropped silently, written in the session language.

The checks run in code, not in the prompt:
  * a quote that is not a verbatim substring of a segment is dropped;
  * a topic without a usable text is retried ONCE (one retry for the whole
    call, covering only the missing topics), then listed in `not_condensed`;
  * the language of the condensed `text` must match the session language
    (`shared.language_guard`). A text in the wrong language counts like a
    missing topic: it shares the single retry and, if still wrong, the topic
    lands in `not_condensed`. Quotes are NOT language-checked; speakers mix
    languages and a quote stays as spoken.

The block sees the model only as `shared.llm.LlmPort` (`ctx.llm`) and the
session language as `ctx.language`.

`config["mode"]` picks one of three modes (default `"minutes"`, the
original behaviour below, used by the meeting template):

  * `"minutes"`: per-topic condensation, as described below. Unchanged.
  * `"discussion"` (the one-day format): tracks the seven W-words
    (who/what/where/when/why/what_for/how) of a table's spoken discussion
    across live turns (`blocks.condense.discussion`'s confirm/reject/new/
    replace state machine). Consumes `segment` turns (buffered), `tick`
    (a sweep every `config["sweep_every_s"]` seconds, default 30, while
    turns are buffered) and `action` with `intent_id == "desk:evaluate"`
    (an immediate sweep, bypassing the schedule). Each sweep sends the
    buffered turns plus the current W-state to the model, applies the ops
    it returns, and emits the W-rows (`blocks.condense.discussion.
    rows_for_display`) as a `condense:discussion` artefact and a
    `block_output` `{"condensed": {"mode": "discussion", "points": [...]}}`.
    The wall term board (naming/merging/renaming wall terms) is out of
    scope here and is not tracked.
  * `"feedback"` (the one-day format's feedback round): the same `segment`/
    `tick`/`desk:evaluate` triggers, but extracts feedback points from the
    buffered turns with `blocks.condense.feedback.extract_points` (rules
    only: deterministic, no model call) and emits a `condense:feedback`
    artefact and a `block_output` `{"condensed": {"mode": "feedback",
    "points": [...]}}`.
  * `"interview"` (the long format): the same `segment`/`tick`/
    `desk:evaluate` triggers, buffering the interview's turns and running
    `blocks.condense.interview.condense_interview` on them, emitting a
    `condense:interview` artefact and a `block_output` `{"condensed":
    {"mode": "interview", "summary": str, "findings": [{"topic", "short",
    "quote"}]}}`. It is also triggered by a `block_output` carrying
    `interview_ended` (the interview is written up at once); the artefact
    payload additionally carries `interview` ({"id", "name"}) and
    `interviews` (every write-up so far, in order). Without a model it
    traces `condense_no_llm`.
  * `"phase-summary"` (the long format): the same triggers, buffering
    turns since the phase or discussion started and running
    `blocks.condense.phase_summary.summarize_phase` (default) or
    `summarize_discussion` (`config["phase_summary_kind"] == "discussion"`)
    on them, emitting a `condense:phase-summary` artefact and a
    `block_output` `{"condensed": {"mode": "phase-summary", "text": str}}`.
    `config["heading"]` (default `"Summary:"`) is the phase heading passed
    to `summarize_phase`; unused for the discussion kind.

Events consumed (mode `"minutes"`):
  * `segment`      payload {"id", "text", ...}: buffered for the open topic.
  * `block_output` payload {"topic": {"id": str, "title": str, "closed"?: bool}}:
    a topic event opens that topic; the previously open topic (or, with
    `"closed": True`, this one) is condensed from the segments buffered
    since it opened. Other `block_output` events (including this block's own)
    are ignored.
Events emitted, per condensed topic:
  * ctx.emit(ViewIntent("condense:<topic_id>", "condense", "artefact", "room",
    {"topic_id", "title", "text", "quotes"})) when a text exists;
  * CoreEvent("block_output", {"from": "condense", "condensed":
    {"topic_id", "text", "quotes", "not_condensed"}}).
A topic that closes with no buffered segments emits the `block_output` with
empty text and `not_condensed: [topic_id]` (no LLM call, no view intent).
An LLM exception emits nothing (the failure goes to `ctx.trace`); an exception
on the retry also discards the first call's results.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

from plugins.condense import discussion as disc
from plugins.condense import feedback as fb
from plugins.condense import interview as interview_mod
from plugins.condense import phase_summary as ps
from plugins.condense.coverage import missing_topics, parse_reply
from plugins.condense.quotes import verbatim_quotes
from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.language_guard import matches_language
from shared.llm import LlmPort
from shared.modules import CoreEvent
from shared.surface import ViewIntent

DEFAULT_PROMPT = "prompts/condense.{lang}.md"
_TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "templates" / "reflect"
_MODE_PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
DEFAULT_SWEEP_EVERY_S = 30.0
# Minimum seconds (block clock) between two attempts at one topic. The host's
# 1 s ticker would otherwise spend all attempts inside ~2 s, which rides out
# no outage; this spaces them so a short LLM hiccup can pass.
RETRY_MIN_INTERVAL_S = 15.0
MAX_ATTEMPTS = 3          # first try + two retries on later ticks, then "not condensed"


@dataclass(frozen=True)
class TopicCondensed:
    topic_id: str
    text: str
    quotes: tuple


@dataclass(frozen=True)
class Condensed:
    text: str                                  # per-topic texts joined by a blank line
    quotes: list                               # verbatim quotes of all covered topics
    topics_covered: list                       # topic ids with a usable text
    not_condensed: list = field(default_factory=list)   # topic ids that stayed uncovered
    by_topic: dict = field(default_factory=dict)         # topic_id -> TopicCondensed


def load_prompt(language: str, template: str = DEFAULT_PROMPT,
                template_dir: Optional[Path] = None) -> str:
    base = Path(template_dir) if template_dir is not None else _TEMPLATE_DIR
    return (base / template.format(lang=language)).read_text(encoding="utf-8")


def _user_message(segments: Sequence[Mapping], topics: Sequence[Mapping], language: str) -> str:
    return json.dumps({
        "language": language,
        "topics": [{"topic_id": t["id"], "title": t.get("title", "")} for t in topics],
        "segments": [{"id": s.get("id"), "text": s["text"]} for s in segments],
    }, ensure_ascii=False)


def condense(segments: Sequence[Mapping], topics: Sequence[Mapping], language: str,
             llm: LlmPort, *, system: Optional[str] = None,
             log: Optional[Callable[[str], None]] = None) -> Condensed:
    """Condenses `segments` (mappings with "id", "text") per topic (mappings
    with "id", "title"). Raises whatever `llm.complete` raises. `log` gets
    event names only (`condense_quote_dropped`, `condense_wrong_language`),
    never conversation text. The language check ignores the topic's
    verbatim quotes."""
    system = system if system is not None else load_prompt(language)
    seg_texts = [s["text"] for s in segments]
    ids = [t["id"] for t in topics]
    got: dict[str, TopicCondensed] = {}
    pending = list(topics)
    for _attempt in (1, 2):                   # first try + exactly one retry
        if not pending:
            break
        raw = llm.complete(system, _user_message(segments, pending, language))
        parsed = parse_reply(raw)
        for t in pending:
            item = parsed.get(t["id"])
            if not item or not item["text"]:
                continue
            kept = verbatim_quotes(item["quotes"], seg_texts, log)
            prose = item["text"]
            for q in kept:                     # a quote stays as spoken: not language-checked
                prose = prose.replace(q, " ")
            if not matches_language(prose, language):
                if log:
                    log("condense_wrong_language")
                continue
            got[t["id"]] = TopicCondensed(t["id"], item["text"], tuple(kept))
        pending = [t for t in topics if t["id"] in missing_topics(ids, got)]
    covered = [i for i in ids if i in got]
    quotes: list = []
    for i in covered:
        quotes.extend(q for q in got[i].quotes if q not in quotes)
    return Condensed(
        text="\n\n".join(got[i].text for i in covered), quotes=quotes,
        topics_covered=covered, not_condensed=missing_topics(ids, got), by_topic=got)


class CondensePlugin:
    id = "condense"
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._system: Optional[str] = None
        self._open: Optional[dict] = None
        self._segments: list = []
        self._failed: list = []        # topics whose LLM call failed, waiting for a retry
        self._mode: str = "minutes"
        self._disc_state: Optional[dict] = None
        self._buffered_turns: list = []
        self._feedback_rows: list = []
        self._sweep_every_s: float = DEFAULT_SWEEP_EVERY_S
        self._last_sweep_at: float = 0.0
        self._interview_segments: list = []
        self._interviews: list = []
        self._phase_segments: list = []
        self._phase_summary_kind: str = "phase"
        self._phase_heading: str = "Summary:"
        self._summary_of: Optional[str] = None
        self._in_summary_phase: bool = True

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        """`config["prompt"]` (template.toml) is the prompt path with a `{lang}`
        placeholder, relative to `config["template_dir"]` (default: the
        repository's templates/reflect). `config["mode"]`: see module
        docstring; `config["sweep_every_s"]` applies to `"discussion"`/
        `"feedback"` only."""
        self._ctx = ctx
        self._mode = str(config.get("mode", "minutes"))
        if self._mode == "minutes":
            template_dir = config.get("template_dir")
            self._system = load_prompt(
                ctx.language, str(config.get("prompt", DEFAULT_PROMPT)),
                Path(template_dir) if template_dir else None)
            self._open, self._segments = None, []
        elif self._mode == "discussion":
            self._system = (_MODE_PROMPTS_DIR / "discussion_eval.en.md").read_text(encoding="utf-8")
            self._disc_state = disc.new_state()
            self._buffered_turns = []
            self._sweep_every_s = float(config.get("sweep_every_s", DEFAULT_SWEEP_EVERY_S))
            self._last_sweep_at = ctx.clock()
        elif self._mode == "feedback":
            self._feedback_rows = []
            self._sweep_every_s = float(config.get("sweep_every_s", DEFAULT_SWEEP_EVERY_S))
            self._last_sweep_at = ctx.clock()
        elif self._mode == "interview":
            self._system = interview_mod.load_prompt(ctx.language)
            self._interview_segments = []
            self._interviews = []
            self._sweep_every_s = float(config.get("sweep_every_s", DEFAULT_SWEEP_EVERY_S))
            self._last_sweep_at = ctx.clock()
        elif self._mode == "phase-summary":
            self._phase_summary_kind = str(config.get("phase_summary_kind", "phase"))
            self._phase_heading = str(config.get("heading", "Summary:"))
            self._system = (ps.load_discussion_prompt(ctx.language)
                            if self._phase_summary_kind == "discussion"
                            else ps.load_phase_prompt(ctx.language))
            self._phase_segments = []
            summary_of = config.get("summary_of")
            self._summary_of = str(summary_of) if summary_of else None
            self._in_summary_phase = True
            self._sweep_every_s = float(config.get("sweep_every_s", DEFAULT_SWEEP_EVERY_S))
            self._last_sweep_at = ctx.clock()
        else:
            raise ValueError(f"condense: unknown mode {self._mode!r}")
        if ctx.llm is None:                    # e.g. no API key: make it visible
            self._trace("condense_no_llm", {})

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._mode == "discussion":
            return self._on_discussion_event(ev)
        if self._mode == "feedback":
            return self._on_feedback_event(ev)
        if self._mode == "interview":
            return self._on_interview_event(ev)
        if self._mode == "phase-summary":
            return self._on_phase_summary_event(ev)
        return self._on_minutes_event(ev)

    def _on_minutes_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "tick":
            return self._retry_failed()
        if ev.kind == "segment":
            if self._open is not None and str(ev.payload.get("text", "")).strip():
                self._segments.append({"id": ev.payload.get("id"), "text": str(ev.payload["text"])})
            return ()
        if ev.kind != "block_output" or not isinstance(ev.payload.get("topic"), Mapping):
            return ()
        topic = ev.payload["topic"]
        if "id" not in topic:
            return ()
        topic = {"id": str(topic["id"]), "title": str(topic.get("title", ""))}
        done: Optional[dict] = None
        if ev.payload["topic"].get("closed"):
            if self._open is not None and self._open["id"] == topic["id"]:
                done, self._open = self._open, None
        elif self._open is None or self._open["id"] != topic["id"]:
            done, self._open = self._open, topic
        if done is None:
            return ()
        segments, self._segments = self._segments, []
        return self._condense_topic(done, segments)

    def _due(self, now: float) -> bool:
        return now - self._last_sweep_at >= self._sweep_every_s

    def _on_discussion_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "segment":
            text = str(ev.payload.get("text", "")).strip()
            if text:
                speaker = ev.payload.get("speaker")
                self._buffered_turns.append(f"{speaker}: {text}" if speaker else text)
            return ()
        if ev.kind == "tick" and self._buffered_turns and self._due(ev.payload.get("at", self._ctx.clock())):
            return self._evaluate_discussion(ev.payload.get("at", self._ctx.clock()))
        if (ev.kind == "action" and ev.payload.get("intent_id") == "desk:evaluate"
                and self._buffered_turns):
            return self._evaluate_discussion(self._ctx.clock())
        return ()

    def _evaluate_discussion(self, now: float) -> Sequence[CoreEvent]:
        ctx = self._ctx
        turns, self._buffered_turns = self._buffered_turns, []
        self._last_sweep_at = now
        user = disc.build_user("turn", self._disc_state, turn_texts=turns)
        try:
            raw = ctx.llm.complete(self._system, user)
        except Exception as e:  # noqa: BLE001 -- LLM failure: emit nothing
            self._trace("condense_llm_failed", {"mode": "discussion", "kind": type(e).__name__})
            return ()
        for op in disc.parse_ops(raw):
            disc.apply_op(self._disc_state, op["w"], op["op"], op["answer"], replaces=op.get("replaces"))
        points = [disc.row_to_payload(r) for r in disc.rows_for_display(self._disc_state)]
        ctx.emit(ViewIntent(id="condense:discussion", block=self.id, kind="artefact",
                            audience="room", payload={"mode": "discussion", "points": points}))
        return (CoreEvent("block_output", {"from": self.id, "condensed": {
            "mode": "discussion", "points": points}}),)

    def _on_feedback_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "segment":
            text = str(ev.payload.get("text", "")).strip()
            if text:
                self._feedback_rows.append({"text": text, "person": ev.payload.get("speaker")})
            return ()
        if ev.kind == "tick" and self._feedback_rows and self._due(ev.payload.get("at", self._ctx.clock())):
            return self._evaluate_feedback(ev.payload.get("at", self._ctx.clock()))
        if (ev.kind == "action" and ev.payload.get("intent_id") == "desk:evaluate"
                and self._feedback_rows):
            return self._evaluate_feedback(self._ctx.clock())
        return ()

    def _evaluate_feedback(self, now: float) -> Sequence[CoreEvent]:
        ctx = self._ctx
        rows, self._feedback_rows = self._feedback_rows, []
        self._last_sweep_at = now
        points = fb.extract_points(rows)
        ctx.emit(ViewIntent(id="condense:feedback", block=self.id, kind="artefact",
                            audience="room", payload={"mode": "feedback", "points": points}))
        return (CoreEvent("block_output", {"from": self.id, "condensed": {
            "mode": "feedback", "points": points}}),)

    def _on_interview_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        ended = ev.payload.get("interview_ended") if ev.kind == "block_output" else None
        if isinstance(ended, Mapping):
            segments = [{"id": n, "text": str(s.get("text", "")).strip()}
                        for n, s in enumerate(ended.get("segments") or [], 1)
                        if isinstance(s, Mapping) and str(s.get("text", "")).strip()]
            if not segments:
                return ()
            return self._evaluate_interview(self._ctx.clock(), segments,
                                            {"id": ended.get("id"), "name": ended.get("name")})
        if ev.kind == "segment":
            text = str(ev.payload.get("text", "")).strip()
            if text:
                self._interview_segments.append({"id": ev.payload.get("id"), "text": text})
            return ()
        if ev.kind == "tick" and self._interview_segments and self._due(ev.payload.get("at", self._ctx.clock())):
            return self._evaluate_interview(ev.payload.get("at", self._ctx.clock()))
        if (ev.kind == "action" and ev.payload.get("intent_id") == "desk:evaluate"
                and self._interview_segments):
            return self._evaluate_interview(self._ctx.clock())
        return ()

    def _evaluate_interview(self, now: float, segments: Optional[list] = None,
                            interview: Optional[Mapping] = None) -> Sequence[CoreEvent]:
        ctx = self._ctx
        if segments is None:
            segments, self._interview_segments = self._interview_segments, []
        self._last_sweep_at = now
        if ctx.llm is None:
            self._trace("condense_no_llm", {"mode": "interview"})
            return ()
        try:
            res = interview_mod.condense_interview(segments, ctx.language, ctx.llm, system=self._system,
                                                   log=lambda event: self._trace(event, {}))
        except Exception as e:  # noqa: BLE001 -- LLM failure: emit nothing
            self._trace("condense_llm_failed", {"mode": "interview", "kind": type(e).__name__})
            return ()
        findings = [{"topic": f.topic, "short": f.short, "quote": f.quote} for f in res.findings]
        which = {"id": (interview or {}).get("id"), "name": (interview or {}).get("name")}
        self._interviews.append({**which, "summary": res.summary, "findings": findings})
        ctx.emit(ViewIntent(id="condense:interview", block=self.id, kind="artefact", audience="room",
                            payload={"mode": "interview", "summary": res.summary, "findings": findings,
                                     "interview": which,
                                     "interviews": [dict(i) for i in self._interviews]}))
        return (CoreEvent("block_output", {"from": self.id, "condensed": {
            "mode": "interview", "summary": res.summary, "findings": findings, "interview": which}}),)

    def _on_phase_summary_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "phase" and self._summary_of is not None:
            leaving = ev.payload.get("from") == self._summary_of
            self._in_summary_phase = ev.payload.get("to") == self._summary_of
            if leaving and self._phase_segments:
                return self._evaluate_phase_summary(self._ctx.clock())
            return ()
        if ev.kind == "segment":
            text = str(ev.payload.get("text", "")).strip()
            if text and self._in_summary_phase:
                self._phase_segments.append({"id": ev.payload.get("id"), "text": text})
            return ()
        if ev.kind == "tick" and self._phase_segments and self._due(ev.payload.get("at", self._ctx.clock())):
            return self._evaluate_phase_summary(ev.payload.get("at", self._ctx.clock()))
        if (ev.kind == "action" and ev.payload.get("intent_id") == "desk:evaluate"
                and self._phase_segments):
            return self._evaluate_phase_summary(self._ctx.clock())
        return ()

    def _evaluate_phase_summary(self, now: float) -> Sequence[CoreEvent]:
        ctx = self._ctx
        segments, self._phase_segments = self._phase_segments, []
        self._last_sweep_at = now
        try:
            if self._phase_summary_kind == "discussion":
                text = ps.summarize_discussion(segments, ctx.language, ctx.llm, system=self._system,
                                               log=lambda event: self._trace(event, {}))
            else:
                text = ps.summarize_phase(segments, ctx.language, ctx.llm, self._phase_heading,
                                          system=self._system, log=lambda event: self._trace(event, {}))
        except Exception as e:  # noqa: BLE001 -- LLM failure: emit nothing
            self._trace("condense_llm_failed", {"mode": "phase-summary", "kind": type(e).__name__})
            return ()
        ctx.emit(ViewIntent(id="condense:phase-summary", block=self.id, kind="artefact", audience="room",
                            payload={"mode": "phase-summary", "text": text}))
        return (CoreEvent("block_output", {"from": self.id, "condensed": {
            "mode": "phase-summary", "text": text}}),)

    def stop(self) -> None:
        self._ctx = None

    def _trace(self, event: str, fields: Mapping) -> None:
        if self._ctx is not None and self._ctx.trace is not None:
            self._ctx.trace(event, fields)

    def _retry_failed(self) -> Sequence[CoreEvent]:
        """One tick: retry the oldest topic whose condensation failed. After
        `MAX_ATTEMPTS` it is reported as not condensed, visibly."""
        if not self._failed:
            return ()
        now = self._ctx.clock() if self._ctx is not None else 0.0
        due = next((i for i, it in enumerate(self._failed)
                    if now - it.get("at", 0.0) >= RETRY_MIN_INTERVAL_S), None)
        if due is None:
            return ()
        item = self._failed.pop(due)
        topic, attempts = item["topic"], item["attempts"] + 1
        out = self._condense_topic(topic, item["segments"], attempts)
        if (not out and self._failed and self._failed[-1]["topic"] is topic
                and attempts >= MAX_ATTEMPTS):
            self._failed.pop()
            return self._mark_not_condensed(topic)
        return out

    def _mark_not_condensed(self, topic: dict) -> Sequence[CoreEvent]:
        ctx = self._ctx
        self._trace("condense_gave_up", {"id": topic["id"]})
        if ctx is not None:
            ctx.emit(ViewIntent(
                id=f"condense:{topic['id']}", block=self.id, kind="artefact", audience="room",
                payload={"topic_id": topic["id"], "title": topic["title"],
                         "text": "", "quotes": [], "not_condensed": True}))
        return (CoreEvent("block_output", {"from": self.id, "condensed": {
            "topic_id": topic["id"], "title": topic["title"], "text": "", "quotes": [],
            "not_condensed": [topic["id"]]}}),)

    def _condense_topic(self, topic: dict, segments: list,
                        attempts: int = 1) -> Sequence[CoreEvent]:
        ctx = self._ctx
        if ctx is None:
            return ()
        if not segments:                       # no topic is dropped: report it, no LLM call
            # No title here: the minutes block names the topic from its own
            # `topic` event (plugins/condense/tests pins this payload).
            return (CoreEvent("block_output", {"from": self.id, "condensed": {
                "topic_id": topic["id"], "text": "", "quotes": [],
                "not_condensed": [topic["id"]]}}),)
        try:
            res = condense(segments, [topic], ctx.language, ctx.llm,
                           system=self._system,
                           log=lambda event: self._trace(event, {"id": topic["id"]}))
        except Exception as e:  # noqa: BLE001 -- LLM failure: emit nothing yet
            # Only allow-listed, token-shaped fields reach the trace file
            # (shared/events.py); never conversation text.
            self._trace("condense_llm_failed", {"id": topic["id"], "kind": type(e).__name__})
            # Keep the segments: the next tick tries again (bounded).
            self._failed.append({"topic": topic, "segments": segments, "attempts": attempts,
                                 "at": ctx.clock()})
            return ()
        if res.not_condensed:
            self._trace("condense_not_condensed", {"id": topic["id"], "count": len(res.not_condensed)})
        item = res.by_topic.get(topic["id"])
        if item is not None:
            ctx.emit(ViewIntent(
                id=f"condense:{topic['id']}", block=self.id, kind="artefact", audience="room",
                payload={"topic_id": topic["id"], "title": topic["title"],
                         "text": item.text, "quotes": list(item.quotes)}))
        return (CoreEvent("block_output", {"from": self.id, "condensed": {
            "topic_id": topic["id"], "text": res.text, "quotes": res.quotes,
            "not_condensed": res.not_condensed}}),)


def make_plugin() -> CondensePlugin:
    return CondensePlugin()
