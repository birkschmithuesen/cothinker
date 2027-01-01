#!/usr/bin/env python3
# CoThinker — hot-reload loader with last-good fallback
# Copyright (C) 2026 Birk Schmithuesen

# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One small loader every hand-edited text file (roles/questions/setting_questions/
app_strings/strings) goes through -- MUST 2/3.

`get(path, parse_and_validate)` re-reads and re-parses `path` only when its
`stat()` (mtime_ns, size) differs from the last good read, so an unchanged
file costs one `stat()` call, not a re-parse, on every access during a
running table. A file that fails `parse_and_validate` (raises any exception)
never breaks the table: the previous good value stays live, in memory and as
`<name>.lastgood.json` next to the run data, so a hub restart with a broken
file falls back to that copy too. Exactly one ERROR log line is written per
*bad mtime* -- editing the same broken content again (same mtime) stays
silent; fixing it clears the error.

If there is no good value at all (first-ever load, broken file, no last-good
copy on disk), the original exception propagates unchanged -- the caller's
existing `except (OSError, ValueError)` fail-fast behaviour is untouched.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Optional, TypeVar, Union

T = TypeVar("T")

_MISSING = object()


@dataclass
class _Entry:
    mtime_ns: int
    size: int
    value: object
    bad_mtime_ns: object = None   # the mtime_ns of the last bad read already logged, or None
    error: Optional[str] = None   # the file's `name` while invalid (falling back), else None


_cache: Dict[str, _Entry] = {}


def reset() -> None:
    """Tests only: drop every cached entry."""
    _cache.clear()


def current_errors() -> Dict[str, str]:
    """`{path: name}` for every file presently falling back to its last good
    version. Just the bare `name`, not a rendered message: the operator desk
    message's own WORDING lives with the desk -- the loader only carries the structured fact."""
    return {k: e.error for k, e in _cache.items() if e.error}


def _lastgood_path(name: str, lastgood_dir: Optional[Path]) -> Optional[Path]:
    return (Path(lastgood_dir) / f"{name}.lastgood.json") if lastgood_dir is not None else None


def _read_lastgood(name: str, lastgood_dir: Optional[Path],
                   parse_and_validate: Callable[[str], T]) -> object:
    p = _lastgood_path(name, lastgood_dir)
    if p is None or not p.is_file():
        return _MISSING
    try:
        return parse_and_validate(p.read_text(encoding="utf-8"))
    except Exception:
        return _MISSING


def get(path: Union[str, Path], parse_and_validate: Callable[[str], T], *,
        name: Optional[str] = None, lastgood_dir: Optional[Path] = None,
        log: Callable[[str], None] = print) -> T:
    path = Path(path)
    name = name or path.name
    # Keyed by (path, name), not path alone: two callers reading the SAME file with
    # DIFFERENT parse_and_validate functions (e.g. flow.py's own role-id set vs.
    # prologue_input.py's full role rows, both from roles.<language>.json) must not
    # collide -- pass a distinct `name` when that is the case.
    key = f"{path}\x00{name}"
    entry = _cache.get(key)
    stat_mtime_ns = None
    try:
        st = path.stat()
        stat_mtime_ns, size = st.st_mtime_ns, st.st_size
        if entry is not None and entry.mtime_ns == stat_mtime_ns and entry.size == size:
            return entry.value
        text = path.read_text(encoding="utf-8")
        value = parse_and_validate(text)
    except Exception as e:
        msg = f"{type(e).__name__}: {e}"
        if entry is None:
            lg = _read_lastgood(name, lastgood_dir, parse_and_validate)
            if lg is _MISSING:
                raise
            entry = _Entry(mtime_ns=-1, size=-1, value=lg)
        if entry.bad_mtime_ns != stat_mtime_ns:
            log(f"ERROR textfile {name} invalid ({msg}) -- previous version stays active")
            entry.bad_mtime_ns = stat_mtime_ns
        entry.error = name
        _cache[key] = entry
        return entry.value
    _cache[key] = _Entry(mtime_ns=stat_mtime_ns, size=size, value=value)
    lg_path = _lastgood_path(name, lastgood_dir)
    if lg_path is not None:
        try:
            lg_path.parent.mkdir(parents=True, exist_ok=True)
            lg_path.write_text(text, encoding="utf-8")
        except OSError:
            pass  # best-effort only -- a run dir not yet on disk never blocks the good load itself
    return value
