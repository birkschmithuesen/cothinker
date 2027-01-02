# CoThinker — plugins/conversation_agent/threshold.py: the discussion buffer
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""When a group's spoken discussion becomes one labelled turn for the
agent (ported from the archive's `brainstorm.py`, constants re-verified
2026-11-21): 1200 characters and at least 90 seconds since the last
injection, or 150 characters once the discussion is done (the block
closing without having crossed the normal threshold)."""
from __future__ import annotations

from dataclasses import dataclass, field

VORGABE_MIN_ZEICHEN = 1200
VORGABE_MIN_ABSTAND_S = 90.0
VORGABE_MIN_ZEICHEN_BEI_ABSCHLUSS = 150


@dataclass
class DiscussionBuffer:
    last_injection_at: float = 0.0
    _lines: list = field(default_factory=list)

    def add(self, speaker: str, text: str) -> None:
        text = text.strip()
        if not text:
            return
        label = speaker.strip() or "speaker"
        self._lines.append(f"{label}: {text}")

    def chars(self) -> int:
        return sum(len(line) for line in self._lines)

    def is_empty(self) -> bool:
        return not self._lines

    def ready(self, now: float) -> bool:
        return (not self.is_empty()
                and self.chars() >= VORGABE_MIN_ZEICHEN
                and now - self.last_injection_at >= VORGABE_MIN_ABSTAND_S)

    def ready_on_close(self) -> bool:
        return self.chars() >= VORGABE_MIN_ZEICHEN_BEI_ABSCHLUSS

    def flush(self, now: float) -> str:
        text = "\n".join(self._lines)
        self._lines = []
        self.last_injection_at = now
        return text
