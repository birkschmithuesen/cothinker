# CoThinker — plugins/capture_bullets/pairing.py: a note's wall word
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pairs each shown note of the one-day table format with the one wall
word that names it, so a group can match what is on their phone to what
is on the wall.

`pair_terms()` is the live model call's own post-processing (one note, at
most one term, Nachtrag 3 of the one-day format): a term whose note was
dropped by the mishearing filter or the question-echo filter goes with
it, and two notes never share one wall word.
"""
from __future__ import annotations

from typing import List, Sequence

# A filler word can reach the model's own `terms` list just as easily as a
# note (the same closed-class problem `plugins/capture_bullets/live_notes.py`'s
# question-echo filter guards against) -- language-agnostic, since a term
# carries no language tag of its own.
_TERM_STOPWORDS = frozenset({
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at", "for",
    "with", "is", "are", "was", "were", "be", "been", "being", "this", "that",
    "it", "we", "you", "they", "he", "she", "i", "okay", "ok", "um", "uh",
    "like", "yeah", "hmm",
    "der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "und",
    "oder", "ist", "sind", "war", "waren", "dann", "also", "doch", "aber",
})

MAX_TERMS_PER_ANSWER = 2


def _is_paired_term(t: object) -> bool:
    return (isinstance(t, dict) and isinstance(t.get("label"), str) and isinstance(t.get("evidence"), str)
            and isinstance(t.get("note"), int) and not isinstance(t.get("note"), bool))


def pair_terms(terms: Sequence[dict], kept: Sequence[int]) -> List[dict]:
    """`terms` re-indexed onto the notes that survived (`kept` = the
    model's note indices still shown, in order). A term whose note is gone goes
    with it (a discarded note discards its term); only the first term per note
    and per word survives (two notes cannot share one wall word). Sorted by note,
    capped at `MAX_TERMS_PER_ANSWER`."""
    new_index = {old: new for new, old in enumerate(kept)}
    out: List[dict] = []
    used_notes, used_words = set(), set()
    for t in terms:
        if not _is_paired_term(t):
            continue
        label = t["label"].strip()
        new = new_index.get(t["note"])
        if (not label or label.casefold() in _TERM_STOPWORDS
                or new is None or new in used_notes or label.casefold() in used_words):
            continue
        used_notes.add(new)
        used_words.add(label.casefold())
        out.append({"label": label, "note": new, "evidence": t["evidence"].strip()})
    return sorted(out, key=lambda t: t["note"])[:MAX_TERMS_PER_ANSWER]
