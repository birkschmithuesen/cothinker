# CoThinker — plugins/characters/speakers.py: speaker detection (issue #76)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Speaker-line detection and per-scene speaker counts, ported from the
previous long-format application's speaker-counting module: pure text
analysis, no model call.

A line counts as a speaker line when it starts with "Name:" and the name
is either in the group's own figure list, or written fully in capitals.
Names with a trailing period or comma in the head are a known, accepted
miss: a title ("Mrs. K:") or a stage direction in the head would
otherwise be misread as dialogue, and reading an ordinary sentence's
colon as a speaker head would be worse than missing one real line.

A line without a speaker head joins the running turn: a song or a
chorus can be written as one head followed by several lines. Anything
before the first speaker head (a place note, an entrance direction)
falls away. Parenthetical stage directions, whether their own line or
inside a reply, are never spoken text and are stripped before counting
words."""
from __future__ import annotations

import re

_HEAD = re.compile(r"^([^:]{1,40}):(.*)$")
_PARENS = re.compile(r"\([^()]*\)")
_WORD = re.compile(r"[\w']+", re.UNICODE)


def _is_all_caps(head: str) -> bool:
    return bool(re.search(r"[^\W\d_]", head)) and head == head.upper()


def speaker_of_line(line: str, names: set | None = None) -> str | None:
    """The speaker of this one line, or None. `names` are the group's own
    figure names, already lower-cased."""
    match = _HEAD.match(line or "")
    if match is None:
        return None
    head = match.group(1).strip()
    if not head:
        return None
    if names and head.lower() in names:
        return head
    if "." in head or "," in head:
        return None
    if any(ch.isdigit() for ch in head):
        return None
    if not _is_all_caps(head):
        return None
    return head


def _word_count(text: str) -> int:
    return len(_WORD.findall(_PARENS.sub(" ", text or "")))


def split_into_turns(full_text: str, names: set | None = None) -> list[tuple[str, str]]:
    """The scene text as a list of (speaker, spoken text) turns."""
    turns: list[tuple[str, list[str]]] = []
    for line in (full_text or "").splitlines():
        name = speaker_of_line(line, names)
        if name is not None:
            rest = _HEAD.match(line).group(2)
            turns.append((name, [rest]))
            continue
        if turns:
            turns[-1][1].append(line)
    return [(name, "\n".join(parts)) for name, parts in turns]


def count_scene(full_text: str, names: set | None = None) -> dict | None:
    """Words and turns per speaker in ONE scene, or None when not a
    single speaker line was recognised (a song or chorus without a
    speaker head is not evidence that nobody speaks in it)."""
    turns = split_into_turns(full_text, names)
    if not turns:
        return None
    counts: dict[str, dict[str, int]] = {}
    for name, text in turns:
        entry = counts.setdefault(name, {"words": 0, "turns": 0})
        entry["words"] += _word_count(text)
        entry["turns"] += 1
    return counts
