# CoThinker — plugins/intro_round/roles.py: role finding by seat
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Role finding, ported from the previous one-day implementation's hub: a
seat's role is already known from the session's role roster (each role
dict carries its own `seat_order`), bound straight away -- never guessed
from a fuzzy match on what someone said.

Deliberately NOT ported here: the previous implementation's voice-driven
fallback (a fuzzy match of the transcript against the remaining role
names, for an older fixture with no `seat_order` at all). That fallback
only exists to cover a gap the per-seat roster already closes by
construction in this block (every role here carries `seat_order`), and it
depends on live, speaker-labelled audio (volume, turn-relative byte
offsets, a voiceprint clip) that belongs to the STT pipeline, out of this
issue's scope. A future STT mic-holder block that feeds this one
speaker-labelled text without a seat already bound to the turn is where
that fallback would be re-added, against `remaining()` below.

Pure, stdlib-only: no I/O, no clock.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

Role = Mapping[str, object]


def role_label(role: Role) -> str:
    """"given · short" when the role has an invented given name, "short"
    alone otherwise."""
    given = role.get("given")
    return f"{given} · {role['short']}" if given else str(role["short"])


def icon_for_object(obj: object, icons: Mapping[str, str]) -> str:
    """The icon id for `obj`, or "": an unknown, empty or non-string object
    never gets an icon, only text."""
    if not isinstance(obj, str) or not obj:
        return ""
    icon = icons.get(obj)
    return icon if isinstance(icon, str) else ""


def role_for_seat(roles: Sequence[Role], seat: int) -> Optional[Role]:
    """The role whose own `seat_order` is `seat`, or None when no role
    carries this seat."""
    for role in roles:
        if role.get("seat_order") == seat:
            return role
    return None


def remaining(roles: Sequence[Role], bound_seats: Sequence[int]) -> list:
    """The `short` names of every role whose seat has not bound yet --
    what a future voice-driven fallback would fuzzy-match against."""
    bound = set(bound_seats)
    return [role["short"] for role in roles if role.get("seat_order") not in bound]


def role_finding_card_payload(role: Role, icons: Mapping[str, str]) -> dict:
    """The per-seat `role_finding_card` intent payload: the role's own
    label, given name, object (with its icon id), bio and story."""
    return {"label": role_label(role),
            "given": str(role.get("given") or ""),
            "object": str(role.get("object") or ""),
            "icon": icon_for_object(role.get("object", ""), icons),
            "bio": str(role.get("bio") or ""),
            "story": str(role.get("story") or "")}


def points_payload(roles: Sequence[Role], icons: Mapping[str, str]) -> dict:
    """The room-wide `vorstellen_points` intent payload: a plain bullet
    list per seat, no field headings. `icon` reuses the same object ->
    icon mapping `role_finding_card_payload` uses, never a second lookup."""
    persons: dict = {}
    for role in roles:
        seat = role.get("seat_order")
        if not isinstance(seat, int) or isinstance(seat, bool):
            continue
        persons[f"P{seat}"] = {
            "given": str(role.get("given") or ""),
            "icon": icon_for_object(role.get("object", ""), icons),
            "points": list(role.get("points") or []),
        }
    return {"persons": persons}
