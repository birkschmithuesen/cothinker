# CoThinker — plugins/write_text/long/work_lines.py: what the chat shows while the writer works
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The status lines shown while a model call runs (ten seconds to four minutes): one line at
once, then a new one every `TICK_S`, in random order and without repeating one before the whole
list has been used, so a long call never looks like a hanging process. A text helper, not a
surface: the surface decides how a line is shown. The lines come from the world of an open-air
stage piece and never speak of film (`FORBIDDEN`).

Not ported: the previous application's chat transport (typing indicator, edit and delete of the
message), which belonged to its messenger glue.
"""
from __future__ import annotations

import random
from typing import Optional

TICK_S = 15.0
TYPING_S = 4.0

LINES: dict[str, tuple[str, ...]] = {
    "geschichte": (
        "🎭 lege drei Boegen auf die Probeflaeche …",
        "🔁 lasse die Geschichte einmal im Kopf durchlaufen …",
        "🔚 suche ein Ende, das noch nachhallt …",
    ),
    "prosa": (
        "✍️ schreibe, streiche, schreibe nochmal …",
        "👟 schaue den Figuren bei der Probe zu …",
        "☕ kurze Pause am Rand der Probeflaeche …",
        "📐 messe, ob der erste Auftritt schon zieht …",
    ),
    "schaerfung": (
        "🔍 suche in euren Interviews nach Saetzen, die auf die Buehne wollen …",
        "🧩 lege Zitate an die Figuren …",
    ),
    "stueckpruefung": (
        "🎭 stelle mich an den Rand des Platzes und schaue zu …",
        "📊 zaehle, wo die Spannung haengt …",
        "🔦 leuchte die Uebergaenge zwischen den Szenen aus …",
    ),
    "feinschliff": (
        "🎶 hoere, ob das nach Rap, Lied oder Chor klingt …",
        "🥁 suche den Beat unter den Repliken …",
        "🗣️ spreche die Repliken einmal laut …",
    ),
    "sensibilitaet": (
        "🤔 lese die Fragen nochmal mit fremden Augen …",
        "🫶 pruefe, wo jemand vorsichtig gefragt werden will …",
    ),
    "eroeffnung": (
        "🎤 uebe den ersten Satz vor dem Spiegel …",
    ),
    "sprachstil": (
        "🗣️ hoere, wie sie klingt, wenn sie loslegt …",
        "👂 vergleiche zwei Sprechweisen nebeneinander …",
    ),
}

DEFAULT_LINES = (
    "🎭 arbeite an eurem Stueck …",
    "👟 gehe die Szene einmal auf der Probeflaeche durch …",
)

FORBIDDEN = ("kino", "film", "vorhang", "kamera", "leinwand", "dreh")


def lines_for(kind: Optional[str]) -> tuple[str, ...]:
    """The lines of one kind of job (the name it has in the call log), or the general ones."""
    return LINES.get((kind or "").strip().lower(), DEFAULT_LINES)


class LineCycle:
    """The lines of one kind in random order, each once; reshuffled only when all are used."""

    def __init__(self, kind: Optional[str] = None, rng: Optional[random.Random] = None) -> None:
        self._kind = kind
        self._rng = rng or random.Random()
        self._open: list[str] = []

    def next(self) -> str:
        if not self._open:
            self._open = list(lines_for(self._kind))
            self._rng.shuffle(self._open)
        return self._open.pop(0)
