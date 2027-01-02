# CoThinker — plugins/interview_questions: own-question card + long format
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `interview_questions` block (ADR 0011: this block is shared by both
InScribe formats, selected by `mode`, not a second parallel block).

**`mode = "own-question"`** (issue #101, the default): offers a seat its
own phrased interview question, refreshed as the turn's transcript grows,
during the interview cue. Consumes `phase` (tracks whether the configured
`cue` -- default `"3"` -- is current), `action` (intent_id
`"interview-questions:card"`, payload `{"op": "own", "cards": [...]}`
starts a round for `action.person`; a catalog pick, any other `op`, is a
no-op -- zero model calls) and `utterance` (every final while a round is
open, any speaker, accumulates into that round's transcript; each new
line may fire one rolling call through
`own_question.own_question_card`, rate-limited by `min_interval_s`). A
round with no accumulated line yet never calls the model
(`own_question_card` is simply never reached). A round unresolved
`deadline_s` after the tap stays unresolved for good -- no question ever
reaches the phone.

On a passing call, emits the view intent `interview-questions:question:
<person>` (kind `prompt`, audience `person:<bare_person>` -- the
seat-local id, stripped of any table qualifier a real tap's `person`
carries (see `_bare_person`) -- payload `{"question"}`) and the event
`block_output {"questions": {<person>: <question>}}`.

**`mode = "long"`** (issue #82, plan task E.2.14): the long format's
question list -- suggestions per discussion term (`.long`), the group's
selection into a choice list (`.selection`, via `plugins/choice_list`),
opening/closing text and the interview guide artefact. Tools
`question_list` (read-only), `set_questions(questions, opening?,
closing?)` and `suggest_questions(per_term?)`. Terms come from `topics`
block output (`block_output {"topic": {"title", ...}}`, a non-return
topic); the final set must carry at least `own_minimum` `"own"`-origin
questions -- `set_questions` rejects a call that does not.
`suggest_questions` offers the already-set own questions TOGETHER with
the new AI ones in one choice list, so the room's minimum of own
questions is a property of what it actually keeps there, not of what was
merely drafted before -- an own item not re-accepted in that review drops
out just like an AI one would. `choices_done` for `list_id == "questions"`
(from `choice_list`) sets the final list from exactly the accepted items
the same way `set_questions` does, but has no caller to report a
rejection to, so it always commits -- it only gates a direct
`set_questions` call, not a completed room choice.
A successful `set_questions`, direct or via `choices_done`, writes the
interview guide artefact (`guide.<lang>.md`) and emits `block_output
{"questions": {"count", "opening", "closing"}}`. `suggest_questions`
offers its result as a choice list the same way `choice_list`'s own
docstring describes for a block-to-block offer: the tool call's generic
post-success notification (`block_output {"tool_call": ...}`, from
`shared.blocks.BlockHost.call_tool`) reaches this block's own `on_event`
in the same dispatch pass, which then returns the `block_output
{"offer_choices": ...}` event for `choice_list` to pick up.

Config (`[[plugins]] id = "interview-questions"`): `mode`
(`"own-question" | "long"`, default `"own-question"`); own-question mode:
`cue`, `model`, `min_interval_s`, `deadline_s`; long mode: `model`,
`own_minimum` (default 5, the archive's `[fragen] eigene_min`).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent, ToolSpec
from shared.surface import ViewIntent

from . import long as long_questions
from . import selection as question_selection
from .own_question import (
    DEFAULT_OWN_QUESTION_DEADLINE_S,
    DEFAULT_OWN_QUESTION_INTERVAL_S,
    DEFAULT_OWN_QUESTION_MODEL,
    own_question_card,
)

__all__ = ["InterviewQuestionsPlugin", "make_plugin"]

DEFAULT_CUE = "3"
MODE_OWN_QUESTION = "own-question"
MODE_LONG = "long"
QUESTIONS_LIST_ID = "questions"
LONG_STATE_FILE = "long-questions.json"


def _bare_person(pid: str) -> str:
    """The seat-local id (`"P1"`) out of a real table-qualified id
    (`"01:P1"`, `surfaces/inscribe_workshop/room.py`'s `speak_tap()`); a
    bare id with no table prefix (as used in this block's own fixtures)
    passes through unchanged. `shared/surface.py`'s audience grammar
    allows only one colon, so this is the id a `ViewIntent.audience` of
    `f"person:{...}"` must use, not the qualified id."""
    _, sep, bare = pid.partition(":")
    return bare if sep else pid


@dataclass
class _Round:
    person: str
    cards: List[str]
    started_at: float
    lines: List[str] = field(default_factory=list)
    last_call_t: float = 0.0
    resolved: bool = False


class InterviewQuestionsPlugin:
    id = "interview-questions"
    api_version = PLUGIN_API_VERSION
    mode = MODE_OWN_QUESTION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._cue = DEFAULT_CUE
        self._model = DEFAULT_OWN_QUESTION_MODEL
        self._min_interval_s = DEFAULT_OWN_QUESTION_INTERVAL_S
        self._deadline_s = DEFAULT_OWN_QUESTION_DEADLINE_S
        self._active_cue = False
        self._rounds: Dict[str, _Round] = {}
        self._own_minimum = long_questions.DEFAULT_OWN_MINIMUM

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self.mode = str(config.get("mode", MODE_OWN_QUESTION))
        if self.mode == MODE_LONG:
            self._model = str(config.get("model", long_questions.DEFAULT_SUGGEST_MODEL))
            self._own_minimum = int(config.get("own_minimum", long_questions.DEFAULT_OWN_MINIMUM))
            return
        self._cue = str(config.get("cue", DEFAULT_CUE))
        self._model = str(config.get("model", DEFAULT_OWN_QUESTION_MODEL))
        self._min_interval_s = float(config.get("min_interval_s", DEFAULT_OWN_QUESTION_INTERVAL_S))
        self._deadline_s = float(config.get("deadline_s", DEFAULT_OWN_QUESTION_DEADLINE_S))

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self.mode == MODE_LONG:
            return self._on_event_long(ev)
        if ev.kind == "phase":
            self._active_cue = str(ev.payload.get("to")) == self._cue
            return ()
        if ev.kind == "action":
            self._on_action(ev.payload)
            return ()
        if ev.kind == "utterance":
            return self._on_utterance(ev.payload)
        return ()

    def stop(self) -> None:
        pass

    def tools(self) -> Sequence[ToolSpec]:
        if self.mode != MODE_LONG:
            return ()
        return (
            ToolSpec(
                name="question_list",
                description="The long format's current question state: terms, own count, final set.",
                parameters={"type": "object", "properties": {}, "required": []},
                fn=self._tool_question_list,
                read_only=True,
            ),
            ToolSpec(
                name="set_questions",
                description=("Set the finalized interview question list plus opening/closing framing "
                            "text. Rejects a list with fewer own-origin questions than own_minimum."),
                parameters={
                    "type": "object",
                    "properties": {
                        "questions": {"type": "array", "items": {"type": "object"}},
                        "opening": {"type": "string"},
                        "closing": {"type": "string"},
                    },
                    "required": ["questions"],
                },
                fn=self._tool_set_questions,
            ),
            ToolSpec(
                name="suggest_questions",
                description="Suggest interview questions per discussion term, offered as a choice list.",
                parameters={
                    "type": "object",
                    "properties": {"per_term": {"type": "integer"}},
                    "required": [],
                },
                fn=self._tool_suggest_questions,
            ),
        )

    def _on_action(self, payload: Mapping[str, object]) -> None:
        if not self._active_cue or payload.get("intent_id") != f"{self.id}:card":
            return
        op_payload = payload.get("payload") or {}
        if op_payload.get("op") != "own":
            return                            # a catalog pick: zero model calls
        person = str(payload.get("person") or "")
        if not person:
            return
        self._rounds[person] = _Round(person=person, cards=list(op_payload.get("cards", ())),
                                      started_at=self._ctx.clock())

    def _on_utterance(self, payload: Mapping[str, object]) -> Sequence[CoreEvent]:
        text = str(payload.get("text") or "").strip()
        out: List[CoreEvent] = []
        for round_ in list(self._rounds.values()):
            if round_.resolved:
                continue
            if text:
                round_.lines.append(text)
            now = self._ctx.clock()
            if now - round_.started_at > self._deadline_s:
                round_.resolved = True         # unresolved past the deadline, for good
                continue
            event = self._maybe_fire(round_, now)
            if event is not None:
                out.append(event)
        return tuple(out)

    def _maybe_fire(self, round_: _Round, now: float) -> Optional[CoreEvent]:
        if not round_.lines:
            return None                        # no turn yet: zero model calls
        if now - round_.last_call_t < self._min_interval_s:
            return None
        round_.last_call_t = now
        transcript = "\n".join(round_.lines)
        question = own_question_card(self._ctx.llm, self._model, transcript, round_.cards)
        if not question:
            return None
        round_.resolved = True
        bare_person = _bare_person(round_.person)
        self._ctx.emit(ViewIntent(
            id=f"{self.id}:question:{round_.person}", block=self.id, kind="prompt",
            audience=f"person:{bare_person}", payload={"question": question}))
        return CoreEvent("block_output", {"questions": {round_.person: question}})

    # -- mode == "long" -----------------------------------------------------
    @staticmethod
    def _empty_long_state() -> dict:
        return {"terms": [], "offer_map": {}, "final": None}

    def _long_state(self) -> dict:
        data = self._ctx.state.read(LONG_STATE_FILE)
        return data if data else self._empty_long_state()

    def _on_event_long(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind != "block_output":
            return ()
        topic = ev.payload.get("topic")
        if topic is not None and not topic.get("return"):
            self._remember_term(topic.get("title"))
            return ()
        tool_call = ev.payload.get("tool_call")
        if tool_call is not None and ev.payload.get("from") == self.id:
            return self._on_own_tool_call(tool_call)
        choices_done = ev.payload.get("choices_done")
        if choices_done is not None and choices_done.get("list_id") == QUESTIONS_LIST_ID:
            return self._on_choices_done(choices_done)
        return ()

    def _remember_term(self, title: object) -> None:
        title = str(title or "").strip()
        if not title:
            return

        def _upd(cur: dict) -> dict:
            state = cur or self._empty_long_state()
            if title not in state["terms"]:
                state["terms"].append(title)
            return state

        self._ctx.state.update(LONG_STATE_FILE, _upd)

    def _on_own_tool_call(self, tool_call: Mapping[str, object]) -> Sequence[CoreEvent]:
        """A tool call this same block just answered reaches `on_event` as a
        generic post-success notification (`BlockHost.call_tool`); this is
        the hook `suggest_questions` uses to still get its `offer_choices`
        event into the same dispatch pass (a `ToolSpec.fn` cannot return a
        `CoreEvent` itself -- only `on_event` can)."""
        tool = tool_call.get("tool")
        if tool == "suggest_questions":
            data = self._long_state()
            offer = data.get("pending_offer")
            if offer is None:
                return ()

            def _upd(cur: dict) -> dict:
                state = cur or self._empty_long_state()
                state.pop("pending_offer", None)
                return state

            self._ctx.state.update(LONG_STATE_FILE, _upd)
            return (CoreEvent("block_output", {"offer_choices": offer}),)
        if tool == "set_questions":
            final = self._long_state().get("final")
            if final is None:
                return ()
            return (CoreEvent("block_output", {"questions": {
                "count": len(final["questions"]), "opening": final["opening"],
                "closing": final["closing"]}}),)
        return ()

    def _on_choices_done(self, choices_done: Mapping[str, object]) -> Sequence[CoreEvent]:
        data = self._long_state()
        offer_map = data.get("offer_map", {})
        edited = choices_done.get("edited") or {}
        items = []
        for item_id in choices_done.get("accepted") or ():
            meta = offer_map.get(item_id)
            if meta is None:
                continue
            text = edited.get(item_id, meta["text"])
            items.append({"id": item_id, "term": meta["term"], "text": text, "origin": meta["origin"]})
        final = data.get("final")
        opening = final["opening"] if final else ""
        closing = final["closing"] if final else ""
        # No caller to report a rejection to at this point (the room already
        # finished its choice-list review) -- `choices_done` always commits,
        # unlike a direct `set_questions` call. See the module docstring.
        self._commit_questions(items, opening, closing)
        return (CoreEvent("block_output", {"questions": {
            "count": len(items), "opening": opening, "closing": closing}}),)

    def _commit_questions(self, items: List[dict], opening: str, closing: str) -> None:
        def _upd(cur: dict) -> dict:
            state = cur or self._empty_long_state()
            state["final"] = {"questions": items, "opening": opening, "closing": closing}
            return state

        self._ctx.state.update(LONG_STATE_FILE, _upd)
        guide = long_questions.build_guide(items, opening, closing)
        self._ctx.artefact(f"guide.{self._ctx.language}.md", guide)

    @staticmethod
    def _normalize_items(questions: Sequence[object], *, default_origin: str, id_prefix: str) -> List[dict]:
        items: List[dict] = []
        for i, q in enumerate(questions):
            if isinstance(q, Mapping):
                text = str(q.get("text") or "").strip()
                if not text:
                    continue
                items.append({"id": str(q.get("id") or f"{id_prefix}-{i}"), "term": q.get("term"),
                             "text": text, "origin": str(q.get("origin") or default_origin)})
            else:
                text = str(q or "").strip()
                if not text:
                    continue
                items.append({"id": f"{id_prefix}-{i}", "term": None, "text": text, "origin": default_origin})
        return items

    def _tool_question_list(self) -> dict:
        data = self._long_state()
        final = data.get("final")
        own_count = sum(1 for q in final["questions"] if q.get("origin") == "own") if final else 0
        return {"ok": True, "data": {"terms": data.get("terms", []), "own_count": own_count, "final": final}}

    def _tool_set_questions(self, questions: Sequence[object], opening: Optional[str] = None,
                            closing: Optional[str] = None) -> dict:
        items = self._normalize_items(questions, default_origin="own", id_prefix="own")
        own_count = sum(1 for q in items if q["origin"] == "own")
        if not long_questions.enough_own_questions(own_count, self._own_minimum):
            return {"ok": False, "error": "not_enough_own_questions",
                    "data": {"own_count": own_count, "minimum": self._own_minimum}}
        self._commit_questions(items, opening or "", closing or "")
        return {"ok": True, "data": {"count": len(items), "opening": opening or "", "closing": closing or ""}}

    def _tool_suggest_questions(self, per_term: Optional[int] = None) -> dict:
        data = self._long_state()
        terms = data.get("terms", [])
        suggested = long_questions.suggest_questions_for_terms(self._ctx.llm, self._model, terms, per_term)
        final = data.get("final")
        existing_own = [q for q in final["questions"] if q.get("origin") == "own"] if final else []
        ai_items = [{"id": f"ai-{i}", "term": s["term"], "text": s["question"], "origin": "ai"}
                   for i, s in enumerate(suggested)]
        combined = existing_own + ai_items
        offer = question_selection.build_choice_payload(QUESTIONS_LIST_ID, "Suggested questions", combined)
        offer_map = {q["id"]: {"term": q["term"], "text": q["text"], "origin": q["origin"]} for q in combined}

        def _upd(cur: dict) -> dict:
            state = cur or self._empty_long_state()
            state["offer_map"] = offer_map
            state["pending_offer"] = offer
            return state

        self._ctx.state.update(LONG_STATE_FILE, _upd)
        return {"ok": True, "data": {"offered": offer}}


def make_plugin() -> InterviewQuestionsPlugin:
    return InterviewQuestionsPlugin()
