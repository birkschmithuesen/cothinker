# CoThinker — plugins/contrast_pairs/sort.py: the sort step's material and state
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The sort step of one table (issue #96): the material a table's bullets
and ranked terms give the one contrast-pairs model call, and the pure
state the step keeps while that call is pending or has answered.

Pure: no I/O, no threads; `now()` is injected. Term extraction from raw
bullets (the path `build_material` falls back to when ranked terms are
missing) belongs to the capture/merge-terms blocks, not yet built in this
repository -- that fallback here only drops `shared` to empty rather than
re-running extraction, which would be a second, divergent merge path.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

SHARED_MAX = 10          # the sort screen's top terms, always filled from the ranked list


@dataclass(frozen=True)
class SortParams:
    sort_s: float = 600.0
    soon_s: float = 30.0
    settle_s: float = 4.0
    timeout_s: float = 10.0
    themes_max: int = 5
    title_max_chars: int = 40
    line_max_chars: int = 120
    input_max_chars: int = 6000

    def to_json(self) -> dict:
        return {"sort_s": self.sort_s, "settle_s": self.settle_s,
                "timeout_s": self.timeout_s, "themes_max": self.themes_max}


@dataclass(frozen=True)
class Material:
    persons: Dict[str, List[str]]
    shared: List[str] = field(default_factory=list)

    def speakers(self) -> List[str]:
        return [p for p, bs in self.persons.items() if bs]

    def to_json(self) -> dict:
        return {"persons": {p: list(bs) for p, bs in self.persons.items()},
                "shared": list(self.shared)}

    @classmethod
    def from_json(cls, d) -> "Material":
        d = d if isinstance(d, dict) else {}
        persons = d.get("persons") if isinstance(d.get("persons"), dict) else {}
        return cls({str(p): [b for b in bs if isinstance(b, str)] for p, bs in persons.items()
                    if isinstance(bs, list)},
                   [t for t in (d.get("shared") or []) if isinstance(t, str)])


def final_bullets(stichpunkte: object) -> Dict[str, List[str]]:
    """`{person: [bullets]}` from the capture blocks' finished answers
    (shape `{"final": {answer_id: {"person", "bullets"}}}`). Any other
    shape yields `{}` rather than raising."""
    out: Dict[str, List[str]] = {}
    if not isinstance(stichpunkte, dict):
        return out
    for entry in (stichpunkte.get("final") or {}).values():
        if not isinstance(entry, dict):
            continue
        person, bullets = entry.get("person"), entry.get("bullets")
        if not isinstance(person, str) or not isinstance(bullets, list):
            continue
        out.setdefault(person, []).extend(b for b in bullets if isinstance(b, str))
    return out


def build_material(stichpunkte: object, begriffe: object, ring: List[str], *,
                    log: Callable[..., None] = print) -> Material:
    """`shared` is the top `SHARED_MAX` of the ranked terms list -- the
    merge-terms block already extracted, merged and ranked them once;
    re-doing it here would be a second, string-only merge path. Only when
    the ranked list is missing/unusable does this step fall back to an
    empty `shared` (never its own extraction: that belongs to the
    capture/merge-terms blocks)."""
    by_person = final_bullets(stichpunkte)
    persons = {p: list(by_person.get(p, [])) for p in ring}
    for p, bs in by_person.items():          # a speaker outside the ring is not dropped
        persons.setdefault(p, list(bs))

    entries = begriffe.get("terms") if isinstance(begriffe, dict) else None
    if isinstance(entries, list):
        usable = [t for t in entries if isinstance(t, dict) and isinstance(t.get("term"), str)
                  and t["term"].strip()]
        ranked = sorted(usable, key=lambda t: t["rank"] if isinstance(t.get("rank"), int) else len(entries))
        shared = [t["term"] for t in ranked[:SHARED_MAX]]
        return Material(persons, shared)

    log("contrast-pairs: ranked terms missing/unusable -- shown with no shared terms")
    return Material(persons, [])


@dataclass(frozen=True)
class Show:
    cause_type: Optional[str] = None


@dataclass(frozen=True)
class AskModel:
    pass


@dataclass(frozen=True)
class ThemesResult:
    state: str                # "shown" | "none"
    themes: list
    reason: Optional[str]     # null | model_failed | timeout | format | empty | thin


class SortStep:
    """One table's sort step: the material shown at entry, and the one
    contrast-pairs model call's result once it answers."""

    def __init__(self, params: SortParams, now: Callable[[], float]) -> None:
        self.p, self.now = params, now
        self.status = "showing"
        self.language = "en"
        self.entered_at: Optional[float] = None
        self.entered_by: Optional[str] = None
        self.entry_offset: Optional[int] = None
        self.last_answer_id: Optional[str] = None
        self.material = Material({})
        self.themes_state = "pending"
        self.themes_reason: Optional[str] = None
        self.themes: list = []
        self.echo: list = []
        self.model_called_at: Optional[float] = None
        self.themes_at: Optional[float] = None
        self.done_at: Optional[float] = None
        self.done_by: Optional[str] = None
        self.exit_offset: Optional[int] = None
        self._asked = False

    def enter(self, entry_offset: int, last_answer_id: Optional[str], entered_by: str,
              material: Material, language: str) -> list:
        self.entered_at = self.now()
        self.entry_offset, self.last_answer_id, self.entered_by = entry_offset, last_answer_id, entered_by
        self.material, self.language = material, language
        n = len(material.speakers())
        if n < 2:
            self.themes_state, self.themes_reason = "none", ("empty" if n == 0 else "thin")
            self._asked = True
        return [Show("swipe")]

    def on_final_ready(self) -> list:
        return self._ask()

    def on_settle(self) -> list:
        return self._ask()

    def _ask(self) -> list:
        if self._asked or self.status != "showing":
            return []
        self._asked = True
        self.model_called_at = self.now()
        return [AskModel()]

    def add_echo(self, text: str, persons: List[str], pair: Optional[int], at_ms: int) -> None:
        """One accepted addition of the rolling echo, oldest first. `pair`
        is the contrast pair's index it continues, or None."""
        self.echo.append({"text": text, "persons": list(persons), "at": at_ms, "pair": pair})

    def on_themes(self, result: ThemesResult) -> list:
        if self.themes_state != "pending" or self.status != "showing":
            return []                 # late or duplicate: discarded
        self.themes_at = self.now()
        if result.state == "shown" and result.themes:
            self.themes_state, self.themes, self.themes_reason = "shown", list(result.themes), None
            return [Show("sort_themes")]
        self.themes_state, self.themes, self.themes_reason = "none", [], result.reason or "format"
        return [Show("sort_fallback")]

    def snapshot(self) -> dict:
        return {"schema": 1, "step": "sort", "status": self.status, "language": self.language,
                "params": self.p.to_json(), "entered_at": self.entered_at, "entered_by": self.entered_by,
                "entry_offset": self.entry_offset, "last_answer_id": self.last_answer_id,
                "material": self.material.to_json(), "themes_state": self.themes_state,
                "themes_reason": self.themes_reason,
                "pairs": list(self.themes) if self.themes_state == "shown" else [],
                "echo": list(self.echo),
                "model_called_at": self.model_called_at, "themes_at": self.themes_at,
                "done_at": self.done_at, "done_by": self.done_by, "exit_offset": self.exit_offset}
