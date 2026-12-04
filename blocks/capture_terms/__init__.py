# CoThinker — blocks/capture_terms: table-mode term capture
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Building block `capture-terms` (issue #94): captures words from a
table's speech and from the discussion evaluation, keeps their history
and confirmations, and announces changes to other blocks and to the wall.

Config (`[[blocks]] id = "capture-terms"`): `mode = "table"` is the only
supported mode today; the long format's term board is a separate task.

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
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.blocks import BLOCK_API_VERSION, BlockContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

from .table import WordStore, extract_words

BLOCK_ID = "capture-terms"


class CaptureTermsBlock:
    id = BLOCK_ID
    api_version = BLOCK_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[BlockContext] = None
        self._store = WordStore()

    def start(self, ctx: BlockContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        mode = config.get("mode", "table") if config else "table"
        if mode != "table":
            raise ValueError(f"capture-terms: unsupported mode {mode!r}")

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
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

    def stop(self) -> None:
        pass

    def words(self) -> list[dict]:
        return self._store.ranked_words()

    def confirmed_words(self) -> list[dict]:
        return self._store.confirmed_words()

    def history(self) -> list[dict]:
        return self._store.history()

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


def make_block() -> CaptureTermsBlock:
    return CaptureTermsBlock()
