#!/usr/bin/env python3
# CoThinker — prologue: time budget for the profiles path (B7)
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""B7 (analyse-beschleunigung-2026-10-30.md): "Zeitbudget als Skript: Restzeit
messen statt schätzen; unter einer Grenze Überarbeitung überspringen." the orchestrating
agent never guesses elapsed time -- it asks a script for the remaining time, which
wraps the two functions here, and acts on the number.

`mark_start()`/`remaining_s()` split instead of the agent tracking a timestamp
itself: the one-turn orchestration text (prologue_run_profiles.
START_TEXT) carries `giveup_s` but no start timestamp, and the model has no
clock tool of its own (`agent.enabled_toolsets` has no generic terminal command
beyond this skill's own scripts) -- a state file on disk is the only thing both
calls (one at flow start, one before the revision decision) can share.
"""
from __future__ import annotations

import time
from pathlib import Path

START_MARKER = ".prolog-start"
# Revision is a writer turn plus a recheck script call; the B1+B3+B4+B5
# projection (analyse-beschleunigung-2026-10-30.md) estimates it at ~40s. The
# floor leaves headroom for that call actually returning before giveup_s.
DEFAULT_FLOOR_S = 90.0


def mark_start(table_dir: Path, now: float) -> None:
    """Writes the start marker, atomically (temp file + replace, same pattern
    as scene.write_snapshot) so a crash mid-write never leaves a
    half-written timestamp behind."""
    marker = table_dir / START_MARKER
    tmp = marker.with_name(f".{marker.name}.tmp")
    tmp.write_text(str(now), encoding="utf-8")
    tmp.replace(marker)


def remaining_s(table_dir: Path, giveup_s: float, now: float) -> float:
    """`giveup_s` minus elapsed since `mark_start()`. No start marker (it was
    never written, or this call races ahead of it) means "assume no time has
    passed yet" -- the full budget, never a crash and never a false skip."""
    marker = table_dir / START_MARKER
    try:
        started = float(marker.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return giveup_s
    return giveup_s - (now - started)


def should_skip_revision(table_dir: Path, giveup_s: float, now: float,
                         floor_s: float = DEFAULT_FLOOR_S) -> bool:
    return remaining_s(table_dir, giveup_s, now) < floor_s


def now() -> float:
    return time.time()
