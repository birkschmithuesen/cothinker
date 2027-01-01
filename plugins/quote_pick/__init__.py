# CoThinker — plugins/quote_pick/: propose one verbatim quote per contribution (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Building block `quote-pick` (issue #380, block 1; design spec Q1-Q7).

On `block_output.contribution_ready` it asks the model (if the host handed
one in) for candidates, keeps only those that are verbatim whole units within
the word bounds, ranks them, and falls back to the longest unit without a
usable candidate. It answers with `quote_picked` or `quote_none`. The
criteria are block config: the template's default, overridden by the
instance's `[blocks.quote-pick] criteria`."""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext, PluginError
from shared.modules import CoreEvent

from .pick import MAX_SENTENCES, MAX_WORDS, MIN_WORDS, Unit, fallback, rank, verify
from .reply import parse_reply, system_prompt, user_prompt

BLOCK_ID = "quote-pick"
DEFAULT_MODEL_TIMEOUT_S = 60


class QuotePickPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._criteria: list[str] = []
        self._bounds: dict = {}
        self._timeout_s: float = float(DEFAULT_MODEL_TIMEOUT_S)

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        criteria = config.get("criteria")
        if not isinstance(criteria, list) or not criteria or not all(
                isinstance(c, str) and c.strip() for c in criteria):
            raise PluginError("quote-pick: `criteria` must be a non-empty list of non-empty strings")
        timeout = config.get("model_timeout_s", DEFAULT_MODEL_TIMEOUT_S)
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise PluginError("quote-pick: `model_timeout_s` must be a positive number of seconds")
        self._timeout_s = float(timeout)
        self._ctx = ctx
        self._criteria = [c.strip() for c in criteria]
        self._bounds = {"min_words": int(config.get("min_words", MIN_WORDS)),
                        "max_words": int(config.get("max_words", MAX_WORDS)),
                        "max_sentences": int(config.get("max_sentences", MAX_SENTENCES))}

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind != "block_output":
            return ()
        c = ev.payload.get("contribution_ready")
        if not isinstance(c, Mapping):
            return ()
        return (CoreEvent("block_output", {"from": BLOCK_ID, **self._pick(c)}),)

    def stop(self) -> None:
        pass

    def _trace(self, event: str, **fields) -> None:
        if self._ctx.trace is not None:
            self._ctx.trace(event, fields)

    def _pick(self, c: Mapping) -> dict:
        base = {"contribution_id": c.get("contribution_id"), "question_id": c.get("question_id")}
        transcript = (c.get("transcript") or "").strip()
        if not transcript:
            return {"quote_none": {**base, "reason": "empty_transcript"}}
        unit, source = self._from_model(c, transcript), "model"
        if unit is None:
            unit, source = fallback(transcript, **self._bounds), "fallback"
            self._trace("quote_pick_fallback")
        if unit is None:
            return {"quote_none": {**base, "reason": "no_unit_in_bounds"}}
        return {"quote_picked": {
            **base, "question": c.get("question"), "crew": c.get("crew"), "quote": unit.text,
            "span": {"start": unit.start, "end": unit.end}, "sentences": [unit.first, unit.last],
            "words": unit.words, "source": source}}

    def _from_model(self, c: Mapping, transcript: str) -> Optional[Unit]:
        llm = self._ctx.llm
        if llm is None:
            return None
        language = c.get("language") or self._ctx.language
        try:
            raw = llm.complete(
                system_prompt(language, self._criteria, min_words=self._bounds["min_words"],
                              max_words=self._bounds["max_words"]),
                user_prompt(c.get("question") or "", transcript),
                timeout_s=self._timeout_s)
            candidates = parse_reply(raw)
        except Exception:  # noqa: BLE001 -- a failing model must never cost the poster
            self._trace("quote_pick_model_failed")
            return None
        valid = []
        for text, relevance in candidates:
            result = verify(text, transcript, **self._bounds)
            if isinstance(result, str):
                self._trace("quote_pick_dropped", reason=result)
            else:
                valid.append((result, relevance))
        return rank(valid)


def make_plugin() -> QuotePickPlugin:
    return QuotePickPlugin()
