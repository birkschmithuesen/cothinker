# CoThinker — plugins/capture_terms: table-mode term capture
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Building block `capture-terms` (issue #94, issue #88): captures terms
from a session's speech, in one of two modes.

Config (`[[plugins]] id = "capture-terms"`): `mode = "table" | "board"`.

`mode = "table"` -- the one-day format: captures words from a table's
speech and from the discussion evaluation, keeps their history and
confirmations, and announces changes to other blocks and to the wall.

Consumes `utterance` and `segment` events (table speech; the rule-based
`extract_words` captures a candidate word per speaker) and a
`block_output` event carrying `eval_terms` (the discussion evaluation's
own term list, each item `{"term": ..., "replaces": <word or None>}`,
plus `person` and `phase`) -- each eval term is a confirmation, taken
verbatim rather than run through `extract_words`, and a `replaces` match
relabels the superseded word's node in place (ADR 0008: a block never
replaces this via another block's own state, only its own `WordStore`).

Emits three view intents on every change (`words`, `words_history`,
`words_confirmed`, kind `artefact`, audience `room`) and, after each
event that changed the store, one `block_output`
`{"from": "capture-terms", "terms": {"words": ..., "confirmed": ...,
"history": ...}}` -- consumed later by the wall, merge-terms and the
graph, none of which this task implements.

`mode = "board"` -- the long format: a term board fed by the group's
spoken discussion (see `board.py`), with mentions and agreement, merged
only on real meaning equivalence, and the top terms saved automatically
until the group sets its own list through the `set_terms` tool.

Consumes `utterance` and `segment` events: each adds to the board's
transcript and, when `ctx.llm` is set, triggers one `ctx.llm.board_terms
(transcript, board_so_far)` call whose raw reply is validated
(`board.validate`) into the board's entries. Declares one tool,
`set_terms(terms: [str])` -- the group's own list, which stops autosave
until it is cleared or matches the board's own value again.

Emits one `choice_list` view intent `terms:board` (`selectable = false`:
tap-to-select is a later, out-of-scope card) and, after each change, one
`block_output` `{"from": "capture-terms", "terms": {"count": ...,
"saved": ...}}`.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent, ToolSpec
from shared.surface import ViewIntent

from .board import BoardStore
from .table import WordStore, extract_words

BLOCK_ID = "capture-terms"
MODES = ("table", "board")


class CaptureTermsPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._mode = "table"
        self._store: Optional[WordStore] = None
        self._board: Optional[BoardStore] = None

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        mode = config.get("mode", "table") if config else "table"
        if mode not in MODES:
            raise ValueError(f"capture-terms: unsupported mode {mode!r}")
        self._mode = mode
        if mode == "table":
            self._store = WordStore()
        else:
            self._board = BoardStore()

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._mode == "table":
            return self._on_event_table(ev)
        return self._on_event_board(ev)

    def stop(self) -> None:
        pass

    def tools(self) -> list[ToolSpec]:
        if self._mode != "board":
            return []
        return [ToolSpec(
            name="set_terms",
            description="Set the group's own term list, overriding the "
                        "board's auto-saved terms.",
            parameters={
                "type": "object",
                "additionalProperties": False,
                "required": ["terms"],
                "properties": {"terms": {"type": "array", "items": {"type": "string"}}},
            },
            fn=self._set_terms_tool,
        )]

    # ------------------------------------------------ table mode
    def words(self) -> list[dict]:
        return self._store.ranked_words()

    def confirmed_words(self) -> list[dict]:
        return self._store.confirmed_words()

    def history(self) -> list[dict]:
        return self._store.history()

    def _on_event_table(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind in ("utterance", "segment"):
            self._on_speech(ev.payload)
        elif ev.kind == "block_output":
            eval_terms = ev.payload.get("eval_terms")
            if eval_terms is None:
                return ()
            self._on_eval_terms(eval_terms, ev.payload.get("person"))
        else:
            return ()
        self._emit()
        return (CoreEvent("block_output", {"from": self.id, "terms": {
            "words": self.words(), "confirmed": self.confirmed_words(),
            "history": self.history(),
        }}),)

    def _on_speech(self, payload: Mapping[str, object]) -> None:
        text = str(payload.get("text") or "")
        speaker = payload.get("speaker")
        for word in extract_words(text):
            self._store.add_captured(word, speaker)

    def _on_eval_terms(self, eval_terms: Sequence[Mapping[str, object]], person: Optional[str]) -> None:
        persons = [person] if person else []
        for t in eval_terms:
            term = t.get("term")
            if not isinstance(term, str) or not term.strip():
                continue
            replaces = t.get("replaces")
            self._store.add_confirmed(term.strip(), persons,
                                      replaces=replaces if isinstance(replaces, str) else None)

    def _emit(self) -> None:
        self._ctx.emit(ViewIntent(id="words", block=self.id, kind="artefact",
                                  audience="room", payload={"words": self.words()}))
        self._ctx.emit(ViewIntent(id="words-history", block=self.id, kind="artefact",
                                  audience="room", payload={"history": self.history()}))
        self._ctx.emit(ViewIntent(id="words-confirmed", block=self.id, kind="artefact",
                                  audience="room", payload={"confirmed": self.confirmed_words()}))

    # ------------------------------------------------ board mode
    def board_entries(self) -> list[dict]:
        return self._board.entries()

    def saved_terms(self) -> Optional[list[str]]:
        return self._board.saved_terms()

    def _on_event_board(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind in ("utterance", "segment"):
            self._on_board_speech(ev.payload)
        else:
            return ()
        self._emit_board()
        return (CoreEvent("block_output", {"from": self.id, "terms": {
            "count": len(self.board_entries()), "saved": self.saved_terms(),
        }}),)

    def _on_board_speech(self, payload: Mapping[str, object]) -> None:
        text = str(payload.get("text") or "")
        self._board.add_speech(text)
        if self._ctx.llm is None:
            return
        raw_reply = self._ctx.llm.board_terms(self._board.transcript(), self.board_entries())
        self._board.run(raw_reply)
        self._board.autosave()

    def _set_terms_tool(self, terms: Sequence[str]) -> dict:
        self._board.set_terms(terms)
        self._emit_board()
        return {"ok": True, "data": {
            "count": len(self.board_entries()), "saved": self.saved_terms(),
        }}

    def _emit_board(self) -> None:
        self._ctx.emit(ViewIntent(id="terms:board", block=self.id, kind="choice_list",
                                  audience="room",
                                  payload={"terms": self.board_entries(), "selectable": False}))


def make_plugin() -> CaptureTermsPlugin:
    return CaptureTermsPlugin()
