# CoThinker — label filter: which transcript rows are content
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The part of the label filter the prologue input builder reads: a row the filter excluded
is left out, a row whose label was bound later is lifted back in (`rollen.json`'s `by_label`)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import FrozenSet, Optional

REASONS = ("label", "volume", "label+volume")

_REASON_SETS = {"label": frozenset({"label"}), "volume": frozenset({"volume"}),
                "label+volume": frozenset({"label", "volume"})}


def combine(label: bool, volume: bool) -> Optional[str]:
    if label and volume:
        return "label+volume"
    if label:
        return "label"
    if volume:
        return "volume"
    return None


def reasons(filtered) -> FrozenSet[str]:
    return _REASON_SETS.get(filtered, frozenset()) if isinstance(filtered, str) else frozenset()


class Bindings:
    """`rollen.json`'s `by_label` (raw label -> placeholder) and, since this
    card, `by_label_stream` (raw label -> the STT stream it was bound on).
    Speechmatics renumbers raw labels on every new stream (finding F3), so a
    binding only lifts rows of its own stream; an older file without
    `by_label_stream` lifts by label alone, as before."""

    def __init__(self, by_label: Optional[dict] = None, by_label_stream: Optional[dict] = None) -> None:
        self.by_label = dict(by_label or {})
        self.by_label_stream = dict(by_label_stream) if isinstance(by_label_stream, dict) else None

    @classmethod
    def load(cls, table_dir: Path) -> "Bindings":
        try:
            data = json.loads((Path(table_dir) / "rollen.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        by_label = data.get("by_label")
        return cls(by_label if isinstance(by_label, dict) else None, data.get("by_label_stream"))

    def person_of(self, label, stream) -> Optional[str]:
        if not isinstance(label, str) or not label:
            return None
        person = self.by_label.get(label)
        if not isinstance(person, str):
            return None
        if self.by_label_stream is not None and label in self.by_label_stream \
                and stream is not None and self.by_label_stream[label] != stream:
            return None
        return person


def is_excluded(filtered, label, stream, bindings: Bindings) -> bool:
    """THE predicate: True iff the row/word must not reach any content
    consumer. A pure "label" reason is lifted when the label got bound later
    on the same stream (MUST A2: lap-1 speech is re-attributed, not lost);
    "volume" is never lifted."""
    r = reasons(filtered)
    if not r:
        return False
    if r == {"label"} and bindings.person_of(label, stream) is not None:
        return False
    return True


def content_text(row: dict, bindings: Bindings) -> Optional[str]:
    """The row's content text, or None when nothing of it is content. A row
    with `words` is judged per word (kept words joined by a space)."""
    stream = row.get("stream")
    words = row.get("words")
    if isinstance(words, list) and words:
        kept = [w["w"] for w in words
                if isinstance(w, dict) and isinstance(w.get("w"), str)
                and not is_excluded(w.get("filtered"), w.get("label"), stream, bindings)]
        return " ".join(kept) if kept else None
    text = row.get("text")
    if not isinstance(text, str):
        return None
    return None if is_excluded(row.get("filtered"), row.get("stt_label"), stream, bindings) else text


def row_person(row: dict, bindings: Bindings) -> Optional[str]:
    person = row.get("person")
    if person is None:
        person = bindings.person_of(row.get("stt_label"), row.get("stream"))
    return person
