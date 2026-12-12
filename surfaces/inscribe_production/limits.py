# CoThinker — InScribe production surface: request limits
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""How often a group may send something to the production surface.

Whoever holds a group link can send any number of messages. Every message
triggers a paid model call, so the single-event caps (text length, body size)
are not enough: the rate needs a limit too. This is a port of the previous
long-format application's request limit, with the same numbers and semantics.

* The key is the group id, never the link token: rotating a link must not
  reset the counters.
* Sliding window, not fixed buckets: a fixed one-minute bucket would let twice
  the limit through around the bucket edge.
* A refused request does not count. Otherwise a flood would push the window
  ahead of itself and a rate limit would turn into a permanent lock.
* In process memory; a restart forgets the counters. A reverse proxy is the
  second layer.
* Standard library only, plus the clock as a constructor argument so tests
  never sleep. `enforce` is the one FastAPI-aware helper the app calls.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Callable

#: Messages and button taps per minute and group. One bucket for both: both
#: trigger an agent turn with a paid model call, and two buckets would let a
#: person alternate and double the rate.
MESSAGES_PER_MINUTE = 20
MESSAGES_WINDOW_S = 60

#: Audio chunks per hour and group (400 at the last state of the previous
#: application, sized for pause-based cutting plus push-to-talk). The
#: audio route (`audio.py`) enforces this bucket on every chunk it
#: forwards to the group's STT session.
UPLOADS_PER_HOUR = 400
UPLOADS_WINDOW_S = 3600

BUCKET_MESSAGE = "message"
BUCKET_UPLOAD = "upload"
#: One entry per window, for throttling incident reports.
BUCKET_INCIDENT = "incident"
#: The start POST sent on first page load: its own generous bucket, so page
#: reloads never eat the message slots.
BUCKET_START = "start"
#: Taps in a selection list: they only write a field value, no model call, so
#: they get their own bucket (30 questions sorted from three phones is quickly
#: more than 20 per minute).
BUCKET_SELECTION = "selection"

LIMITS: dict[str, tuple[int, int]] = {
    BUCKET_MESSAGE: (MESSAGES_PER_MINUTE, MESSAGES_WINDOW_S),
    BUCKET_UPLOAD: (UPLOADS_PER_HOUR, UPLOADS_WINDOW_S),
    BUCKET_INCIDENT: (1, MESSAGES_WINDOW_S),
    BUCKET_START: (60, MESSAGES_WINDOW_S),
    BUCKET_SELECTION: (180, MESSAGES_WINDOW_S),
}

#: Single-event caps of the previous application.
MAX_TEXT_CHARS = 4000
MAX_EDIT_CHARS = 40000       # one scene text edited by hand (under MAX_POST_BYTES)
MAX_POST_BYTES = 64 * 1024
MAX_AUDIO_BYTES = 8 * 1024 * 1024


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic,
                 limits: dict[str, tuple[int, int]] | None = None) -> None:
        self._clock = clock
        self._limits = dict(LIMITS if limits is None else limits)
        self._lock = threading.Lock()
        self._times: dict[tuple[str, str], deque] = {}

    def check(self, bucket: str, key: str) -> int:
        """0 if the request may pass (and is counted), else the seconds until
        the next free slot (for `Retry-After`). The lock spans read, prune and
        append, so concurrent requests never exceed the limit."""
        count, window = self._limits[bucket]
        now = self._clock()
        with self._lock:
            times = self._times.setdefault((bucket, key), deque())
            while times and times[0] < now - window:
                times.popleft()
            if len(times) < count:
                times.append(now)
                return 0
            return max(1, int(times[0] + window - now))

    def reset(self) -> None:
        with self._lock:
            self._times.clear()


def enforce(limiter: RateLimiter, bucket: str, group_id: str) -> None:
    """For route handlers: raise HTTP 429 with `Retry-After` when refused."""
    wait = limiter.check(bucket, group_id)
    if wait:
        from fastapi import HTTPException
        raise HTTPException(status_code=429, detail="too many requests",
                            headers={"Retry-After": str(wait)})
