# CoThinker — plugins/characters: character sheets, speaking style, source,
# speaker detection (issue #76)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `characters` block (long format): a character sheet per figure --
language profile, speaking style, source -- plus speaker detection in
scene texts. Figure creation itself stays with piece-model (`add_figure`);
this block only attaches sheet data to a figure name the group already
uses there, in its own state (`ctx.state`), never by writing the piece.

`profile.py` and `speakers.py` carry pure, ported analysis (a language
profile's quote check, a scene's speaker counts); `manner.py` the
speaking-style invariant (the group's own text, never auto-overwritten,
a real change marks known scenes stale); `figures.py` the tools
(`character_sheet`, `set_speaking_style`, `set_figure_source`) a block
host exposes to the agent.

`on_event` consumes `block_output {"from": "piece-model", "output":
"figure_scenes", "figure": <name>, "scenes": [<id>, ...]}`: which scenes a
figure's lines already appear in, so a later `set_speaking_style` can mark
exactly those stale instead of none at all. No template wires piece-model
and characters together yet, so piece-model does not emit this today;
until it does, `set_speaking_style`'s own `scenes` argument is the only
path. A successful tool call still raises the block host's own generic
`block_output` (shared/blocks.py's `call_tool`); nothing further is
emitted here.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.modules import CoreEvent, ToolSpec

from .figures import make_tools
from .manner import note_scenes
from .store import CharactersStore

BLOCK_ID = "characters"


class CharactersPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._store: Optional[CharactersStore] = None

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._store = CharactersStore(ctx.state)

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind != "block_output" or self._store is None:
            return ()
        payload = ev.payload
        if payload.get("from") != "piece-model" or payload.get("output") != "figure_scenes":
            return ()
        figure = payload.get("figure")
        scenes = payload.get("scenes")
        if isinstance(figure, str) and figure and isinstance(scenes, list):
            self._store.update_entry(figure, lambda entry: note_scenes(entry, scenes))
        return ()

    def stop(self) -> None:
        pass

    def tools(self) -> Sequence[ToolSpec]:
        return make_tools(self._store) if self._store is not None else []


def make_plugin() -> CharactersPlugin:
    return CharactersPlugin()
