# CoThinker — plugins/dramaturgy_checks/card_fidelity.py: card vs written
# text (issue #74)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Two deterministic checks of a scene's written text against its own card
(`scene["points"]`), ported from the long format's `kartentreue.py`: no
model call.

`contradictions`: a card point that explicitly rules something out (a
negation marker: "doesn't say that", "without saying") whose excluded
wording shows up verbatim in the text anyway.

`missing_keywords`: a card point starting with `REQUIRED` names a list of
keywords (usually after a dash, otherwise after "about"); whichever of them
is missing from the written text comes back.

Both are a subset of, not a replacement for, a judge model's card-fidelity
check (out of scope here, issue #74's "Out"): they only catch the literal,
mechanically checkable case.
"""
from __future__ import annotations

import re

from .mechanics import Finding


def _normalize(text: str) -> str:
    return " ".join((text or "").split()).casefold()


def _core_form(word: str) -> str:
    """Without a parenthetical addition ("Pietro Maso (Verona)" ->
    "Pietro Maso") -- the card often appends a place that may be missing
    from the text without the keyword itself being missing."""
    return re.sub(r"\s*\([^)]*\)\s*", " ", word or "").strip()


# ---------------------------------------------------------------------------
# Negated card points
# ---------------------------------------------------------------------------

_NEGATION_MARKERS = (
    r"senza\s+dire\s+che\s+", r"senza\s+dire\s+", r"non\s+dice\s+che\s+",
    r"non\s+dice\s+", r"without\s+saying\s+that\s+", r"without\s+saying\s+",
    r"doesn'?t\s+say\s+that\s+", r"doesn'?t\s+say\s+", r"does\s+not\s+say\s+",
)
_NEGATION = re.compile(
    "(?:" + "|".join(_NEGATION_MARKERS) + r")(?P<content>[^.;\n]+)", re.IGNORECASE)

#: Below this length a "negated content" is too unspecific to check against
#: the text (e.g. a bare "that").
MIN_NEGATED_LENGTH = 4


def contradictions(points: list[str], text: str) -> list[str]:
    """Negated content from the card's points that shows up verbatim in the
    text anyway -- one line per find (point + the matching spot)."""
    text_norm = _normalize(text)
    found = []
    for point in points or []:
        for match in _NEGATION.finditer(point or ""):
            content = match.group("content").strip(" .;,-")
            if len(content) < MIN_NEGATED_LENGTH:
                continue
            if _normalize(content) in text_norm:
                found.append(f'{point.strip()} -- yet in the text: "{content}"')
    return found


# ---------------------------------------------------------------------------
# REQUIRED keywords
# ---------------------------------------------------------------------------

_REQUIRED_POINT = re.compile(r"^\s*REQUIRED\b[^:]*:\s*(?P<rest>.+)$", re.IGNORECASE)
#: Filler phrases that only point at the scene's attached quotes, no
#: keyword of their own.
_FILLER_PHRASE = re.compile(
    r"\b(all\s+)?the\s+quotes\s+below\b"
    r"|\balso\s+included\b"
    r"|\bthis\s+scene\s+includes\s+all\b",
    re.IGNORECASE,
)
_LIST_DASH = re.compile(r"\s(?:--|–|—)\s")
_SEPARATOR = re.compile(r",|\band\b")


def _list_segment(rest: str) -> str:
    """The part of `rest` that actually carries the keyword list -- after
    the last list dash, otherwise the whole rest minus the filler phrase and
    a leading "about"."""
    without_filler = _FILLER_PHRASE.sub(" ", rest)
    parts = _LIST_DASH.split(without_filler)
    segment = parts[-1] if len(parts) > 1 else without_filler
    return re.sub(r"^\s*about\s+", "", segment.strip(), flags=re.IGNORECASE)


def required_keywords(points: list[str]) -> list[str]:
    """Every keyword named by the card's REQUIRED points -- deduplicated,
    in the points' order."""
    found: list[str] = []
    for point in points or []:
        match = _REQUIRED_POINT.match(point or "")
        if match is None:
            continue
        segment = _list_segment(match.group("rest"))
        for part in _SEPARATOR.split(segment):
            word = part.strip(" .;-")
            if len(word) >= 3 and word not in found:
                found.append(word)
    return found


def missing_keywords(points: list[str], text: str) -> list[str]:
    """Keywords from REQUIRED points that are missing from the written text
    -- neither verbatim nor (without a parenthetical) in their core form."""
    text_norm = _normalize(text)
    missing = []
    for word in required_keywords(points):
        if _normalize(word) in text_norm:
            continue
        if _normalize(_core_form(word)) in text_norm:
            continue
        missing.append(word)
    return missing


def card_fidelity_findings(scene_points: list[str], scene_text: str, scene_id: int) -> list[Finding]:
    findings = [
        Finding("card_fidelity_contradiction", "hard", scene_id, line)
        for line in contradictions(scene_points, scene_text)
    ]
    findings.extend(
        Finding("card_fidelity_missing_keyword", "hard", scene_id,
                f'The card requires the keyword "{word}", but it is missing '
                f'from the scene text.')
        for word in missing_keywords(scene_points, scene_text)
    )
    return findings
