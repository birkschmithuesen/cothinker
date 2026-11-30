# CoThinker — blocks/contrast_pairs: contrast pairs for the sort step and the wall
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Building block `contrast-pairs` (issue #96): the sort step of a table's
one-day format. Takes over the sort concern from the previous one-day hub
and moves it onto the core block contract.

Consumes `block_output` events carrying `out`: `{"persons": {placeholder:
[bullets]}, "shared": [ranked terms], "terms": [{"wid", "label",
"quotes"}]}` -- the table's finished bullets, ranked shared terms and
(for the wall) its current term graph, as the capture/merge-terms blocks
of this format will emit them. Consumes `phase` events: entering cue `5`
(the sort step) runs the one contrast-pairs model call and the one wall-
themes model call, each at most once per table per entry.

Emits the view intent `sort:pairs` (kind `status`, audience `room`) for
the phone, and `graph:wall-themes` (kind `graph`, audience `room`) for
the wall -- rendering the wall itself (External Display) is a separate,
not-yet-built surface; this block only produces the intent. Emits
`block_output {"pairs": [...]}` once the sort step's one model call has
answered.

The model calls go through an injectable `call(system, user) -> str`
(the constructor's `pairs_call`/`themes_call`, matching
`blocks/topics/title.py`'s pattern): this repository's current agent
seam (`ctx.agent`, `shared/lane_port.py`) is callback-based, built for a
running conversation, not a single blocking turn, so without an injected
call this block degrades to "no pairs shown" rather than guessing at a
synchronous protocol a later card has not wired yet.
"""
from __future__ import annotations

from typing import Callable, Mapping, Optional, Sequence

from shared.blocks import BLOCK_API_VERSION, BlockContext
from shared.modules import CoreEvent
from shared.surface import ViewIntent

from . import sort, sort_themes, wall_themes

BLOCK_ID = "contrast-pairs"
SORT_PHASE = "5"
STATE_FILE = "sortieren.json"

ModelCall = Callable[[str, str], str]


def _inert_call(system: str, user: str) -> str:
    return ""


class ContrastPairsBlock:
    id = BLOCK_ID
    api_version = BLOCK_API_VERSION

    def __init__(self, *, pairs_call: Optional[ModelCall] = None,
                 themes_call: Optional[ModelCall] = None) -> None:
        self._pairs_call = pairs_call
        self._themes_call = themes_call
        self._ctx: Optional[BlockContext] = None
        self._language = "en"
        self._material = sort.Material({})
        self._terms: tuple = ()
        self._entered = False

    def start(self, ctx: BlockContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._language = ctx.language or "en"

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "block_output":
            out = ev.payload.get("out")
            if isinstance(out, Mapping):
                self._on_out(out)
            return ()
        if ev.kind == "phase" and not self._entered and ev.payload.get("to") == SORT_PHASE:
            self._entered = True
            return self._enter_sort(str(ev.payload.get("cause") or "operator"))
        return ()

    def stop(self) -> None:
        pass

    def _on_out(self, out: Mapping[str, object]) -> None:
        persons = out.get("persons") if isinstance(out.get("persons"), Mapping) else {}
        shared = out.get("shared") if isinstance(out.get("shared"), list) else []
        self._material = sort.Material(
            persons={str(p): [str(b) for b in bs if isinstance(b, str)]
                     for p, bs in persons.items() if isinstance(bs, list)},
            shared=[str(s) for s in shared if isinstance(s, str)])
        terms = out.get("terms") if isinstance(out.get("terms"), list) else []
        self._terms = tuple(
            wall_themes.TermIn(wid=str(t["wid"]), label=str(t.get("label") or ""),
                               quotes=tuple(str(q) for q in (t.get("quotes") or [])))
            for t in terms if isinstance(t, Mapping) and t.get("wid"))

    def _enter_sort(self, entered_by: str) -> Sequence[CoreEvent]:
        params = sort.SortParams()
        step = sort.SortStep(params, self._ctx.clock)
        step.enter(0, None, entered_by, self._material, self._language)
        step.on_settle()
        persons = self._material.speakers()
        pairs_call = self._pairs_call or _inert_call
        result = sort_themes.run(pairs_call, self._material, params, self._language, persons)
        step.on_themes(result)
        self._ctx.state.write(STATE_FILE, step.snapshot())
        self._ctx.emit(ViewIntent(id="sort:pairs", block=self.id, kind="status", audience="room",
                                  payload={"pairs": step.snapshot()["pairs"], "state": result.state,
                                           "reason": result.reason}))
        self._emit_wall_themes()
        pairs = list(result.themes) if result.state == "shown" else []
        return (CoreEvent("block_output", {"pairs": pairs}),)

    def _emit_wall_themes(self) -> None:
        if not self._terms:
            return
        material = wall_themes.Material(terms=self._terms, language=self._language)
        themes_call = self._themes_call or _inert_call
        result = wall_themes.run(themes_call, material, scope="table",
                                 now_ms=int(self._ctx.clock() * 1000),
                                 nearest=lambda wid, themes: 0)
        if result is not None:
            self._ctx.emit(ViewIntent(id="graph:wall-themes", block=self.id, kind="graph",
                                      audience="room", payload=result.to_json()))


def make_block() -> ContrastPairsBlock:
    return ContrastPairsBlock()
