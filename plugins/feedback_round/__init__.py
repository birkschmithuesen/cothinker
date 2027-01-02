# CoThinker — plugins/feedback_round: the feedback-round block (ADR 0008, ADR 0011)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `feedback-round` block: records the one-day format's Feedback cue
per seat and hands each final utterance to condensation (feedback points,
out of scope here) through a `block_output` event.

Consumes `phase` CoreEvents (payload `{"to", ...}`, see `shared/phases.py`):
entering the configured feedback phase (`"phase_id"`, default `"8"`, the
template's Feedback cue) opens feedback mode and starts a fresh round;
leaving it closes feedback mode. Consumes `utterance` CoreEvents (payload
`{"speaker", "text"}`, always one STT final, `gateway/block_host_wiring.py`
`feed_utterance`) while feedback mode is open: every final with a speaker
and non-empty text becomes one feedback entry, addressed by a `text_ref`
so the entry's full text (persisted in this block's own state) can be
looked up later rather than carried on every event. Consumes `action`
CoreEvents whose `intent_id` is `"feedback-round:round"` and whose
`payload.op` is `"new"`: an operator-triggered new round, independent of
any phase change (the room may run several feedback rounds inside the
same cue).

Emits one `block_output` per routed final: `{"from", "feedback": {
"text_ref", "seat"}}` — condense's feedback mode resolves `text_ref` into
feedback points; that extraction is explicitly out of this block's scope.
Also emits a `status` view intent (Surface API, `shared/surface.py`) after
every state change: `{"active", "round", "seats", "keywords"}`. `seats`
counts entries per seat this round; `keywords` is a small, local,
deterministic heuristic (no model call: a block imports only `shared/` and
its own package) that surfaces a handful of distinct content words spoken
this round as an immediate, cheap signal — a different, shallower thing
than condense's feedback points, reset together with the rest of the round
state on every new round.
"""
from __future__ import annotations

import re
from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

__all__ = ["FeedbackRoundPlugin", "make_plugin"]

BLOCK_ID = "feedback-round"
DEFAULT_PHASE_ID = "8"
STATE_FILE = "feedback-round.json"

_WORD_RE = re.compile(r"[A-Za-z]+")
MIN_KEYWORD_LEN = 4
STOPWORDS = frozenset({
    "this", "that", "with", "from", "your", "have", "been", "about",
    "there", "their", "would", "could", "should", "which", "while",
    "they", "them", "then", "than", "also", "just", "very", "much",
    "many", "were", "being", "into", "over", "under", "again", "once",
    "here", "when", "what", "where", "will", "shall", "does", "done",
    "only", "more", "most", "some", "such", "same", "each", "both",
    "other", "another", "every", "still", "even", "like", "feel", "felt",
    "today", "during", "after", "before", "because", "really",
})


def extract_keywords(text: str) -> list[str]:
    """A small, local, deterministic heuristic: lowercase word tokens of
    at least `MIN_KEYWORD_LEN` letters, a stopword list dropped, order
    preserved, duplicates within `text` itself collapsed. Intentionally
    not NLP and not a model call -- see the module docstring."""
    seen: set[str] = set()
    out: list[str] = []
    for match in _WORD_RE.finditer(text):
        word = match.group(0).lower()
        if len(word) < MIN_KEYWORD_LEN or word in STOPWORDS or word in seen:
            continue
        seen.add(word)
        out.append(word)
    return out


class FeedbackRoundPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._phase_id = DEFAULT_PHASE_ID
        self._active = False
        self._round = 0
        self._ref_seq = 0
        self._seats: dict[str, int] = {}
        self._keywords: list[str] = []

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._phase_id = str(config.get("phase_id", DEFAULT_PHASE_ID))
        self._active = False
        self._round = 0
        self._ref_seq = 0
        self._seats = {}
        self._keywords = []

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "phase":
            self._on_phase(ev.payload)
            return ()
        if ev.kind == "action":
            self._on_action(ev.payload)
            return ()
        if ev.kind == "utterance":
            return self._on_utterance(ev.payload)
        return ()

    def stop(self) -> None:
        pass

    # ------------------------------------------------------------- events
    def _on_phase(self, payload: Mapping[str, object]) -> None:
        entering = str(payload.get("to") or "") == self._phase_id
        if entering and not self._active:
            self._active = True
            self._new_round()
        elif not entering and self._active:
            self._active = False
            self._emit_status()

    def _on_action(self, payload: Mapping[str, object]) -> None:
        if payload.get("intent_id") != f"{self.id}:round":
            return
        op = (payload.get("payload") or {}).get("op")
        if op == "new":
            self._new_round()

    def _on_utterance(self, payload: Mapping[str, object]) -> Sequence[CoreEvent]:
        if not self._active:
            return ()
        speaker = payload.get("speaker")
        text = str(payload.get("text") or "").strip()
        if speaker is None or not text:
            return ()
        seat = str(speaker)
        self._ref_seq += 1
        text_ref = f"{self.id}:{self._ref_seq}"
        self._seats[seat] = self._seats.get(seat, 0) + 1
        for word in extract_keywords(text):
            if word not in self._keywords:
                self._keywords.append(word)
        self._save_entry(text_ref, seat, text)
        self._emit_status()
        return (CoreEvent("block_output", {
            "from": self.id,
            "feedback": {"text_ref": text_ref, "seat": seat},
        }),)

    # -------------------------------------------------------------- round
    def _new_round(self) -> None:
        self._round += 1
        self._seats = {}
        self._keywords = []
        self._emit_status()

    # -------------------------------------------------------------- state
    def _save_entry(self, text_ref: str, seat: str, text: str) -> None:
        def add(data: dict) -> dict:
            entries = data.setdefault("entries", {})
            entries[text_ref] = {"seat": seat, "text": text, "round": self._round}
            return data
        self._ctx.state.update(STATE_FILE, add)

    # ------------------------------------------------------------- output
    def _emit_status(self) -> None:
        self._ctx.emit(ViewIntent(
            id=f"{self.id}:status",
            block=self.id,
            kind="status",
            audience="room",
            payload={
                "active": self._active,
                "round": self._round,
                "seats": dict(self._seats),
                "keywords": list(self._keywords),
            },
        ))


def make_plugin() -> FeedbackRoundPlugin:
    return FeedbackRoundPlugin()
