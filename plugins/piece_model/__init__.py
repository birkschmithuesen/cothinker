# CoThinker — plugins/piece_model: the InScribe piece, one per group (issue #69)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `piece-model` block (long format, ADR 0011): one JSON piece per
group, kept in the group's project folder and written only through
`PieceStore` (lock, revision counter, history snapshots, undo as a new
revision, a busy flag while a text run writes).

`make_block()` registers it with the block host: the piece lives in the
block's own state (`ctx.state`, group-scoped in the production format, so it
outlives a session), the agent reaches the read, structure, decision,
pending-outcome and question tools through the host's tool endpoint, and
`PieceEvents` stores the scene texts other blocks hand it over the event bus.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent, ToolSpec

from . import cards, tools_decisions, tools_final, tools_pending, tools_questions, tools_read, tools_structure
from .events import BLOCK_ID, PieceEvents
from .store import PieceStore


class PieceModelPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._store: Optional[PieceStore] = None
        self._events: Optional[PieceEvents] = None
        self._languages: Sequence[str] = ()

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._store = PieceStore(ctx.state)
        self._events = PieceEvents(self._store)
        instance_languages = tuple(getattr(ctx.instance, "languages", ()) or ())
        self._languages = instance_languages or (ctx.language,)

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        return self._events.on_event(ev) if self._events is not None else ()

    def stop(self) -> None:
        pass

    def tools(self) -> Sequence[ToolSpec]:
        store = self._store
        if store is None:
            return []
        return [*tools_read.make_tools(store, self._languages),
                *tools_structure.make_tools(store),
                *tools_decisions.make_tools(store),
                *tools_pending.make_tools(store),
                *tools_questions.make_tools(store),
                *tools_final.make_tools(store),
                # only the group's confirmation: writing a card needs an llm port this block lacks
                *(t for t in cards.make_tools(store, None) if t.name == "confirm_scene_card")]


def make_plugin() -> PieceModelPlugin:
    return PieceModelPlugin()
