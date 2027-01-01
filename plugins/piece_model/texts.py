# CoThinker — plugins/piece_model/texts.py: scene text versions per language (issue #72)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`save_scene_text` never overwrites a scene's text: it appends a new
version to `scene["text_versions"][language]`, each carrying its `source`
(the agent, a text run, a person pasting their own draft), and keeps
`scene["text"][language]` as the latest version for the gap list and the
existing structural views to read. A text written in the wrong language
for its field is not refused, only flagged -- `shared.language_guard`
leaves anything it cannot read as undecidable alone.

A save may carry `final=True` (a version a group accepted, per language):
the latest version of that language is then marked `"final": true` and
`scene["final"][language]` is set, without storing the same text twice; a
different text is stored as a new final version. Any later non-final save in
that language clears the scene's flag again. Without `final` nothing changes
for a stored version: its record stays `{"text", "source"}`.

A text the group wrote by hand (`save_manual_text`, source `"group-manual"`, no model
call) is current like any other latest version, but nothing but the group itself replaces
it: `save_scene_text` with another source is refused with `manual_version`, so neither a
translation nor a text run overwrites it. While a text run is busy the group's edit is
not written; it comes back as a `conflict` with a note for the group instead of a silent
overwrite. `final_version` finalises the current text with a given clean-up function.

Saving text is what a stale scene was waiting for, so it clears `stale`.
A save IS a text write: it goes through `PieceStore.update` tagged
`TEXT_RUN_SOURCE`, the same guard that already refuses a text run's own
write while another one is busy (`store.py`)."""
from __future__ import annotations

from typing import Callable

from shared.language_guard import matches_language
from shared.modules import ToolSpec

from .store import Busy, PieceStore, TEXT_RUN_SOURCE
from .structure import scene_by_id


MANUAL_SOURCE = "group-manual"
CONFLICT_NOTE = ("A text run is writing this piece right now. Your text was not saved, so "
                 "nothing is overwritten; try again when the run is done.")


class _ManualKept(Exception):
    """A non-manual save met a manual latest version inside the store lock."""


def _manual_is_latest(scene: dict, language: str) -> bool:
    versions = (scene.get("text_versions") or {}).get(language) or []
    return bool(versions) and versions[-1].get("source") == MANUAL_SOURCE


def _refused(error: str, rev: int) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "rev": rev, "error": error}


def save_scene_text(store: PieceStore, scene: int, language: str, text: str, source: str,
                    final: bool = False) -> dict:
    piece = store.read()
    if scene_by_id(piece, scene) is None:
        return _refused(f"unknown_scene: {scene}", piece.get("rev", 0))
    if source != MANUAL_SOURCE and _manual_is_latest(scene_by_id(piece, scene), language):
        return _refused(f"manual_version: the {language} text is the group's own", piece.get("rev", 0))

    warnings: list[str] = []
    if not matches_language(text, language):
        warnings.append(f"mixed_language: text does not read as {language!r}")

    captured: dict = {}

    def mutate(working: dict) -> None:
        s = scene_by_id(working, scene)
        if source != MANUAL_SOURCE and _manual_is_latest(s, language):
            raise _ManualKept
        versions = s.setdefault("text_versions", {}).setdefault(language, [])
        if final and versions and versions[-1]["text"] == text:
            versions[-1]["final"] = True          # accepting the stored version: no duplicate
        else:
            versions.append({"text": text, "source": source, **({"final": True} if final else {})})
        s.setdefault("text", {})[language] = text
        if final:
            s.setdefault("final", {})[language] = True
        elif "final" in s:
            s["final"][language] = False
        if s.get("stale"):
            s["stale"] = False
        captured["scene"] = s

    try:
        updated = store.update("save_scene_text", TEXT_RUN_SOURCE, mutate)
    except Busy:
        if source == MANUAL_SOURCE:
            return {**_refused("conflict: a text run is busy", piece.get("rev", 0)),
                    "data": {"note": CONFLICT_NOTE}}
        return _refused("busy", piece.get("rev", 0))
    except _ManualKept:
        return _refused(f"manual_version: the {language} text is the group's own", piece.get("rev", 0))

    return {"ok": True, "data": {"scene": captured["scene"]}, "warnings": warnings,
            "rev": updated.get("rev", 0), "error": None}


def save_manual_text(store: PieceStore, scene: int, language: str, text: str) -> dict:
    """The group's own word-exact version: no model call, never replaced by a run."""
    return save_scene_text(store, scene, language, text, MANUAL_SOURCE)


def final_version(store: PieceStore, scene: int, language: str,
                  clean: Callable[[str], str]) -> dict:
    """Finalises the current text of `language` with `clean` and marks it final. The result is
    the group's own version (`group-manual`), so a later run does not replace it."""
    piece = store.read()
    row = scene_by_id(piece, scene)
    if row is None:
        return _refused(f"unknown_scene: {scene}", piece.get("rev", 0))
    current = (row.get("text") or {}).get(language)
    if not current:
        return _refused(f"no_text: no {language} text for scene {scene}", piece.get("rev", 0))
    return save_scene_text(store, scene, language, clean(current), MANUAL_SOURCE, final=True)


def make_tools(store: PieceStore) -> list[ToolSpec]:
    return [
        ToolSpec(
            "save_scene_text",
            "Save a new text version for a scene in one language; refused while a text run is busy.",
            {"type": "object", "properties": {
                "scene": {"type": "integer"},
                "language": {"type": "string"},
                "text": {"type": "string"},
                "source": {"type": "string"},
                "final": {"type": "boolean"}},
             "required": ["scene", "language", "text", "source"]},
            lambda scene, language, text, source, final=False: save_scene_text(
                store, scene, language, text, source, final)),
    ]
