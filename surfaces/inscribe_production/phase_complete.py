# CoThinker — InScribe production surface: the phase-complete message
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""When a phase is complete and what its summary says (issue #397).

The original build offers the next stage once the material for it exists
(`phasen.voraussetzungen`), as one message: a head line, one `Label: value`
line per filled field of the phase the group is in, the question "Continue to
phase N?", and two shortcut buttons. This module reads that material from the
group's board (`progress.py`), so the data source differs and the rule does
not.

Stages the original offers: 2 (terms exist), 3 (the interview guide exists),
4 (an interview is analysed and none is recording) and 5 (setting, characters
and scenes exist). Phases 5 to 7 have no offer here: the original's profile
moves 5 -> 6 and 6 -> 7 by its own state machine and offers nothing, and the
Interview Selection and the scene cards are not on this board (the Workbench
says so, `workbench._selection`). No words live here (`page-text.toml`).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping, Sequence

from shared.surface import ViewIntent

from . import progress

#: stage (phase number, 1-based) -> does the board hold what it takes
LAST_OFFERED_STAGE = 5
TRUNCATE = 120
SEPARATOR = " · "
#: the two shortcut buttons carry these data values: "<kind>:<stage>"
CONTINUE, STAY = "phase", "stay"
#: the frame phase asks "Is this final?" before it moves on (the original's
#: final check): "Continue" to this stage shows that question, and only
#: CONFIRM, its first button, moves; REVISE keeps the group in the phase
FINAL_CHECK_STAGE = 5
CONFIRM, REVISE = "confirm", "revise"


def shorten(value: str, limit: int = TRUNCATE) -> str:
    """One line, cut at a word boundary with an ellipsis (the original's `_kuerze`)."""
    text = " ".join((value or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    if " " in cut[limit // 2:]:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;·-") + "…"


def ready(intents: Sequence[ViewIntent], session_dir: Path | str, language: str) -> dict[int, bool]:
    """Stage number -> whether the board holds what that stage takes."""
    fields = progress.piece_fields(intents)
    return {
        2: bool(progress.terms_of(intents)),
        3: progress.guide_of(session_dir, language) is not None,
        4: bool(progress.interviews_of(intents)) and not progress.is_recording(intents),
        5: bool(fields["setting"] and fields["characters"] and fields["scenes"]),
    }


def material(intents: Sequence[ViewIntent], session_dir: Path | str, language: str,
             text: Mapping[str, str], workbench_text: Mapping[str, str]
             ) -> dict[int, list[tuple[str, str]]]:
    """Phase number -> its `(label, value)` fields in the order of the work.
    A field that holds nothing has an empty value."""
    guide = progress.guide_of(session_dir, language)
    interviews = progress.interviews_of(intents)
    piece = progress.piece_of(intents) or {}
    frame = piece.get("frame") if isinstance(piece.get("frame"), Mapping) else {}
    cast = progress.piece_fields(intents)["characters"]
    scenes = [s for s in piece.get("scenes") or [] if isinstance(s, Mapping)]
    place = [str(frame.get(k) or "").strip() for k in ("place", "time")]
    names = [progress.interview_label(iv, n, workbench_text) for n, iv in enumerate(interviews, 1)]
    joined = SEPARATOR.join
    rows = {
        1: [("terms", joined(progress.terms_of(intents)))],
        2: [("questions", joined(progress.questions_of(intents))),
            ("opening", guide.opening if guide else ""),
            ("closing", guide.closing if guide else "")],
        3: [("interviews", joined(names)),
            ("analyses", text["analysed"].format(count=len(interviews)) if interviews else "")],
        4: [("setting", joined(p for p in place if p)),
            ("characters", joined(cast)),
            ("scenes", joined(f"{s.get('order', i)}{SEPARATOR}{s.get('title', '')}".rstrip(SEPARATOR)
                              for i, s in enumerate(scenes, 1)))],
    }
    return {number: [(label, shorten(value)) for label, value in fields] for number, fields in rows.items()}


def signature(rows: Mapping[int, Sequence[tuple[str, str]]]) -> str:
    """What the group has produced so far, as one comparable string."""
    return json.dumps(rows, sort_keys=True, ensure_ascii=True)


def next_stage(current: int, offered: Mapping[int, bool]) -> int | None:
    """The nearest stage above `current` the board allows (never a jump over one)."""
    reachable = [n for n, ok in offered.items() if ok and n > current]
    return min(reachable) if reachable else None


def summary(current: int, stage: int, name_of, rows: Mapping[int, Sequence[tuple[str, str]]],
            text: Mapping[str, str]) -> str:
    """The head line, the filled fields of phase `current`, and the question
    about `stage`. `name_of(n)` is "<n> · <title>"."""
    lines = [text["head"].format(name=name_of(current))]
    lines += [f"{text[label]}: {value}" for label, value in rows.get(current, ()) if value]
    return "\n".join(lines) + "\n\n" + text["ask"].format(name=name_of(stage))
