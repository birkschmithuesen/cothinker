# CoThinker — plugins/quote_anchoring: quotes anchored to scenes (issue #73)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `quote-anchoring` block (long format): it indexes the group's recorded
interviews, lets the agent search them, anchors quotes to scenes only when they
are verbatim, and runs the interview-selection step (propose, adopt and reject
passages per scene).

Config: none. Set `state_scope = "group"` in the template's block config so the
index lives in the group's project folder and outlives a session (same pattern
as `piece-model`); without it the index is the session's.

Consumes `block_output` events carrying `interview_ended` (`{"id", "name",
"segments": [{"speaker", "text"}]}`): each ended interview's segments join the
index. Everything else is ignored. Emits no event and no view intent.

Tools (envelope `{"ok", "data", "warnings", "rev", "error"}`; `ok=False` always
carries `error` as `"<code>: <detail>"`):
* `search_material(query, limit=10)` (read-only): `hits` and `searched_segments`.
* `assign_material(scene, segment_id, quote)`: anchors a quote to a scene; fails
  with `quote_not_verbatim` unless the quote is verbatim in that segment.
* `set_verbatim(scene, on)`: per scene, default on. Off lets `assign_material`
  and `adopt_passage` accept a quote that is not verbatim; it is stored with
  `verbatim: false` and the call carries a warning. `propose_passages` always
  verifies what the model quotes, whatever this switch says.
* `propose_passages(scene)`: one selection step; a rejected passage is never
  offered again for that scene.
* `adopt_passage(scene, passage_id)`, `reject_passages(scene, ids)`.
* `correct_material(segment_id, text)`: replaces a segment's text; the previous
  text stays in `history`.

State: one file, `state.json`, in this block's state folder (see `index.py`).
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent, ToolSpec
from shared.text_match import is_verbatim

from . import passages
from .index import Index

__all__ = ["QuoteAnchoringPlugin", "make_plugin"]

BLOCK_ID = "quote-anchoring"
DEFAULT_LIMIT = 10


def _ok(data: dict, rev: Optional[int], warnings: Sequence[str] = ()) -> dict:
    return {"ok": True, "data": data, "warnings": list(warnings), "rev": rev, "error": None}


def _fail(error: str, rev: Optional[int] = None, warnings: Sequence[str] = ()) -> dict:
    return {"ok": False, "data": {}, "warnings": list(warnings), "rev": rev, "error": error}


def _int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class QuoteAnchoringPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._index: Optional[Index] = None

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._index = Index(ctx.state)

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind != "block_output":
            return ()
        ended = ev.payload.get("interview_ended")
        if isinstance(ended, Mapping):
            self._index.add_interview(ended.get("id"), ended.get("name"), ended.get("segments"))
        return ()

    def stop(self) -> None:
        pass

    # --- tools ----------------------------------------------------------------
    def tools(self) -> Sequence[ToolSpec]:
        scene = {"type": "integer"}
        return [
            ToolSpec("search_material",
                     "Search the recorded interviews. Returns the best segments and how many segments were searched.",
                     {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}},
                      "required": ["query"]}, self.search_material, read_only=True),
            ToolSpec("assign_material",
                     "Anchor a quote of one interview segment to a scene. The quote must be verbatim in that segment.",
                     {"type": "object", "properties": {"scene": scene, "segment_id": {"type": "string"},
                                                       "quote": {"type": "string"}},
                      "required": ["scene", "segment_id", "quote"]}, self.assign_material),
            ToolSpec("propose_passages",
                     "Run the interview-selection step for one scene: propose passages from the recorded interviews.",
                     {"type": "object", "properties": {"scene": scene}, "required": ["scene"]},
                     self.propose_passages),
            ToolSpec("adopt_passage", "Accept a proposed passage and link it to its scene.",
                     {"type": "object", "properties": {"scene": scene, "passage_id": {"type": "string"}},
                      "required": ["scene", "passage_id"]}, self.adopt_passage),
            ToolSpec("reject_passages", "Reject proposed passages of a scene; they are never offered again.",
                     {"type": "object", "properties": {"scene": scene,
                                                       "ids": {"type": "array", "items": {"type": "string"}}},
                      "required": ["scene", "ids"]}, self.reject_passages),
            ToolSpec("correct_material",
                     "Correct the text of one interview segment. The original stays in the history.",
                     {"type": "object", "properties": {"segment_id": {"type": "string"}, "text": {"type": "string"}},
                      "required": ["segment_id", "text"]}, self.correct_material),
            ToolSpec("set_verbatim", "Switch whether a scene requires verbatim quotes (default: required).",
                     {"type": "object", "properties": {"scene": scene, "on": {"type": "boolean"}},
                      "required": ["scene", "on"]}, self.set_verbatim),
        ]

    def search_material(self, query: str, limit: int = DEFAULT_LIMIT) -> dict:
        hits, searched = self._index.search(query, limit)
        return _ok({"hits": hits, "searched_segments": searched}, self._index.read()["rev"])

    def assign_material(self, scene: int, segment_id: str, quote: str) -> dict:
        out, warnings = passages.assign(self._index, scene, segment_id, quote)
        if "error" in out:
            return _fail(out["error"], self._index.read()["rev"])
        return _ok({"scene": scene, "assigned": out["assigned"]}, out["state"]["rev"], warnings)

    def propose_passages(self, scene: int) -> dict:
        if self._ctx.llm is None:
            return _fail("no_llm: passage selection needs a model")
        try:
            data = passages.propose(self._index, self._ctx.llm, scene, self._ctx.language)
        except Exception as e:  # noqa: BLE001 -- a model failure is a tool result, not a crash
            return _fail(f"llm_failed: {type(e).__name__}")
        rev = data.pop("rev")
        return _ok(data, rev)

    def adopt_passage(self, scene: int, passage_id: str) -> dict:
        out, warnings = passages.adopt(self._index, scene, passage_id)
        if "error" in out:
            return _fail(out["error"], self._index.read()["rev"])
        return _ok({"scene": scene, "passage": out["passage"]}, out["state"]["rev"], warnings)

    def reject_passages(self, scene: int, ids: list) -> dict:
        out, warnings = passages.reject(self._index, scene, ids)
        if "error" in out:
            return _fail(out["error"], self._index.read()["rev"], warnings)
        return _ok({"scene": scene, "rejected": out["rejected"]}, out["state"]["rev"], warnings)

    def correct_material(self, segment_id: str, text: str) -> dict:
        status, state = self._index.correct(segment_id, text)
        rev = self._index.read()["rev"]
        if status in ("unknown_segment", "empty_text"):
            detail = segment_id if status == "unknown_segment" else "the corrected text is empty"
            return _fail(f"{status}: {detail}", rev)
        if status == "no_change":
            return _ok({"segment_id": segment_id, "changed": False}, rev, ["text is already the same"])
        seg_text = next(sg["text"] for sg in state["segments"] if sg["id"] == segment_id)
        stale = sorted(k for k, sc in state["scenes"].items() for a in sc["assigned"]
                       if a["segment_id"] == segment_id and a["verbatim"]
                       and not is_verbatim(a["quote"], seg_text))
        warnings = [f"scene {k} holds a quote of this segment that is no longer verbatim" for k in stale]
        return _ok({"segment_id": segment_id, "changed": True}, state["rev"], warnings)

    def set_verbatim(self, scene: int, on: bool) -> dict:
        state = passages.set_verbatim(self._index, scene, on)
        return _ok({"scene": scene, "verbatim": bool(on)}, state["rev"])


def make_plugin() -> QuoteAnchoringPlugin:
    return QuoteAnchoringPlugin()
