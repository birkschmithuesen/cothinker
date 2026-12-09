# CoThinker — InScribe production surface: the intro message of a phase
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The bot message a group sees on entering a phase (issues #347, #358):
phase n of 7, what the phase is for (the template's goal), the offer line
and the phase's suggestion paragraph (`phase_suggestion` of page-text.toml,
after the original build), what it takes (`phase_needs`). A phase without a
suggestion entry gets no offer line and no paragraph. No words live here."""
from __future__ import annotations

from typing import Sequence

from shared.phases import PhaseSpec

from . import page


def phase_intro(phases: Sequence[PhaseSpec], current: str, language: str) -> str:
    ids = [p.id for p in phases]
    if current not in ids:
        return ""
    spec = phases[ids.index(current)]
    text = page.page_text(language)
    head = text["phase_intro"]["head"].format(
        number=ids.index(current) + 1, total=len(ids), name=page._title(spec.titles, language))
    parts = [f"**{head}**", page._title(spec.goal, language)]
    suggestion = text.get("phase_suggestion", {}).get(current, "")
    if suggestion:
        parts += [text["phase_intro"]["offer"], suggestion]
    parts.append(text["phase_intro"]["needs"].format(needs=text["phase_needs"].get(current, "")))
    return "\n\n".join(parts)
