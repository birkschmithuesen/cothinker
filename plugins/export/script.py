# CoThinker — plugins/export/script.py: the stage script as Markdown or plain text
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Renders a piece (`blocks.piece_model.store`'s shape: `title`, `frame`
{`place`, `time`}, `cast` [{`id`, `name`}], `scenes` [{`order`, `title`,
`text`: {language: text}, `removed`?}]) into one script document: the
title, the front matter (cast and setting, each only when the piece has
one), the scene list, then every scene with its current text in the
requested language or a placeholder when it has none yet.

Ported from the previous long-format application's `vorspann.py` (front
matter) and `szenenfolge.textbuch()` (the scene-by-scene Markdown): both
were pure, deterministic functions with no model call, same here. `fmt =
"txt"` drops the Markdown decoration (`#`, `-`) for a plain-text reading
copy; the content and section order are otherwise identical.
"""
from __future__ import annotations

from typing import Mapping, Sequence

PLACEHOLDER = "(not yet written)"
FORMATS = ("md", "txt")


def ordered_scenes(piece: Mapping) -> list[dict]:
    """The piece's scenes, soft-removed ones excluded, in stage order."""
    scenes = [s for s in piece.get("scenes", []) if not s.get("removed", False)]
    return sorted(scenes, key=lambda s: s.get("order", 0))


def _heading(text: str, fmt: str) -> str:
    return f"## {text}" if fmt == "md" else text


def _bullet(text: str, fmt: str) -> str:
    return f"- {text}" if fmt == "md" else text


def _scene_heading(scene: Mapping, fmt: str) -> str:
    title = (scene.get("title") or "").strip()
    head = f"Scene {scene.get('order')}" + (f": {title}" if title else "")
    return _heading(head, fmt)


def render(piece: Mapping, language: str, fmt: str = "md") -> str:
    """The whole script document for `language`. Raises `ValueError` for an
    unsupported `fmt`."""
    if fmt not in FORMATS:
        raise ValueError(f"unsupported format: {fmt!r} (one of {FORMATS})")
    title = (piece.get("title") or "Script").strip()
    lines = [f"# {title}" if fmt == "md" else title, ""]

    cast = piece.get("cast") or []
    if cast:
        lines.append(_heading("Cast", fmt))
        for person in cast:
            name = person.get("name", "") if isinstance(person, Mapping) else str(person)
            lines.append(_bullet(name, fmt))
        lines.append("")

    frame = piece.get("frame") or {}
    place, time = (frame.get("place") or "").strip(), (frame.get("time") or "").strip()
    if place or time:
        lines.append(_heading("Setting", fmt))
        lines.append(", ".join(part for part in (place, time) if part))
        lines.append("")

    scenes = ordered_scenes(piece)
    if scenes:
        lines.append(_heading("Scenes", fmt))
        for scene in scenes:
            order, title_part = scene.get("order"), (scene.get("title") or "").strip()
            label = f"{order}. {title_part}" if title_part else f"{order}. Scene {order}"
            lines.append(label)
        lines.append("")

    for scene in scenes:
        lines.append(_scene_heading(scene, fmt))
        text = (scene.get("text") or {}).get(language, "")
        lines.append(text.strip() if isinstance(text, str) and text.strip() else PLACEHOLDER)
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def artefact_extension(fmt: str) -> str:
    """The artefact file keeps a `.md` extension in every format: the only
    artefact writer wired today (`gateway/block_host_wiring.py`'s
    `_host_artefact_writer`) accepts no other extension (issue #85). The
    `fmt` argument still decides the rendered content (Markdown decoration
    or plain text), only the file name's suffix does not follow it."""
    return "md"


def artefact_name(language: str, fmt: str) -> str:
    if fmt == "md":
        return f"script-{language}.md"
    return f"script-{language}-{fmt}.{artefact_extension(fmt)}"
