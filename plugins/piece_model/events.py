# CoThinker — plugins/piece_model/events.py: the piece's side of the event bus
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The piece stays the only writer of the piece: blocks hand it text over the event bus.

`PieceEvents.on_event` consumes `block_output {"from": "write-text", "text": {"scene", "language",
"text", "source"[, "final"]}}` and stores it with `save_scene_text` (a `final: true` payload marks
the existing version final). It answers with `block_output {"from": "piece-model", "scene_cards":
[...]}`, the piece's live scenes as the piece holds them (`id`, `order`, `title`, `place`, `cues`, `card_type`,
`card_about`, `points`, `card_quotes`, `card_confirmed`, `text`, `final`, `text_versions`), which
is what write-text reads its cards from. The same output follows the host's own
`block_output {"from": "piece-model", "tool_call": {"tool": ...}}` after a successful `add_scene`,
`revise_scene`, `confirm_scene_card`, `reorder_scenes`, `remove_item` or `undo_last_change`, so a
scene, place, cue, confirmation, order or removal changed after the last text save reaches the
export block too. A refused save is reported as `block_output {"from":
"piece-model", "text_refused": {"scene", "language", "error"}}`. The production surface's
edit action (`action` with `kind` `edit` and a `{"scene", "language", "text"}` payload) is stored
as a `group-manual` version and answered the same way (a busy run adds a `note`). With
`"finalize": true` (and no text) the same action finalises the stored text of that language.

The class is a handler on a `PieceStore`; registering it as a block in a session is the later
wiring issue."""
from __future__ import annotations

from typing import Mapping, Sequence

from shared.modules import CoreEvent

from .store import PieceStore, live
from .texts import save_manual_text, save_scene_text
from .tools_final import finalize_scene_text

BLOCK_ID = "piece-model"
TEXT_SOURCES = ("write-text",)
# Every tool that changes a live scene row (place, cues, card, order, removal, existence) without a
# text save. Decided per tool, see the export README: in = add_scene, revise_scene, confirm_scene_card,
# reorder_scenes, remove_item, undo_last_change. Out = set_frame, add_figure (no scene field the pack
# reads), the decision/question/pending tools (land_outcomes only lands decisions and questions),
# write_scene_card (not a registered tool; its text path is the text save) and finalize_version (the
# pack reads no text or final flag; the manual finalise action already re-emits).
CARD_CHANGING_TOOLS = ("add_scene", "revise_scene", "confirm_scene_card", "reorder_scenes", "remove_item",
                       "undo_last_change")
CARD_FIELDS = ("id", "order", "title", "place", "cues", "card_type", "card_about", "points", "card_quotes",
               "card_confirmed", "text", "final", "text_versions")


def _rows(store: PieceStore) -> list[dict]:
    return [{k: s[k] for k in CARD_FIELDS if k in s} for s in live(store.read())]


def scene_cards_event(store: PieceStore) -> CoreEvent:
    return CoreEvent("block_output", {"from": BLOCK_ID, "scene_cards": _rows(store)})


def scene_rows_event(store: PieceStore) -> CoreEvent:
    """The answer to a surface's query. It carries `scene_rows`, not `scene_cards`: blocks read
    `scene_cards` as "the piece changed" (write-text saves its book, export writes its cache), and a
    read-only poll must not trigger that."""
    return CoreEvent("block_output", {"from": BLOCK_ID, "scene_rows": _rows(store)})


class PieceEvents:
    def __init__(self, store: PieceStore) -> None:
        self.store = store

    def _manual_edit(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        """A `UserAction(kind="edit", payload={"scene", "language", "text"})` from the production
        surface: the group's word-exact text, saved as a `group-manual` version. A refusal (a
        text run is busy, unknown scene) is answered with a `text_refused` note for the group."""
        body = ev.payload.get("payload")
        if not isinstance(body, Mapping):
            return ()
        scene, language, text = (body.get(k) for k in ("scene", "language", "text"))
        finalize = body.get("finalize") is True          # the Finalise button: no text travels
        if (not isinstance(scene, int) or isinstance(scene, bool) or not isinstance(language, str)
                or not (finalize or isinstance(text, str))):
            return ()
        result = (finalize_scene_text(self.store, scene, language) if finalize
                  else save_manual_text(self.store, scene, language, text))
        if not result["ok"]:
            return [CoreEvent("block_output", {"from": BLOCK_ID, "text_refused": {
                "scene": scene, "language": language, "error": result["error"],
                "note": result["data"].get("note", "")}})]
        return [scene_cards_event(self.store)]

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        payload = ev.payload
        if ev.kind == "action" and payload.get("kind") == "edit":
            return self._manual_edit(ev)
        if ev.kind == "block_output" and "scene_cards_query" in payload:
            return [scene_rows_event(self.store)]        # a surface asks for the live scenes
        if ev.kind == "block_output" and payload.get("from") == BLOCK_ID:
            call = payload.get("tool_call")
            if isinstance(call, Mapping) and call.get("tool") in CARD_CHANGING_TOOLS:
                return [scene_cards_event(self.store)]
            return ()
        if ev.kind != "block_output" or payload.get("from") not in TEXT_SOURCES:
            return ()
        body = payload.get("text")
        if not isinstance(body, Mapping):
            return ()
        scene, language, text, source = (body.get(k) for k in ("scene", "language", "text", "source"))
        if (not isinstance(scene, int) or isinstance(scene, bool) or not isinstance(language, str)
                or not isinstance(text, str) or not isinstance(source, str)):
            return ()
        result = save_scene_text(self.store, scene, language, text, source, final=body.get("final") is True)
        if not result["ok"]:
            return [CoreEvent("block_output", {"from": BLOCK_ID, "text_refused": {
                "scene": scene, "language": language, "error": result["error"]}})]
        return [scene_cards_event(self.store)]
