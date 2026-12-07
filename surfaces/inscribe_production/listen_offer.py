# CoThinker — InScribe production surface: which listen controls a phase offers
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The group page shows the interview button and the discussion ("listen
in") button only where the server offers them: `GET chat/state` carries
`interview_knopf`, `diskussion_knopf` and `mithoeren_ziel`, taken from a
`ListenOffer` per phase number (1-based, the position in the template).

`previous_application` is the default: the interview button in phase 3 and
the discussion button in phases 1 and 4 (in phase 4 the audio goes to the
brainstorm, `mithoeren_ziel = "brainstorm"`). `everywhere` offers listening
in every phase and is what the design gate uses so each declared
`group-<phase>-listening` state can be rendered.
"""
from __future__ import annotations

from dataclasses import dataclass

INTERVIEW_PHASE = 3
DISCUSSION_PHASES = {1: "diskussion", 4: "brainstorm"}


@dataclass(frozen=True)
class ListenOffer:
    interview: bool = False
    discussion: bool = False
    target: str = "diskussion"


def previous_application(phase_number: int) -> ListenOffer:
    if phase_number == INTERVIEW_PHASE:
        return ListenOffer(interview=True)
    target = DISCUSSION_PHASES.get(phase_number)
    return ListenOffer(discussion=True, target=target) if target else ListenOffer()


def everywhere(phase_number: int) -> ListenOffer:
    if phase_number == INTERVIEW_PHASE:
        return ListenOffer(interview=True)
    return ListenOffer(discussion=True, target=DISCUSSION_PHASES.get(phase_number, "diskussion"))
