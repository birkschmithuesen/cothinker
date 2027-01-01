# CoThinker — plugins/quote_anchoring/index.py: the material index (issue #73)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The block's one state file (`state.json` in the block's state folder; with
`state_scope = "group"` that is the group's project folder, so the index
outlives a session).

    {"rev": int,
     "interviews": [{"key", "source_id", "name", "fingerprint"}],
     "segments":   [{"id", "interview", "speaker", "text"}],
     "history":    [{"segment_id", "previous", "corrected", "rev"}],
     "scenes":     {"<scene>": {...}, see passages.py}}

Everything is written through `Index.update`, which runs under the state
store's file lock and bumps `rev`. Segment ids are `<interview key>-<n>` with
an interview key of this index (`i1`, `i2`, ...), because the recorder's own
interview ids restart in every session.
"""
from __future__ import annotations

import hashlib
import json
from typing import Callable, Mapping

from shared.modules import StateStore
from shared.text_match import normalise

STATE_FILE = "state.json"


def empty_state() -> dict:
    return {"rev": 0, "interviews": [], "segments": [], "history": [], "scenes": {}}


def _fingerprint(name: str, segments: list) -> str:
    raw = json.dumps([name, segments], sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def clean_segments(raw: object) -> list[dict]:
    """The recorder's segments (`{"speaker", "text"}`), minus anything that is
    not a non-empty text."""
    out = []
    for seg in raw if isinstance(raw, list) else ():
        if not isinstance(seg, Mapping) or not isinstance(seg.get("text"), str) or not seg["text"].strip():
            continue
        speaker = seg.get("speaker")
        out.append({"speaker": speaker if isinstance(speaker, str) else None, "text": seg["text"].strip()})
    return out


class Index:
    def __init__(self, state: StateStore) -> None:
        self._state = state

    def read(self) -> dict:
        data = self._state.read(STATE_FILE)
        return data if data else empty_state()

    def update(self, fn: Callable[[dict], object]) -> dict:
        """Read-modify-write under the store lock; `fn` mutates the state in
        place, `rev` goes up by one afterwards unless `fn` returns False
        (nothing changed)."""
        def mutate(current: dict) -> dict:
            state = current if current else empty_state()
            if fn(state) is not False:
                state["rev"] = state.get("rev", 0) + 1
            return state

        return self._state.update(STATE_FILE, mutate)

    def add_interview(self, source_id: object, name: object, raw_segments: object) -> bool:
        """Indexes one ended interview. The same interview delivered twice
        (same name and segments) is indexed once. Returns whether it was added."""
        segments = clean_segments(raw_segments)
        if not segments:
            return False
        iv_name = name if isinstance(name, str) else ""
        fingerprint = _fingerprint(iv_name, segments)
        added = []

        def add(state: dict) -> bool:
            if any(iv["fingerprint"] == fingerprint for iv in state["interviews"]):
                return False
            key = f"i{len(state['interviews']) + 1}"
            state["interviews"].append({"key": key, "source_id": source_id if isinstance(source_id, str) else "",
                                        "name": iv_name, "fingerprint": fingerprint})
            for n, seg in enumerate(segments, start=1):
                state["segments"].append({"id": f"{key}-{n}", "interview": key, **seg})
            added.append(key)
            return True

        self.update(add)
        return bool(added)

    def segment(self, segment_id: str) -> dict | None:
        return next((s for s in self.read()["segments"] if s["id"] == segment_id), None)

    def search(self, query: str, limit: int) -> tuple[list[dict], int]:
        """(hits, number of segments searched). A segment scores one point per
        distinct query word it contains plus two when it contains the whole
        normalised query; hits come best first, ties in recording order."""
        state = self.read()
        words = list(dict.fromkeys(normalise(query).split()))
        whole = normalise(query)
        hits = []
        for order, seg in enumerate(state["segments"]):
            text = normalise(seg["text"])
            seg_words = set(text.split())
            score = sum(1 for w in words if w in seg_words)
            if not score and not (whole and whole in text):
                continue
            if whole and len(words) > 1 and whole in text:
                score += 2
            hits.append((-score, order, seg, score))
        hits.sort(key=lambda h: (h[0], h[1]))
        names = {iv["key"]: iv["name"] for iv in state["interviews"]}
        found = [{"segment_id": seg["id"], "interview": names.get(seg["interview"], ""),
                  "speaker": seg["speaker"], "text": seg["text"], "score": score}
                 for _, _, seg, score in hits[:max(0, limit)]]
        return found, len(state["segments"])

    def correct(self, segment_id: str, text: str) -> tuple[str, dict | None]:
        """Replaces a segment's text, keeping the previous text in `history`.
        Returns (status, state): status is "ok", "unknown_segment", "empty_text"
        or "no_change"."""
        text = (text or "").strip()
        if not text:
            return "empty_text", None
        result = []

        def change(state: dict) -> bool:
            seg = next((s for s in state["segments"] if s["id"] == segment_id), None)
            if seg is None:
                result.append("unknown_segment")
                return False
            if seg["text"] == text:
                result.append("no_change")
                return False
            state["history"].append({"segment_id": segment_id, "previous": seg["text"],
                                     "corrected": text, "rev": state["rev"] + 1})
            seg["text"] = text
            result.append("ok")
            return True

        state = self.update(change)
        return result[0], state
