# CoThinker — plugins/piece_model/tools_structure.py: structure tools (issue #70)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The tools through which the agent changes the piece's structure: frame,
cast, scenes, their order and soft removal, plus undo. Each wraps a pure
`structure.py` function in the fixed result envelope and only calls
`PieceStore.update` when that function reports an actual change, so a
no-op never bumps `rev` or snapshots history."""
from __future__ import annotations

from typing import Callable

from shared.modules import ToolSpec

from . import structure
from .store import PieceStore
from .views import piece_summary


def _envelope(result: dict, rev: int) -> dict:
    if not result["ok"]:
        return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": result["error"]}
    return {"ok": True, "data": result["data"], "warnings": result["warnings"], "rev": rev, "error": None}


def _run(store: PieceStore, tool: str, apply: Callable[[dict], dict]) -> dict:
    decision_piece = store.read()
    decision = apply(decision_piece)
    if not decision["ok"] or not decision["changed"]:
        return _envelope(decision, decision_piece.get("rev", 0))

    captured: dict = {}

    def mutate(working: dict) -> None:
        captured["result"] = apply(working)

    updated = store.update(tool, "agent", mutate)
    return _envelope(captured["result"], updated.get("rev", 0))


def set_frame(store: PieceStore, field: str, value) -> dict:
    return _run(store, "set_frame", lambda piece: structure.set_frame(piece, field, value))


def add_figure(store: PieceStore, name: str, role: str | None = None,
               description: str | None = None, scene: int | None = None) -> dict:
    return _run(store, "add_figure",
                lambda piece: structure.add_figure(piece, name, role, description, scene))


def add_scene(store: PieceStore, title: str, what_happens: str | None = None,
               place: str | None = None, cast: list[str] | None = None,
               form: str | None = None, after: int | None = None) -> dict:
    return _run(store, "add_scene",
                lambda piece: structure.add_scene(piece, title, what_happens, place, cast, form, after))


def revise_scene(store: PieceStore, scene: int, place: str | None = None,
                  cast: list[str] | None = None, cast_extra: list[str] | None = None,
                  title: str | None = None, what_happens: str | None = None,
                  form: str | None = None, style: str | None = None,
                  card_type: str | None = None, card_about: str | None = None,
                  points_add: list[str] | None = None, points_remove: list[str] | None = None,
                  reopen: bool = False, cues: dict | None = None) -> dict:
    return _run(store, "revise_scene", lambda piece: structure.revise_scene(
        piece, scene, place, cast, cast_extra, title, what_happens, form, style,
        card_type, card_about, points_add, points_remove, reopen, cues))


def reorder_scenes(store: PieceStore, order: list[int]) -> dict:
    return _run(store, "reorder_scenes", lambda piece: structure.reorder_scenes(piece, order))


def remove_item(store: PieceStore, kind: str, id: int) -> dict:
    return _run(store, "remove_item", lambda piece: structure.remove_item(piece, kind, id))


def undo_last_change(store: PieceStore) -> dict:
    piece = store.undo()
    return {"ok": True, "data": piece_summary(piece), "warnings": [], "rev": piece.get("rev", 0),
             "error": None}


def make_tools(store: PieceStore) -> list[ToolSpec]:
    return [
        ToolSpec(
            "set_frame", "Set one frame field; a value change marks the piece's header stale.",
            {"type": "object", "properties": {
                "field": {"type": "string", "enum": sorted(structure.FRAME_FIELDS)},
                "value": {}},
             "required": ["field", "value"]},
            lambda field, value: set_frame(store, field, value)),
        ToolSpec(
            "add_figure", "Add a cast member, or add an existing one to a scene.",
            {"type": "object", "properties": {
                "name": {"type": "string"},
                "role": {"type": "string"},
                "description": {"type": "string"},
                "scene": {"type": "integer"}},
             "required": ["name"]},
            lambda name, role=None, description=None, scene=None:
                add_figure(store, name, role, description, scene)),
        ToolSpec(
            "add_scene", "Add a scene; a near-duplicate of a live scene is reused, not duplicated.",
            {"type": "object", "properties": {
                "title": {"type": "string"},
                "what_happens": {"type": "string"},
                "place": {"type": "string"},
                "cast": {"type": "array", "items": {"type": "string"}},
                "form": {"type": "string"},
                "after": {"type": "integer"}},
             "required": ["title"]},
            lambda title, what_happens=None, place=None, cast=None, form=None, after=None:
                add_scene(store, title, what_happens, place, cast, form, after)),
        ToolSpec(
            "revise_scene", "Revise a scene; a place change marks it and every mentioning scene stale.",
            {"type": "object", "properties": {
                "scene": {"type": "integer"},
                "place": {"type": "string"},
                "cast": {"type": "array", "items": {"type": "string"}},
                "cast_extra": {"type": "array", "items": {"type": "string"}},
                "title": {"type": "string"},
                "what_happens": {"type": "string"},
                "form": {"type": "string"},
                "style": {"type": "string"},
                "card_type": {"type": "string"},
                "card_about": {"type": "string"},
                "points_add": {"type": "array", "items": {"type": "string"}},
                "points_remove": {"type": "array", "items": {"type": "string"}},
                "reopen": {"type": "boolean"},
                "cues": {"type": "object", "properties": {
                    k: {"type": "string"} for k in structure.CUE_KINDS}}},
             "required": ["scene"]},
            lambda scene, place=None, cast=None, cast_extra=None, title=None, what_happens=None,
                   form=None, style=None, card_type=None, card_about=None, points_add=None,
                   points_remove=None, reopen=False, cues=None:
                revise_scene(store, scene, place, cast, cast_extra, title, what_happens, form,
                             style, card_type, card_about, points_add, points_remove, reopen, cues)),
        ToolSpec(
            "reorder_scenes", "Reorder the live scenes; a real reorder marks the header stale.",
            {"type": "object", "properties": {
                "order": {"type": "array", "items": {"type": "integer"}}},
             "required": ["order"]},
            lambda order: reorder_scenes(store, order)),
        ToolSpec(
            "remove_item", "Soft-delete a scene or figure; repeating it is a no-op.",
            {"type": "object", "properties": {
                "kind": {"type": "string", "enum": ["scene", "figure"]},
                "id": {"type": "integer"}},
             "required": ["kind", "id"]},
            lambda kind, id: remove_item(store, kind, id)),
        ToolSpec(
            "undo_last_change", "Undo the most recent write; restores the prior state as a new revision.",
            {"type": "object", "properties": {}},
            lambda: undo_last_change(store)),
    ]
