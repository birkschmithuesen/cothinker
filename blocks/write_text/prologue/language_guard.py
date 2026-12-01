# CoThinker — language drift guard
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Catches a model reply drifting out of the table's language. Pure: no model client, no I/O.
The guard never sees names -- it runs on a reply that carries placeholders only."""
from __future__ import annotations

import re
from typing import List, Optional

_PLACEHOLDER = re.compile(r"\bP[1-9]\b")
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
_UMLAUT = re.compile(r"[äöüß]")
_CYRILLIC = re.compile(r"[Ѐ-ӿ]")

_DE_WORDS = frozenset(
    "der die das und ist nicht ich ein eine zu mit auf für im den dem sich auch wir "
    "es sie wie aber noch nur so schon wenn dass oder".split()
)
_EN_WORDS = frozenset(
    "the and is not i a to of in for with on we it that this are was be have but so "
    "if or they you at as from by".split()
)


def _words(text: str) -> List[str]:
    stripped = _PLACEHOLDER.sub(" ", text)
    return [w.lower() for w in _WORD.findall(stripped)]


def detect(text: str) -> Optional[str]:
    """'de' | 'en' | 'bg' | None (too short or unclear)."""
    words = _words(text)
    if len(words) < 4:
        return None
    letters = "".join(words)
    if letters and sum(1 for c in letters if _CYRILLIC.match(c)) * 2 >= len(letters):
        return "bg"
    de_hits = sum(1 for w in words if w in _DE_WORDS or (w not in _EN_WORDS and _UMLAUT.search(w)))
    en_hits = sum(1 for w in words if w in _EN_WORDS)
    if de_hits >= 2 and de_hits >= 2 * en_hits:
        return "de"
    if en_hits >= 2 and en_hits >= 2 * de_hits:
        return "en"
    return None


def matches(text: str, code: str) -> bool:
    """True unless `detect` names a different supported language."""
    found = detect(text)
    return found is None or found == code
