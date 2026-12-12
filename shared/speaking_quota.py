# CoThinker — shared/speaking_quota.py: per-instance budget of streamed audio seconds (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Counts actual streamed audio seconds (every newly received chunk, live or
uploaded late), not wall-clock. At `warn_ratio` of the budget `on_warn` is
called once in the lifetime of the counter file; at the budget
`on_exhausted` once and `may_start()` turns False (design spec Q22). The
file is rewritten atomically after every add; no maintained tool is used
because the state is one number and two flags."""
from __future__ import annotations

import json
import logging
import os
import shutil
import tempfile
import threading
from pathlib import Path
from typing import Callable

BYTES_PER_S = 32000          # s16le mono 16 kHz, as the in-process STT engine
FILE_VERSION = 1
log = logging.getLogger(__name__)


def seconds_of_pcm(n_bytes: int) -> float:
    return n_bytes / BYTES_PER_S


def budget_from_hours(hours: float) -> float:
    return float(hours) * 3600.0


def _noop(used: float, budget: float) -> None:
    pass


class SpeakingQuota:
    def __init__(self, path: Path, budget_s: float, *, warn_ratio: float = 0.8,
                 on_warn: Callable[[float, float], None] = _noop,
                 on_exhausted: Callable[[float, float], None] = _noop) -> None:
        self.path = Path(path)
        self.budget_s = float(budget_s)
        self._warn_at = self.budget_s * warn_ratio
        self._on_warn, self._on_exhausted = on_warn, on_exhausted
        self._lock = threading.Lock()
        data = self._load()
        self._used = float(data.get("used_s", 0.0))
        self._warned = bool(data.get("warned", False))
        self._exhausted = bool(data.get("exhausted", False))

    @property
    def _backup(self) -> Path:
        return self.path.with_name(self.path.name + ".bak")

    def _load(self) -> dict:
        """The counter file's content. A corrupt or truncated file is never fatal:
        the last good copy is used if there is one, otherwise the budget counts
        as used up (the conservative reading)."""
        if not self.path.exists():
            return {}
        for source in (self.path, self._backup):
            try:
                data = json.loads(source.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    float(data.get("used_s", 0.0))
                    return data
                raise ValueError("not an object")
            except (OSError, ValueError, TypeError) as exc:
                log.warning("speaking quota: %s is unreadable (%s)", source.name, type(exc).__name__)
        log.warning("speaking quota: no readable counter file; treating the budget as used up")
        return {"used_s": self.budget_s, "warned": True, "exhausted": True}

    @property
    def used_s(self) -> float:
        return self._used

    def state(self) -> str:
        if self._used >= self.budget_s:
            return "paused"
        return "warned" if self._used >= self._warn_at else "open"

    def may_start(self) -> bool:
        return self._used < self.budget_s

    def add(self, seconds: float) -> str:
        fire_warn = fire_exhausted = False
        with self._lock:
            self._used += float(seconds)
            if self._used >= self._warn_at and not self._warned:
                self._warned = fire_warn = True
            if self._used >= self.budget_s and not self._exhausted:
                self._exhausted = fire_exhausted = True
            self._save()
            used = self._used
        if fire_warn:
            self._on_warn(used, self.budget_s)
        if fire_exhausted:
            self._on_exhausted(used, self.budget_s)
        return self.state()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": FILE_VERSION, "used_s": self._used, "warned": self._warned,
                "exhausted": self._exhausted}
        if self.path.exists():
            try:                      # keep the last good file as the fallback
                json.loads(self.path.read_text(encoding="utf-8"))
                shutil.copyfile(self.path, self._backup)
            except (OSError, ValueError):
                pass
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".quota.", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, self.path)
