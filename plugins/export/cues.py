# CoThinker — plugins/export/cues.py: the video/sound/light cue list per scene
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The cue list: one block per live scene in scene order, one line per cue
kind; a kind without a cue shows `-`, so a gap is visible."""
from __future__ import annotations

from typing import Mapping, Sequence

from .needs import CUE_LABELS


def render(scenes: Sequence[Mapping], language: str) -> str:
    live = sorted((s for s in scenes if not s.get("removed")),
                  key=lambda s: (s.get("order") is None, s.get("order") or 0))
    lines = ["# Cue list", ""]
    for scene in live:
        lines.append(f"## {scene.get('order')}. {scene.get('title', '')}")
        cues = scene.get("cues") or {}
        for key, label in CUE_LABELS:
            lines.append(f"- {label}: {str(cues.get(key) or '').strip() or '-'}")
        lines.append("")
    if not live:
        lines.append("(no scenes yet)")
    return "\n".join(lines).strip() + "\n"


def artefact_name(language: str) -> str:
    return f"cues-{language}.md"
