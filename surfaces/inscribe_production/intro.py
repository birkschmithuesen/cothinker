# CoThinker — InScribe production surface: the intro message of a phase
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The bot message a group sees on entering a phase (issue #347): phase n
of 7, what the phase is for (the template's goal), what it takes (the
`phase_needs` text of page-text.toml). No words live here."""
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
    needs = text["phase_intro"]["needs"].format(needs=text["phase_needs"].get(current, ""))
    return f"**{head}**\n\n{page._title(spec.goal, language)}\n\n{needs}"
