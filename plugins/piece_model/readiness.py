# CoThinker — plugins/piece_model/readiness.py: phase readiness and offers
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Whether the group's piece meets the conditions of a work phase, what is
missing, and how to ask for it -- and an offer shown to the group once the
next phase becomes reachable.

An unmet condition never blocks a phase change: `phase_readiness` only
reports; `set_current_phase` always succeeds, whatever `phase_readiness`
said about the piece. A declined offer is not repeated until the piece
actually changes (tracked by `piece["rev"]`, the same revision counter
`PieceStore` bumps on every write), so asking twice never turns into
nagging.

Every function here is pure: it mutates the `piece` dict it is given (or
only reads it) and returns a plain dict, the same `_ok`/`_refused` shape
`structure.py` uses. Wiring this into `PieceStore.update` and into an
actual `prompt` view intent is left to the block's later session-runtime
wiring, same as the rest of this package today.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping

from .store import live
from .views import piece_summary

NOT_SET = "(not set)"

PHASES: tuple[str, ...] = (
    "terms",
    "questions",
    "interviews",
    "frame",
    "interview_selection",
    "scene_cards",
    "stage_script",
)

PHASE_TITLES: dict[str, str] = {
    "terms": "Terms",
    "questions": "Questions",
    "interviews": "Interviews",
    "frame": "Frame",
    "interview_selection": "Interview Selection",
    "scene_cards": "Scene Cards",
    "stage_script": "Stage Script",
}

#: The phase whose readiness overview lists every unset item explicitly,
#: and whose confirmation is cleared by any phase change below it.
P5_PHASE = "interview_selection"


def _ok(data: dict, changed: bool = False, warnings: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "warnings": warnings or [], "error": None, "changed": changed}


def _refused(error: str) -> dict:
    return {"ok": False, "data": {}, "warnings": [], "error": error, "changed": False}


def _counts(piece: dict) -> Mapping[str, object]:
    return piece.get("counts", {})


def _count(piece: dict, key: str) -> int:
    try:
        return int(_counts(piece).get(key, 0) or 0)
    except (TypeError, ValueError):
        return 0


def figures_decided(piece: dict) -> bool:
    """Figures count as decided once the group fixed the cast list, or said
    the performers play themselves -- there is no cast list to fix then."""
    frame = piece.get("frame", {})
    return bool(frame.get("figures_fixed")) or bool(frame.get("performers_as_themselves"))


def _terms_captured(piece: dict) -> bool:
    return _count(piece, "terms") > 0


def _questions_drafted(piece: dict) -> bool:
    return _count(piece, "questions") > 0


def _interviews_condensed(piece: dict) -> bool:
    return _count(piece, "condensed") > 0


def _setting_set(piece: dict) -> bool:
    return bool((piece.get("frame", {}).get("setting") or "").strip())


def _story_set(piece: dict) -> bool:
    return bool((piece.get("frame", {}).get("story") or "").strip())


def _scenes_planned(piece: dict) -> bool:
    scene_count = piece.get("frame", {}).get("scene_count")
    return bool(live(piece)) or bool(str(scene_count or "").strip())


def _scenes_exist(piece: dict) -> bool:
    return bool(live(piece))


def _material_adopted(piece: dict) -> bool:
    return _count(piece, "material") > 0


def _all_cards_confirmed(piece: dict) -> bool:
    scenes = live(piece)
    return bool(scenes) and all(s.get("card_confirmed") for s in scenes)


@dataclass(frozen=True)
class Condition:
    id: str
    check: Callable[[dict], bool]
    ask: Mapping[str, str]


GATES: dict[str, tuple[Condition, ...]] = {
    "terms": (),
    "questions": (
        Condition("terms_captured", _terms_captured,
                  {"en": "Capture at least one term before drafting questions."}),
    ),
    "interviews": (
        Condition("questions_drafted", _questions_drafted,
                  {"en": "Draft at least one interview question before the interviews."}),
    ),
    "frame": (
        Condition("interviews_condensed", _interviews_condensed,
                  {"en": "Condense at least one interview before inventing the frame."}),
    ),
    "interview_selection": (
        Condition("setting_set", _setting_set,
                  {"en": "The setting is not set yet -- where, when, on what occasion."}),
        Condition("figures_decided", figures_decided,
                  {"en": "The cast is not decided yet -- fix the figure list, "
                         "or say the performers play themselves."}),
        Condition("story_set", _story_set,
                  {"en": "The story is not set yet -- what happens, how it ends."}),
        Condition("scenes_planned", _scenes_planned,
                  {"en": "There are no scenes yet -- plan at least one, or set a scene count."}),
    ),
    "scene_cards": (
        Condition("scenes_exist", _scenes_exist,
                  {"en": "There are no scenes yet."}),
        Condition("material_adopted", _material_adopted,
                  {"en": "No interview passage has been adopted into a scene yet."}),
    ),
    "stage_script": (
        Condition("all_cards_confirmed", _all_cards_confirmed,
                  {"en": "Not every scene has a confirmed scene card yet."}),
    ),
}


def gate_condition_ids(phase: str) -> list[str]:
    return [c.id for c in GATES[phase]]


def _frame_overview(piece: dict) -> dict:
    """The readiness overview for `P5_PHASE`: every item the group fixed in
    the frame phase, with `NOT_SET` standing in for anything still open --
    never silently blank, so what is missing reads as missing."""
    frame = piece.get("frame", {})
    cast = piece.get("cast", [])
    scenes = live(piece)
    scene_count = frame.get("scene_count")
    if scenes:
        scene_rows = [s.get("title") or NOT_SET for s in scenes]
    elif str(scene_count or "").strip():
        scene_rows = [f"{scene_count} planned"]
    else:
        scene_rows = [NOT_SET]
    return {
        "setting": frame.get("setting") or NOT_SET,
        "figures": [c.get("name", "") for c in cast] or [NOT_SET],
        "story": frame.get("story") or NOT_SET,
        "scenes": scene_rows,
    }


def phase_readiness(piece: dict, phase: str) -> dict:
    """Read-only: whether `phase`'s conditions hold, what is missing and how
    to ask for it, plus an overview of the piece -- `P5_PHASE`'s overview
    lists every unset item explicitly, every other phase's is the piece
    summary. Never changes the piece."""
    if phase not in PHASES:
        return _refused(f"unknown_phase: {phase}")

    missing = [{"condition": c.id, "ask": dict(c.ask)}
               for c in GATES[phase] if not c.check(piece)]
    overview = _frame_overview(piece) if phase == P5_PHASE else piece_summary(piece)
    return _ok({"phase": phase, "ready": not missing, "missing": missing, "overview": overview})


def set_current_phase(piece: dict, phase: str) -> dict:
    """The group's own act, never gated by `phase_readiness`: moving to
    `phase` always succeeds. Moving to `P5_PHASE` or any phase below it
    clears an existing phase-5 confirmation -- it no longer matches what the
    group confirmed, so the next time they reach `P5_PHASE` the overview is
    shown again."""
    if phase not in PHASES:
        return _refused(f"unknown_phase: {phase}")
    if piece.get("current_phase") == phase:
        return _ok({"current_phase": phase}, warnings=["phase unchanged"])

    piece["current_phase"] = phase
    cleared = False
    if PHASES.index(phase) <= PHASES.index(P5_PHASE) and piece.get("phase5_confirmed"):
        piece["phase5_confirmed"] = False
        cleared = True
    return _ok({"current_phase": phase, "phase5_confirmation_cleared": cleared}, changed=True)


def confirm_phase5_overview(piece: dict) -> dict:
    """The group confirms the `P5_PHASE` overview it was shown."""
    piece["phase5_confirmed"] = True
    return _ok({"phase5_confirmed": True}, changed=True)


def next_phase(phase: str) -> str | None:
    index = PHASES.index(phase)
    return PHASES[index + 1] if index + 1 < len(PHASES) else None


def phase_offer(piece: dict) -> dict | None:
    """The `phase:offer` prompt to show the room, or None: no next phase, the
    next phase is not ready yet, or the group already declined this exact
    offer and the piece has not changed since (`piece["rev"]`)."""
    current = piece.get("current_phase", PHASES[0])
    upcoming = next_phase(current)
    if upcoming is None:
        return None

    readiness = phase_readiness(piece, upcoming)
    if not readiness["data"]["ready"]:
        return None

    declined = piece.get("phase_offer")
    if (declined and declined.get("phase") == upcoming and declined.get("declined")
            and piece.get("rev", 0) <= declined.get("since_rev", -1)):
        return None

    return {"id": "phase:offer", "block": "piece-model", "kind": "prompt", "audience": "room",
            "payload": {"phase": upcoming, "title": PHASE_TITLES[upcoming]}}


def decline_offer(piece: dict, phase: str) -> dict:
    """"Not yet": the offer for `phase` is declined, but only until the piece
    changes -- tracked by the revision it was declined at."""
    piece["phase_offer"] = {"phase": phase, "declined": True, "since_rev": piece.get("rev", 0)}
    return _ok({"phase": phase, "declined": True}, changed=True)
