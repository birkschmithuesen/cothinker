# CoThinker — plugins/intro_round/mic_check.py: per-seat mic check after a turn hands over
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Ported from the previous one-day implementation's own mic check: once a
person's introduction turn hands over, one small model call judges whether
the text recognised for them was meaningful speech -- not noise, a
fragment, or unrelated chatter -- so the desk can show a per-seat tick:
`TICK_OK` for a pass, `TICK_FAIL` for a confident "not speech", absent (the
block's own "not yet") while the call has not succeeded yet, including
every failure of the call itself.

The call goes through the block's own `ctx.agent` (`shared/lane_port.py`'s
`LanePort`), the same seam `plugins/mirroring_coach` already uses -- never a
second, block-specific model client. `build_prompt`/`parse_reply`/
`tick_for` are pure; `plugins/intro_round/__init__.py` is the only caller
that submits a job and applies its result.
"""
from __future__ import annotations

from typing import Mapping, Optional

MIC_CHECK_PROMPT = (
    "One person's self-introduction turn just ended. Judge whether the "
    "text below is meaningful speech -- not noise, a stray fragment, or "
    "unrelated chatter. Answer with exactly one word: MEANINGFUL or "
    "NOT_MEANINGFUL."
)
MEANINGFUL_REPLY = "MEANINGFUL"
NOT_MEANINGFUL_REPLY = "NOT_MEANINGFUL"

TICK_OK = "✓"
TICK_FAIL = "✗"
TICK_PENDING = "·"      # the desk's own "not yet" display, never written into the tick map itself


def build_prompt(text: str) -> str:
    return f"{MIC_CHECK_PROMPT}\n\n{text}"


def parse_reply(result: Mapping[str, object]) -> Optional[bool]:
    """True/False once the call succeeded and answered in the expected
    shape; None for any failure (timeout, error, or a reply that is
    neither token) -- a failed call never produces a tick, the previous
    implementation's own hard rule: "not yet" stays "not yet"."""
    if not result.get("ok") or result.get("timed_out"):
        return None
    final = str(result.get("final") or "").strip()
    if final == MEANINGFUL_REPLY:
        return True
    if final == NOT_MEANINGFUL_REPLY:
        return False
    return None


def tick_for(meaningful: Optional[bool]) -> Optional[str]:
    """`TICK_OK`/`TICK_FAIL` for a resolved call, None otherwise -- the
    caller leaves the tick map untouched on None, so a missing key there
    IS "not yet", by construction."""
    if meaningful is None:
        return None
    return TICK_OK if meaningful else TICK_FAIL
