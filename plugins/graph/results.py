# CoThinker — plugins/graph/results.py: the one-day format's results graph
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The results graph (issue #66): the one-day format's node-link graph of
the terms a table produced, payload shape modelled on the previous
one-day application's wall graph (`terms`, `themes`), adapted to this
repository's data rather than that application's file layout.

Today only `capture-terms` feeds this: one term node per captured or
confirmed word, label-cleaned and deduplicated the same way the previous
application's term labels were. `themes` groups terms (the previous
application's theme pills) but stays empty here -- the `merge-terms` and
`condense` blocks that would supply merged terms and condensed points are
not yet built in this tree; this module consumes only the fields
`capture-terms` already emits.
"""
from __future__ import annotations

import hashlib
from typing import Mapping, Sequence

MAX_TERMS = 60
MAX_LABEL = 48


def _label(word: object) -> str | None:
    """Whitespace collapsed, at most `MAX_LABEL` characters; `None` for
    anything that is not a non-empty string (foreign JSON, missing word)."""
    if not isinstance(word, str):
        return None
    text = " ".join(word.split())
    return text[:MAX_LABEL] if text else None


def _term_id(label: str) -> str:
    return "t:" + hashlib.sha1(label.casefold().encode()).hexdigest()[:10]


def build_results_graph(words: Sequence[object]) -> dict:
    """`{"terms": [...], "themes": []}` from `capture-terms`'s ranked word
    list (`terms.words`: `word`, `mentions`, `persons`, `confirmed`).

    Deduplicates by the cleaned label's casefold, first occurrence wins,
    and caps at `MAX_TERMS` -- the same rules the previous one-day
    application's wall graph applied to its own term list.
    """
    terms: list[dict] = []
    seen: set[str] = set()
    for w in words:
        if not isinstance(w, Mapping):
            continue
        label = _label(w.get("word"))
        if label is None:
            continue
        key = label.casefold()
        if key in seen:
            continue
        seen.add(key)
        mentions = w.get("mentions")
        weight = mentions if isinstance(mentions, int) and not isinstance(mentions, bool) else 1
        persons = w.get("persons")
        persons = sorted(p for p in persons if isinstance(p, str)) if isinstance(persons, list) else []
        terms.append({"id": _term_id(label), "label": label, "weight": weight,
                      "persons": persons})
        if len(terms) >= MAX_TERMS:
            break
    return {"terms": terms, "themes": []}
