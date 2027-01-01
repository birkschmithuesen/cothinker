# CoThinker — plugins/piece_model/cards.py: scene cards, write and confirm (issue #72)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A scene card (`card_about`, `points`, `card_quotes`) is written from the
scene's core -- title, what happens, place, cast -- and a quote only ever
survives when it is a verbatim substring of the scene's own verified quote
pool (`scene["quotes_verified"]`); anything the model invents is dropped
before the card is saved. `confirm_scene_card` is the group's own act, not
a second model call -- it only checks a card actually exists to confirm.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, Sequence

from shared.llm import LlmPort
from shared.modules import ToolSpec

from .store import PieceStore
from .structure import scene_by_id

_PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
DEFAULT_PROMPT = "scene_card.{lang}.md"


def load_prompt(language: str, template: str = DEFAULT_PROMPT,
                prompt_dir: Optional[Path] = None) -> str:
    base = Path(prompt_dir) if prompt_dir is not None else _PROMPT_DIR
    return (base / template.format(lang=language)).read_text(encoding="utf-8")


def _cast_names(piece: dict, scene: dict) -> list[str]:
    by_id = {c["id"]: c for c in piece.get("cast", [])}
    return [by_id[i]["name"] for i in scene.get("cast_ids", []) if i in by_id]


def _user_message(piece: dict, scene: dict, language: str) -> str:
    return json.dumps({
        "language": language,
        "title": scene.get("title", ""),
        "what_happens": scene.get("what_happens", ""),
        "place": scene.get("place", ""),
        "cast": _cast_names(piece, scene),
        "verified_quotes": list(scene.get("quotes_verified", [])),
    }, ensure_ascii=False)


def _filtered_quotes(quotes: object, pool: Sequence[str]) -> list[str]:
    """Only a quote that is a verbatim substring of a pool entry survives,
    never the model's own invention -- the single check the written card
    relies on, same rule the condense block applies to its own quotes."""
    kept: list[str] = []
    for q in quotes if isinstance(quotes, list) else ():
        if isinstance(q, str) and q.strip() and any(q in p for p in pool) and q not in kept:
            kept.append(q)
    return kept


def _parse_reply(raw: str) -> dict:
    s = raw.strip()
    start, end = s.find("{"), s.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        data = json.loads(s[start:end + 1])
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _refused(error: str, rev: int) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": error}


def write_scene_card(store: PieceStore, llm: Optional[LlmPort], scene: int, language: str,
                      *, system: Optional[str] = None) -> dict:
    piece = store.read()
    target = scene_by_id(piece, scene)
    if target is None:
        return _refused(f"unknown_scene: {scene}", piece.get("rev", 0))
    if llm is None:
        return _refused("no_llm", piece.get("rev", 0))

    prompt = system if system is not None else load_prompt(language)
    try:
        raw = llm.complete(prompt, _user_message(piece, target, language))
    except Exception as e:  # noqa: BLE001 -- a model failure never half-writes a card
        return _refused(f"llm_failed: {type(e).__name__}", piece.get("rev", 0))

    reply = _parse_reply(raw)
    card_about = reply.get("card_about")
    if not isinstance(card_about, str) or not card_about.strip():
        return _refused("empty_card", piece.get("rev", 0))
    points_raw = reply.get("points")
    points = [p for p in points_raw if isinstance(p, str) and p.strip()] if isinstance(points_raw, list) else []
    quotes = _filtered_quotes(reply.get("quotes"), target.get("quotes_verified", []))

    captured: dict = {}

    def mutate(working: dict) -> None:
        s = scene_by_id(working, scene)
        s["card_about"] = card_about.strip()
        s["points"] = points
        s["card_quotes"] = quotes
        s["card_confirmed"] = False
        captured["scene"] = s

    updated = store.update("write_scene_card", "agent", mutate)
    return {"ok": True, "data": {"scene": captured["scene"]}, "warnings": [],
            "rev": updated.get("rev", 0), "error": None}


def confirm_scene_card(store: PieceStore, scene: int) -> dict:
    piece = store.read()
    target = scene_by_id(piece, scene)
    if target is None:
        return _refused(f"unknown_scene: {scene}", piece.get("rev", 0))
    if not target.get("card_about"):
        return _refused("no_card", piece.get("rev", 0))
    if target.get("card_confirmed"):
        return {"ok": True, "data": {"scene": target}, "warnings": ["already confirmed"],
                "rev": piece.get("rev", 0), "error": None}

    captured: dict = {}

    def mutate(working: dict) -> None:
        s = scene_by_id(working, scene)
        s["card_confirmed"] = True
        captured["scene"] = s

    updated = store.update("confirm_scene_card", "agent", mutate)
    return {"ok": True, "data": {"scene": captured["scene"]}, "warnings": [],
            "rev": updated.get("rev", 0), "error": None}


def make_tools(store: PieceStore, llm: Optional[LlmPort]) -> list[ToolSpec]:
    return [
        ToolSpec(
            "write_scene_card",
            "Write a scene card from its core and verified quotes only.",
            {"type": "object", "properties": {
                "scene": {"type": "integer"}, "language": {"type": "string"}},
             "required": ["scene", "language"]},
            lambda scene, language: write_scene_card(store, llm, scene, language)),
        ToolSpec(
            "confirm_scene_card", "The group confirms a scene's card.",
            {"type": "object", "properties": {"scene": {"type": "integer"}},
             "required": ["scene"]},
            lambda scene: confirm_scene_card(store, scene)),
    ]
