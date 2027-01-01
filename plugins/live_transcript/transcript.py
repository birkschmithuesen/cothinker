#!/usr/bin/env python3
# CoThinker — plugins/live_transcript/transcript.py: the live-transcript pure state machine
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`LiveTranscript`, the pure state machine behind the `live-transcript`
building block (issue #181). Pure, no I/O: every timestamp is an explicit
argument, so tests stay deterministic.

Tracks two things:
- `recent`: the last `MAX_RECENT` FINISHED lines (oldest first), one per
  `utterance` CoreEvent (an STT final), except that consecutive finals of
  the same speaker are merged into one line until the speaker changes or
  more than `MERGE_PAUSE_S` passes (issue #375). A final whose
  `speaker_source` differs from the open line's also starts a new line,
  since a line's attribution describes all of its text (ADR 0030); a
  merged measured line keeps the lowest cosine of its parts.
- the ONE utterance currently in progress: its tentative text, replaced on
  every `partial` CoreEvent for the same `turn_id` and cleared (moved into
  `recent`, text emptied) when the matching final arrives. Re-emission of
  the in-progress partial is throttled to at most one every
  `MIN_PARTIAL_EMIT_GAP_S` seconds per turn (<=4/s), per issue #181 --
  the FIRST partial of a new turn and the clearing final are never
  throttled away.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from shared.utterance import DEFAULT_HOLD_S, DEFAULT_MAX_UTT_S

MAX_RECENT = 10
MIN_PARTIAL_EMIT_GAP_S = 0.25  # <=4 emits/s per turn

# Longest gap (seconds) between two consecutive finals of the SAME speaker
# that still extends one line instead of starting a new one (issue #375).
# A final's `at` is when the utterance was flushed, so the gap between two
# flushes is the pause PLUS the length of the later utterance, which the
# collector caps at DEFAULT_MAX_UTT_S. The pause itself is bounded by one
# utterance hold (DEFAULT_HOLD_S): the collector already waits that long for
# a continuation, so a speaker resuming later than that has started a new
# thought. Measured from the previous final, not from the line start, so a
# long monologue stays one line. A speaker change always starts a new line.
MERGE_PAUSE_S = DEFAULT_MAX_UTT_S + DEFAULT_HOLD_S


class LiveTranscript:
    def __init__(self) -> None:
        self.recent: List[Tuple[str, float, str]] = []  # (speaker, at, text)
        # Parallel to `recent`, same cap: (speaker_confidence, speaker_source)
        # per line; (None, None) when nothing was measured (ADR 0030).
        self.recent_attribution: List[Tuple[Optional[float], Optional[str]]] = []
        self.partial_turn_id: Optional[str] = None
        self.partial_speaker: str = ""
        self.partial_text: str = ""
        self.partial_started_at: Optional[float] = None
        self.partial_confidence: Optional[float] = None
        self.partial_source: Optional[str] = None
        self._last_partial_emit: Dict[str, float] = {}
        # `at` of the last non-empty final: the merge pause is measured from it.
        self._last_final_at: Optional[float] = None

    def on_final(
        self, speaker: Optional[str], text: Optional[str],
        turn_id: Optional[str], at: float,
        speaker_confidence: Optional[float] = None,
        speaker_source: Optional[str] = None,
    ) -> Tuple[bool, Optional[dict]]:
        """One finished segment (an STT final). Returns
        `(recent_changed, cleared_partial)`: `cleared_partial` is
        `{"turn_id", "speaker", "started_at"}` when this final closed the
        turn whose partial was in progress, else `None`."""
        text = (text or "").strip()
        changed = False
        if text:
            who = speaker or ""
            if (
                self.recent
                and self._last_final_at is not None
                and self.recent[-1][0] == who
                and self.recent_attribution[-1][1] == speaker_source
                and at - self._last_final_at <= MERGE_PAUSE_S
            ):
                _, started, prior = self.recent[-1]
                self.recent[-1] = (who, started, f"{prior} {text}")
                # The line's value must hold for every part: keep the weakest.
                held, _ = self.recent_attribution[-1]
                if held is not None and speaker_confidence is not None:
                    held = min(held, speaker_confidence)
                self.recent_attribution[-1] = (held, speaker_source)
            else:
                self.recent.append((who, at, text))
                self.recent_attribution.append((speaker_confidence, speaker_source))
                del self.recent[: -MAX_RECENT]
                del self.recent_attribution[: -MAX_RECENT]
            self._last_final_at = at
            changed = True
        cleared = None
        if turn_id is not None and turn_id == self.partial_turn_id:
            cleared = {
                "turn_id": self.partial_turn_id,
                "speaker": self.partial_speaker,
                "started_at": self.partial_started_at,
            }
            self.partial_turn_id = None
            self.partial_speaker = ""
            self.partial_text = ""
            self.partial_started_at = None
            self.partial_confidence = None
            self.partial_source = None
            self._last_partial_emit.pop(turn_id, None)
        return changed, cleared

    def on_partial(
        self, turn_id: Optional[str], speaker: Optional[str],
        text: Optional[str], at: float, now: float,
        speaker_confidence: Optional[float] = None,
        speaker_source: Optional[str] = None,
    ) -> bool:
        """One partial update. Returns True if the in-progress view should
        be re-emitted now (the caller reads the updated state back off
        `partial_turn_id`/`partial_speaker`/`partial_text`/
        `partial_started_at`); False if this update is throttled away."""
        if turn_id is None:
            return False
        is_new_turn = turn_id != self.partial_turn_id
        self.partial_turn_id = turn_id
        self.partial_speaker = speaker or ""
        self.partial_text = (text or "").strip()
        self.partial_confidence = speaker_confidence
        self.partial_source = speaker_source
        if is_new_turn:
            self.partial_started_at = at
        last = self._last_partial_emit.get(turn_id)
        if not is_new_turn and last is not None and now - last < MIN_PARTIAL_EMIT_GAP_S:
            return False
        self._last_partial_emit[turn_id] = now
        return True
