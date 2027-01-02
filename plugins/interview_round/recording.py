# CoThinker — plugins/interview_round/recording.py: the long format's recorded interview
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Recording mode of the interview-round block: the group starts and ends an
interview, names it, and the utterances in between become that interview's
material. No seats, no turns, no question deck -- the table of the long
format is the whole group. Audio capture (surface + STT API) is out of
scope; this is what decides interview-mode on/off and what the current
interview is, fed `utterance` events of the re-cut contract directly.

Pure state machine, no sockets and no files: every method returns the list
of `(kind, payload)` results it produced, the same convention as
`turns.py`. Kinds: `status` (a view intent) and `out` (a `block_output`
payload).

Ported from the previous long-format application's recogniser
(`erkenner._wende_interview_starten_an` / `_wende_interview_beenden_an` /
`_wende_interview_benennen_an`, logic only -- the Telegram button and
message wiring around them stays behind): starting while already recording
is not a change, ending while not recording is not a change, naming an
unknown interview (or giving it the name it already has) is not a change.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

Result = Tuple[str, dict]


@dataclass
class _Interview:
    id: str
    name: str
    segments: List[dict] = field(default_factory=list)


class Recording:
    def __init__(self, now: Callable[[], float], block_id: str) -> None:
        self.now = now
        self.block_id = block_id
        self._interviews: Dict[str, _Interview] = {}
        self._current: Optional[str] = None
        self._count = 0

    @property
    def recording(self) -> bool:
        return self._current is not None

    # --- the three moves of the long format -----------------------------
    def start_interview(self, name: object = None) -> List[Result]:
        """Starts a new interview. Already recording is not a change
        (the group needs no offer to switch a mode that already runs)."""
        if self._current is not None:
            return []
        self._count += 1
        iv_id = f"iv-{self._count}"
        iv_name = name.strip() if isinstance(name, str) and name.strip() else f"Interview {self._count}"
        self._interviews[iv_id] = _Interview(id=iv_id, name=iv_name)
        self._current = iv_id
        return [("status", {"interview:recording": True})]

    def end_interview(self) -> List[Result]:
        """Ends the running interview; its segments become the block output.
        Not recording is not a change."""
        if self._current is None:
            return []
        iv = self._interviews[self._current]
        self._current = None
        return [("status", {"interview:recording": False}),
                ("out", {"from": self.block_id,
                        "interview_ended": {"id": iv.id, "name": iv.name, "segments": list(iv.segments)}})]

    def name_interview(self, interview_id: object, name: object) -> List[Result]:
        """Renames an interview, running or already ended. An unknown id or
        an unchanged name is not a change."""
        iv = self._interviews.get(interview_id) if isinstance(interview_id, str) else None
        if iv is None or not isinstance(name, str) or not name.strip() or name.strip() == iv.name:
            return []
        iv.name = name.strip()
        return []

    # --- what people said -------------------------------------------------
    def utterance(self, speaker: object, text: object, fragment: bool) -> List[Result]:
        """One complete piece of speech becomes one segment of the running
        interview. Outside an interview, or still collecting (`fragment`),
        nothing is recorded."""
        if self._current is None or fragment or not isinstance(text, str) or not text.strip():
            return []
        self._interviews[self._current].segments.append({
            "speaker": speaker if isinstance(speaker, str) else None, "text": text.strip()})
        return []
