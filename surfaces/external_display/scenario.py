# CoThinker — surfaces/external_display: an instance's fixture scenario
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""An instance's invented fixture scenario (`fixtures/one-day.json`): per cue, per table, the
view-intent payloads blocks emit (wall themes, discussion rows, prologue, poster, feedback
round) and room-level ones (feedback talk time). The design-gate launchers play it so the wall
and the phone show cues 5-9 with content (issue #344). An instance without the file has none.

File shape: `{"posters": {nn: repo-relative PNG}, "cues": {cue: {"tables": {nn: {intent id:
payload}}, "room": {intent id: payload}}}}`. Intents of a cue apply from that cue on."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

from shared.surface import ViewIntent

REPO = Path(__file__).resolve().parents[2]
SCENARIO = Path("fixtures") / "one-day.json"
KIND_OF = {"graph:wall-themes": "graph", "condense:discussion": "artefact",
           "write-text:scene_state": "status", "feedback-round:status": "status",
           "talk:feedback": "status"}


def _kind(intent_id: str) -> str:
    if intent_id.startswith("poster:"):
        return "artefact"
    if intent_id not in KIND_OF:
        raise ValueError(f"fixture scenario: unknown intent id {intent_id!r}")
    return KIND_OF[intent_id]


def _intent(intent_id: str, payload) -> ViewIntent:
    return ViewIntent(id=intent_id, block="fixture", kind=_kind(intent_id), audience="room",
                      payload=payload)


@dataclass(frozen=True)
class Scenario:
    cues: dict
    posters: dict

    def _cues_upto(self, phase_ids: Sequence[str], upto: str) -> list[str]:
        ids = list(phase_ids)
        return [c for c in ids[:ids.index(upto) + 1] if c in self.cues]

    def table_intents(self, phase_ids: Sequence[str], upto: str) -> dict[str, list[ViewIntent]]:
        out: dict[str, list[ViewIntent]] = {}
        for cue in self._cues_upto(phase_ids, upto):
            for nn, by_id in sorted((self.cues[cue].get("tables") or {}).items()):
                out.setdefault(nn, []).extend(_intent(i, p) for i, p in by_id.items())
        return out

    def room_intents(self, phase_ids: Sequence[str], upto: str) -> list[ViewIntent]:
        return [_intent(i, p) for cue in self._cues_upto(phase_ids, upto)
                for i, p in (self.cues[cue].get("room") or {}).items()]

    def poster_bytes(self, nn: str) -> Optional[bytes]:
        rel = self.posters.get(nn)
        if not isinstance(rel, str):
            return None
        try:
            return (REPO / rel).read_bytes()
        except OSError:
            return None


def load(instance) -> Optional[Scenario]:
    """The instance's scenario, None without an instance or without the file. A broken file
    raises: a fixture that silently plays nothing would hide a regression."""
    if instance is None:
        return None
    path = Path(instance.root) / SCENARIO
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    scen = Scenario(cues=dict(data.get("cues") or {}), posters=dict(data.get("posters") or {}))
    for cue in scen.cues.values():                       # validate every id up front
        for by_id in (cue.get("tables") or {}).values():
            for i in by_id:
                _kind(i)
        for i in cue.get("room") or {}:
            _kind(i)
    return scen
