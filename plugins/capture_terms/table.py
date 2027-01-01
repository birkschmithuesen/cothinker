# CoThinker — plugins/capture_terms/table.py: the word store for table mode
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Table mode's word store and the ported rule-based extraction heuristic
(from the previous one-day application's term module): `extract_words`
ports its English stopword-list path only -- that application's second,
German capitalized-noun heuristic is not part of this task's scope.

Dedup is exact normalized form only (casefold, collapsed whitespace) --
the near-synonym embedding merge and the plural/spelling alias match the
previous application also had are a separate concern (merging terms is
its own issue) and are not part of this port.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional, Sequence

MIN_WORD_LEN = 4

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9-]*")

# Closed-class English words, same ported list as the previous one-day
# application's English extraction path -- kept, not a prompt/catalogue
# text file, so no PROVENANCE.toml entry is needed for it.
_STOPWORDS_EN = frozenset({
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at", "for",
    "with", "is", "are", "was", "were", "be", "been", "being", "this", "that",
    "these", "those", "it", "its", "we", "you", "they", "he", "she", "i",
    "our", "your", "their", "his", "her", "not", "no", "do", "does", "did",
    "have", "has", "had", "will", "would", "can", "could", "should", "what",
    "which", "who", "whom", "how", "when", "where", "why", "there", "here",
    "as", "by", "from", "into", "about", "than", "then", "so", "if", "all",
    "any", "more", "most", "some", "such", "only", "very", "just", "also",
    "still", "now", "today", "nobody", "everyone", "someone", "everything",
    "something", "nothing", "us", "them", "my", "me", "out", "up", "down",
    "over", "under", "again", "once", "both", "each", "other", "same", "too",
    "because", "while", "after", "before", "between", "during", "without",
    "within", "above", "below", "off", "own", "few", "many", "much", "less",
    "least", "regarding", "contains", "created", "displayed", "using",
    "rather", "person", "become", "okay", "ok", "um", "uh", "umm", "uhh",
    "like", "yeah", "hmm",
})


def extract_words(text: str) -> list[str]:
    """Every word of `MIN_WORD_LEN`+ letters that is not a closed-class
    stopword, in first-seen order, duplicates within `text` removed."""
    out: list[str] = []
    for m in _WORD_RE.finditer(text or ""):
        word = m.group(0)
        if len(word) < MIN_WORD_LEN or word.casefold() in _STOPWORDS_EN:
            continue
        if word not in out:
            out.append(word)
    return out


def normalize(word: str) -> str:
    return " ".join((word or "").split()).casefold()


@dataclass
class _WordNode:
    label: str
    first_seen: int
    mentions: int = 0
    persons: set = field(default_factory=set)
    confirmed: bool = False


class WordStore:
    """Captured words (table speech), discussion-evaluation confirmations,
    and the history of both -- exact-normalized-form dedup only."""

    def __init__(self) -> None:
        self._nodes: list[_WordNode] = []
        self._by_norm: dict[str, int] = {}
        self._history: list[dict] = []
        self._next_seq = 0

    def add_captured(self, word: str, person: Optional[str]) -> None:
        norm = normalize(word)
        idx = self._by_norm.get(norm)
        if idx is not None:
            node = self._nodes[idx]
            node.mentions += 1
            if person:
                node.persons.add(person)
            self._history.append({"event": "merged", "word": node.label, "person": person})
            return
        node = _WordNode(label=word, first_seen=self._next_seq, mentions=1,
                         persons=({person} if person else set()))
        self._next_seq += 1
        self._by_norm[norm] = len(self._nodes)
        self._nodes.append(node)
        self._history.append({"event": "new", "word": word, "person": person})

    def add_confirmed(self, word: str, persons: Sequence[str], *, replaces: Optional[str] = None) -> None:
        persons_sorted = sorted({p for p in persons if p})
        norm = normalize(word)
        idx = self._by_norm.get(norm)
        if idx is not None:
            node = self._nodes[idx]
            node.mentions += 1
            node.persons |= set(persons_sorted)
            node.confirmed = True
            self._history.append({"event": "confirmed", "word": node.label, "person": persons_sorted})
            return
        if replaces:
            ridx = self._by_norm.get(normalize(replaces))
            if ridx is not None:
                node = self._nodes[ridx]
                old_label = node.label
                node.label = word
                node.mentions += 1
                node.persons |= set(persons_sorted)
                node.confirmed = True
                self._by_norm[norm] = ridx
                self._history.append({"event": "replaced", "word": word, "replaces": old_label,
                                      "person": persons_sorted})
                return
        node = _WordNode(label=word, first_seen=self._next_seq, mentions=1,
                         persons=set(persons_sorted), confirmed=True)
        self._next_seq += 1
        self._by_norm[norm] = len(self._nodes)
        self._nodes.append(node)
        self._history.append({"event": "new", "word": word, "person": persons_sorted})

    def ranked_words(self) -> list[dict]:
        ordered = sorted(self._nodes, key=lambda n: (-len(n.persons), -n.mentions, n.first_seen))
        return [{"word": n.label, "mentions": n.mentions, "persons": sorted(n.persons),
                 "confirmed": n.confirmed} for n in ordered]

    def confirmed_words(self) -> list[dict]:
        return [w for w in self.ranked_words() if w["confirmed"]]

    def history(self) -> list[dict]:
        return list(self._history)
