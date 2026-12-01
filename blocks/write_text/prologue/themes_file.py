# CoThinker — the wall's themes file, read side
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The per-scope theme and contrast rounds the wall process writes to `wand-themen.json`. The
prologue input builder only reads the applied round."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

@dataclass(frozen=True)
class RoundResult:
    input_ids: tuple
    themes: tuple      # tuple[dict(id, name, term_ids)]
    contrasts: tuple   # tuple[dict(a, b, evidence_a, evidence_b)]
    at_ms: int

    def to_json(self) -> dict:
        return {"input_ids": list(self.input_ids),
                "themes": [dict(t, term_ids=list(t["term_ids"])) for t in self.themes],
                "contrasts": [dict(c) for c in self.contrasts], "at_ms": self.at_ms}

    @staticmethod
    def from_json(obj) -> Optional["RoundResult"]:
        try:
            if not isinstance(obj, dict):
                return None
            themes = tuple({"id": str(t["id"]), "name": str(t["name"]),
                            "term_ids": [str(w) for w in t["term_ids"]]} for t in obj["themes"])
            contrasts = tuple({k: str(c[k]) for k in ("a", "b", "evidence_a", "evidence_b")}
                              for c in obj["contrasts"])
            return RoundResult(input_ids=tuple(str(w) for w in obj["input_ids"]), themes=themes,
                               contrasts=contrasts, at_ms=int(obj["at_ms"]))
        except (KeyError, TypeError, ValueError):
            return None


@dataclass
class ThemesScope:
    state: str = "idle"                 # idle | computing | ready | applied | failed
    requested_ids: tuple = ()
    dirty: bool = False
    snapshot: Optional[RoundResult] = None
    applied: Optional[RoundResult] = None
    version: int = 0
    last_outcome: str = ""

    def to_json(self) -> dict:
        return {"state": self.state, "requested_ids": list(self.requested_ids), "dirty": self.dirty,
                "snapshot": self.snapshot.to_json() if self.snapshot else None,
                "applied": self.applied.to_json() if self.applied else None,
                "version": self.version, "last_outcome": self.last_outcome}

    @staticmethod
    def from_json(obj) -> "ThemesScope":
        if not isinstance(obj, dict):
            return ThemesScope()
        try:
            state = str(obj.get("state", "idle"))
            if state not in ("idle", "computing", "ready", "applied", "failed"):
                state = "idle"
            dirty = bool(obj.get("dirty", False))
            if state == "computing":  # the thread died with the process 
                state, dirty = "idle", True
            return ThemesScope(
                state=state, requested_ids=tuple(str(w) for w in obj.get("requested_ids", ())), dirty=dirty,
                snapshot=RoundResult.from_json(obj.get("snapshot")), applied=RoundResult.from_json(obj.get("applied")),
                version=int(obj.get("version", 0)), last_outcome=str(obj.get("last_outcome", "")))
        except (TypeError, ValueError):
            return ThemesScope()


THEMES_FILE = "wand-themen.json"


class ThemesFile:
    """`<run>/wand-themen.json`: the per-scope snapshots, so a restart keeps a held or
    applied round. Written atomically and only when the content changed ."""

    def __init__(self, run_dir) -> None:
        self.path = Path(run_dir) / THEMES_FILE
        self._last: Optional[str] = None

    def read(self) -> dict:
        try:
            obj = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        scopes = obj.get("scopes") if isinstance(obj, dict) else None
        if not isinstance(scopes, dict):
            return {}
        return {k: ThemesScope.from_json(v) for k, v in scopes.items() if isinstance(k, str)}
