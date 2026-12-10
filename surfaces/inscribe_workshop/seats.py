# CoThinker — surfaces/inscribe_workshop: seats of one table
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Who sits where: seat hello, seat occupancy, the panel each seat shows, the
login gate (mic permission per seat) and the `seats` payload.

Pure state, no sockets and no clock: a connection is any hashable object, time
comes in as an argument. `SeatState` is not thread-safe on its own; the table
calls it under its lock. Roles and object icons are optional instance data
(`content/roles.<language>.json`, `content/object_icons.json`); without them a
table has five empty seats."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Hashable, Iterable, Mapping, Optional

from shared.instance import InstanceConfig, InstanceError

DEFAULT_RING = 5                 # seats at a table without role data
VIEWS = ("mic", "questions", "timer", "now", "all")
DISPLAY_FALLBACK = "all"         # an unknown view is a display, never a recorder
AUTO = "auto"
SEAT = "seat"                    # a hello naming a seat: "resolve my panel from my seat"
ROTATION = ("timer", "now", "all")   # panels that rotate across the other seats
COMBINED = "combined"            # one passive view instead of the rotation
DISCUSSION_PANEL = "now"         # every seat's panel once a step is running
CHECK_PANEL = "timer"            # the one seat that keeps the question checklist
CHECK_STEP = "sort"
CHECK_SEAT = 3
_TOKEN = re.compile(r"\A[A-Za-z0-9_-]{1,32}\Z")

ALLOWED = "allowed"
BLOCKED = "blocked"
BUSY = "busy"                    # the device is exhausted, not refused: reloading helps


@dataclass(frozen=True)
class Hello:
    view: str
    device: Optional[str]        # None: this socket can never reclaim
    legacy: bool
    seat: Optional[int] = None   # set only when view == SEAT


def _token(v) -> Optional[str]:
    return v if isinstance(v, str) and _TOKEN.match(v) else None


def _seat_number(v) -> Optional[int]:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 1 else None


def parse_hello(msg: Mapping) -> Hello:
    """Only the seat case is acted on by this surface; the other views parse
    the same way so a caller can tell them apart and ignore them."""
    seat = _seat_number(msg.get("seat"))
    if seat is not None and msg.get("view") is None:
        return Hello(SEAT, _token(msg.get("device")), False, seat=seat)
    view = msg.get("view")
    if view is None:
        client = _token(msg.get("client")) or "unknown"
        return Hello("mic", _token(msg.get("device")) or f"legacy-{client}", True)
    if view == AUTO:
        return Hello(AUTO, _token(msg.get("device")), False)
    if view not in VIEWS:
        view = DISPLAY_FALLBACK
    return Hello(view, _token(msg.get("device")), False)


def seat_panel(seat: int, mic_seat: int, ring_size: int, passive_view: str = "rotate") -> str:
    """The panel `seat` (1-based) shows, given which seat holds the mic: itself
    (mic), the seat right before it in the ring asks the questions, the rest
    rotate timer/now/all in ring order, or all show COMBINED."""
    if ring_size <= 0:
        return DISPLAY_FALLBACK
    offset = (seat - mic_seat) % ring_size
    if offset == 0:
        return "mic"
    if offset == ring_size - 1:
        return "questions"
    if passive_view == COMBINED:
        return COMBINED
    return ROTATION[(offset - 1) % len(ROTATION)]


def _padded_strings(values, n: int) -> list:
    out = [str(v) if isinstance(v, str) else "" for v in list(values)[:n]]
    return out + [""] * (n - len(out))


def connected_seats_payload(connected: Iterable[int], ring_size: int, objects, icons=None) -> dict:
    """The `seats` message core: connected seats, plus each seat's object and
    icon id (`objects[i]`/`icons[i]` belong to seat `i + 1`); both lists always
    have exactly `ring_size` entries."""
    return {"connected": sorted(set(connected)), "ring_size": ring_size,
            "objects": _padded_strings(objects, ring_size),
            "icons": _padded_strings(icons if icons is not None else [], ring_size)}


def next_connected_seat(after: int, connected: Iterable[int], ring_size: int) -> Optional[int]:
    """The next connected seat strictly after `after` (1-based, wraps), or None."""
    connected = set(connected)
    if not connected or ring_size <= 0:
        return None
    for step in range(1, ring_size + 1):
        candidate = ((after - 1 + step) % ring_size) + 1
        if candidate in connected:
            return candidate
    return None


class MicSlot:
    """One holder per seat. Sockets are opaque objects compared by identity."""

    def __init__(self) -> None:
        self.holder = None
        self.holder_device: Optional[str] = None

    def claim(self, sock, device: Optional[str]):
        """(granted, demoted): demoted is the old socket of a same-device reclaim."""
        if self.holder is None or self.holder is sock:
            self.holder, self.holder_device = sock, device
            return True, None
        if device is not None and device == self.holder_device:
            old, self.holder = self.holder, sock
            return True, old
        return False, None

    def release(self, sock) -> None:
        if self.holder is sock:
            self.holder, self.holder_device = None, None


class LoginGate:
    """Per seat: has the phone's browser allowed the microphone?"""

    def __init__(self) -> None:
        self._mic: dict[int, str] = {}      # seat -> ALLOWED | BLOCKED | BUSY; absent == pending

    def login(self, seat: int) -> None:
        """A seat connects: its mic status starts pending again, never a stale grant."""
        self._mic.pop(seat, None)

    def logout(self, seat: int) -> None:
        self._mic.pop(seat, None)

    def set_mic(self, seat: int, allowed: bool, busy: bool = False) -> None:
        self._mic[seat] = ALLOWED if allowed else BUSY if busy else BLOCKED

    def status(self, seat: int) -> Optional[str]:
        return self._mic.get(seat)


def icon_for_object(obj: object, mapping: Mapping) -> Optional[str]:
    """The icon id for `obj`, or None: unknown, empty or non-string objects get no icon."""
    if not isinstance(obj, str) or not obj:
        return None
    icon = mapping.get(obj)
    return icon if isinstance(icon, str) else None


def _instance_json(instance: InstanceConfig | None, rel: str):
    if instance is None:
        return None
    try:
        return json.loads(instance.content(rel).read_text(encoding="utf-8"))
    except (InstanceError, OSError, ValueError):
        return None


def load_seat_roles(instance: InstanceConfig | None, language: str) -> dict[int, dict]:
    """`content/roles.<language>.json` -> {seat_order: role}; {} without instance or file."""
    data = _instance_json(instance, f"roles.{language}.json")
    rows = data.get("roles") if isinstance(data, dict) else None
    out: dict[int, dict] = {}
    for role in rows if isinstance(rows, list) else []:
        order = role.get("seat_order") if isinstance(role, dict) else None
        if isinstance(order, int) and not isinstance(order, bool) and order >= 1:
            out.setdefault(order, role)
    return out


def load_object_icons(instance: InstanceConfig | None) -> dict:
    """`content/object_icons.json` -> {object: icon id}; {} without instance or file."""
    data = _instance_json(instance, "object_icons.json")
    return data if isinstance(data, dict) else {}


class SeatState:
    """The seats of one table."""

    def __init__(self, *, roles: Mapping[int, dict] = {}, icons: Mapping = {},
                 passive_view: str = COMBINED) -> None:
        self.roles = dict(roles)
        self.icons = dict(icons)
        self.passive_view = passive_view
        self.ring_size = len(self.roles) or DEFAULT_RING
        self.gate = LoginGate()
        self._occupancy: dict[int, MicSlot] = {}
        self._sockets: dict[int, Hashable] = {}      # connected seat -> socket, in login order
        self._login_at: dict[int, float] = {}
        self._ever: set[int] = set()
        self._turn_seat: Optional[int] = None   # the interview block's mic seat, once it named one
        self._shown: dict[Hashable, tuple] = {}      # socket -> (view, person) it last got

    # --- occupancy -------------------------------------------------------------
    def seat_of(self, conn) -> Optional[int]:
        return next((s for s, c in self._sockets.items() if c is conn), None)

    def conn_for_seat(self, seat: int):
        """The connected socket holding `seat`, or None if nobody is."""
        return self._sockets.get(seat)

    def hello(self, conn, seat: int, device: Optional[str], now_ms: float):
        """("granted" | "busy", demoted socket | None). The same device takes its
        seat over from another socket (that one is returned); another device is busy."""
        granted, demoted = self._occupancy.setdefault(seat, MicSlot()).claim(conn, device)
        if not granted:
            return "busy", None
        was_connected = seat in self._sockets
        if demoted is not None:
            self._sockets.pop(seat, None)
            self._shown.pop(demoted, None)
        if not was_connected:
            self._login_at[seat] = now_ms
        self._ever.add(seat)
        self._sockets[seat] = conn
        self.gate.login(seat)
        return "granted", demoted

    def drop(self, conn) -> bool:
        """The socket is gone: free its seat, log it out. False if it held none."""
        self._shown.pop(conn, None)
        freed = False
        for seat, occ in self._occupancy.items():
            if occ.holder is conn:
                occ.release(conn)
                self._sockets.pop(seat, None)
                self.gate.logout(seat)
                self._login_at.pop(seat, None)
                freed = True
        return freed

    def set_mic(self, conn, allowed: bool, busy: bool) -> bool:
        seat = self.seat_of(conn)
        if seat is None:
            return False
        self.gate.set_mic(seat, allowed, busy=busy)
        return True

    # --- panels ----------------------------------------------------------------
    def follow_interview(self, intent_id: str, payload) -> bool:
        """Track the interview block's mic seat: the seat of the person whose turn runs (a
        `turn` intent in a running state; `ready`/`pass_on` still name the last speaker), or the start seat the block announces while it waits for
        the next turn (a `seats` intent). True when the mic seat changed."""
        seat = None
        if intent_id == "turn" and payload.get("state") not in ("ready", "pass_on"):
            person = payload.get("person")
            if isinstance(person, str) and person[:1] == "P" and person[1:].isdigit():
                seat = int(person[1:])
        elif intent_id == "seats":
            seat = payload.get("start_seat")
        if not isinstance(seat, int) or isinstance(seat, bool) or not 1 <= seat <= self.ring_size:
            return False
        changed = seat != self._turn_seat
        self._turn_seat = seat
        return changed

    def leave_interview(self) -> bool:
        """The interview phase is over: forget its mic seat. True when there was one."""
        had, self._turn_seat = self._turn_seat is not None, None
        return had

    def mic_seat(self) -> int:
        """The interview's current mic seat once the block named one; else seat 1 if
        connected, or the next connected seat after it; 1 if nobody."""
        n = self.ring_size
        if self._turn_seat is not None:
            return self._turn_seat
        if n <= 0 or 1 in self._sockets:
            return 1
        skipped = next_connected_seat(1, self._sockets.keys(), n)
        return skipped if skipped is not None else 1

    def panels(self, step: Optional[str]) -> dict:
        """socket -> (view, mic, person) for every connected seat, in login order."""
        n, mic_seat = self.ring_size, self.mic_seat()
        on = sorted(self._sockets)
        check_seat = CHECK_SEAT if CHECK_SEAT in on else (on[len(on) // 2] if on else None)
        out = {}
        for seat, conn in self._sockets.items():
            panel = seat_panel(seat, mic_seat, n, self.passive_view)
            if step == CHECK_STEP and seat == check_seat:
                panel = CHECK_PANEL
            elif step is not None:
                panel = DISCUSSION_PANEL      # the mic opens only through the speak queue
            out[conn] = (panel, "granted" if panel == "mic" else None, None)
        return out

    def changed_panels(self, step: Optional[str]) -> dict:
        """`panels`, only the sockets whose view or person differs from what they last got."""
        out = {}
        for conn, (view, mic, person) in self.panels(step).items():
            if self._shown.get(conn) == (view, person):
                continue
            self._shown[conn] = (view, person)
            out[conn] = (view, mic, person)
        return out

    # --- the seats message -----------------------------------------------------
    def seats_payload(self, *, token: Optional[str], base_url: Optional[str],
                      short_token: Optional[str], step: Optional[str],
                      small_tables: bool) -> dict:
        seats = range(1, self.ring_size + 1)
        objects = [self.roles.get(s, {}).get("object", "") for s in seats]
        icons = [icon_for_object(o, self.icons) or "" for o in objects]
        payload = connected_seats_payload(self._sockets.keys(), self.ring_size, objects, icons)
        payload["token"] = token
        payload["base_url"] = base_url
        payload["short_token"] = short_token
        payload["start_seat"] = self.mic_seat() if step is None else None
        payload["small_tables"] = bool(small_tables)
        payload["names"] = [self.roles.get(s, {}).get("given", "") for s in seats]
        payload["mic"] = [self.gate.status(s) for s in seats]
        payload["login_at"] = [self._login_at.get(s) for s in seats]
        payload["ever_logged_in"] = [s in self._ever for s in seats]
        return payload
