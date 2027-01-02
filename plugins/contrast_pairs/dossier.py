# CoThinker — plugins/contrast_pairs/dossier.py: the sort step's offline dossier
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The sort step's pre-researched dossier (issue #96): a directory of one
JSON file per tension field, each with a few short facts carrying a
source URL and an access date -- no fact without a source.

`load()`/`match()` are pure, local, no network: matching a pair's
`search_key` against the dossier is plain keyword overlap. Facts attach
to a pair's output for the phone/app view only -- the public wall never
reads them.

Populating `instance/content/dossier/` with real researched entries is a
separate, content-side task; this module works correctly with none (every
`match()` call then returns no facts).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

MAX_FACTS = 2
_WORD_RE = re.compile(r"[a-z0-9']+")
_STOPWORDS = {"vs"}      # the key's own connector, not a concept


@dataclass(frozen=True)
class Fact:
    text: str
    url: str
    accessed: str

    def to_json(self) -> dict:
        return {"text": self.text, "url": self.url, "accessed": self.accessed}


@dataclass(frozen=True)
class Entry:
    field: str
    key_terms: List[str]
    facts: List[Fact]


def _words(text: str) -> set:
    return set(_WORD_RE.findall(text.lower())) - _STOPWORDS


def _entry_from_json(stem: str, data: dict) -> Entry:
    field = data.get("field") if isinstance(data.get("field"), str) else stem
    key_terms = [t for t in (data.get("key_terms") or []) if isinstance(t, str)]
    facts = []
    for f in data.get("facts") or []:
        if not isinstance(f, dict):
            continue
        text, url, accessed = f.get("text"), f.get("url"), f.get("accessed")
        if isinstance(text, str) and text.strip() and isinstance(url, str) and url.strip() \
                and isinstance(accessed, str) and accessed.strip():
            facts.append(Fact(text.strip(), url.strip(), accessed.strip()))
    return Entry(field, key_terms, facts)


@lru_cache(maxsize=4)
def _load_cached(dossier_dir: str) -> tuple:
    out = []
    d = Path(dossier_dir)
    if not d.is_dir():
        return tuple(out)
    for path in sorted(d.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        entry = _entry_from_json(path.stem, data)
        if entry.facts:          # an entry with no sourced fact contributes nothing
            out.append(entry)
    return tuple(out)


def load(path: Optional[Path]) -> List[Entry]:
    """All dossier entries with at least one sourced fact, read from
    `path` (cached per directory). `None` (no dossier content configured
    for this instance) yields no entries."""
    if path is None:
        return []
    return list(_load_cached(str(path)))


def match(search_key: str, entries: List[Entry], *, max_facts: int = MAX_FACTS) -> List[dict]:
    """Keyword overlap between `search_key` and each entry's `key_terms` +
    field name. Up to `max_facts` fact dicts from the single best-matching
    entry, or `[]` on no overlap -- never fabricates a match."""
    key_words = _words(search_key or "")
    if not key_words:
        return []
    best, best_score = None, 0
    for entry in entries:
        entry_words = _words(" ".join(entry.key_terms) + " " + entry.field.replace("-", " "))
        score = len(key_words & entry_words)
        if score > best_score:
            best, best_score = entry, score
    if best is None:
        return []
    return [f.to_json() for f in best.facts[:max_facts]]
