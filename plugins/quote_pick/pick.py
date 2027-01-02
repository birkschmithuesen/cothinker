# CoThinker — plugins/quote_pick/pick.py: sentence units, verbatim check, fallback, ranking
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pure rules of the quote pick (issue #380, design spec Q2-Q5).

A *unit* is one sentence of the transcript or two adjacent sentences. A model
candidate counts only when it is verbatim in the transcript
(`shared.text_match.is_verbatim`, the one shared check) AND equal, after the
same normalisation, to one unit -- two rules, two drop reasons. Word bounds
are inclusive and counted with `str.split()`."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Sequence, Union

from shared.text_match import is_verbatim, normalise

MIN_WORDS = 5
MAX_WORDS = 25
MAX_SENTENCES = 2
_SENTENCE = re.compile(r"\S.*?(?:[.!?…](?=\s|\Z)|\Z)", re.S)
_UNBOUNDED = 10 ** 6


@dataclass(frozen=True)
class Unit:
    start: int
    end: int
    first: int
    last: int
    text: str

    @property
    def words(self) -> int:
        return len(self.text.split())


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) character offsets of every sentence of `text`."""
    return [(m.start(), m.end()) for m in _SENTENCE.finditer(text)]


def units(text: str, *, min_words: int = MIN_WORDS, max_words: int = MAX_WORDS,
          max_sentences: int = MAX_SENTENCES) -> list[Unit]:
    """Every run of 1..max_sentences adjacent sentences within the word bounds,
    in transcript order."""
    spans = sentence_spans(text)
    out: list[Unit] = []
    for i in range(len(spans)):
        for j in range(i, min(i + max_sentences, len(spans))):
            start, end = spans[i][0], spans[j][1]
            unit = Unit(start, end, i, j, text[start:end])
            if min_words <= unit.words <= max_words:
                out.append(unit)
    return out


def verify(candidate: object, transcript: str, *, min_words: int = MIN_WORDS,
           max_words: int = MAX_WORDS, max_sentences: int = MAX_SENTENCES) -> Union[Unit, str]:
    """The unit `candidate` is, or the reason it is dropped:
    `not_verbatim`, `not_whole_sentence`, `too_short`, `too_long`."""
    if not isinstance(candidate, str) or not is_verbatim(candidate, transcript, min_len=1):
        return "not_verbatim"
    wanted = normalise(candidate).strip("\"'").strip()
    for unit in units(transcript, min_words=0, max_words=_UNBOUNDED, max_sentences=max_sentences):
        if normalise(unit.text) == wanted:
            if unit.words < min_words:
                return "too_short"
            if unit.words > max_words:
                return "too_long"
            return unit
    return "not_whole_sentence"


def fallback(transcript: str, *, min_words: int = MIN_WORDS, max_words: int = MAX_WORDS,
             max_sentences: int = MAX_SENTENCES) -> Optional[Unit]:
    """The longest unit within bounds; a tie goes to the earlier unit."""
    found = units(transcript, min_words=min_words, max_words=max_words, max_sentences=max_sentences)
    if not found:
        return None
    return max(found, key=lambda u: (u.words, -u.start))


def rank(valid: Sequence[tuple[Unit, int]]) -> Optional[Unit]:
    """Highest relevance first, then more words, then earlier in the transcript."""
    if not valid:
        return None
    return min(valid, key=lambda pair: (-pair[1], -pair[0].words, pair[0].start))[0]
