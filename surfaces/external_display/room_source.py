# CoThinker — surfaces/external_display: intents from a running workshop room
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The room runtime's board holds the room-level intents (`phase:bar`, `queue:room`, timers).
What the floor and the wall also draw per table (who sits where, which step the table is in)
lives in the room's tables, not on the board. `room_intents(room)` reads it from a running
`surfaces.inscribe_workshop.room.Room` (duck-typed, nothing imported from there) and adds
it as the intents render.py reads: `seats:<nn>` and `table:<nn>`. The table payload carries
the step flags, the role finding state, who is logged in with which role (`roles`) and each
seat's microphone state (`login`).

`terms:<nn>` comes from the table's own board: the confirmed words of its capture-terms block
(`words-confirmed`: word, persons, mentions), else the terms the wall-themes round ran on
(`graph:wall-themes` `input_ids`). Without either the wall has no term and so no theme (a
theme keeps only members that hold a wall slot).

Not produced, because the room does not expose it: the explicit `released` flag (the feedback
step stands for it). The speaking seat comes from the table's own `turn` intent.

Three table block intents the wall draws are forwarded under table-scoped ids (`forward`):
`graph:wall-themes` as `themes:<nn>`, `poster:<nn>` as is, `feedback-round:status` as
`feedback:<nn>`.

Use it as the board source: `ExternalDisplay(lambda: room_intents(room), layout)`.

A display fed this way must not also be registered in `room.room_runtime.surfaces`. Reading
the room's tables takes the display's lock and then the runtime's, while
`SessionRuntime.render()` takes the runtime's lock and then each registered surface's; with
both, the lock order inverts and the two can deadlock."""
from __future__ import annotations

import contextlib
import dataclasses
from typing import Callable

from shared.surface import ViewIntent

# The `turn` intent's `state` values that mean a seat is held. Mirrors
# `blocks.interview_round.turns.TURN_ACTIVE_STATES` (a surface must not import a block);
# tests/test_external_display_turn_states_sync.py pins the two equal.
TURN_ACTIVE_STATES = frozenset({"listening", "detected", "not_recognised", "answering"})

SORT_STEPS = ("sort", "prologue", "feedback")
PROLOGUE_STEPS = ("prologue", "feedback")

# A table block's intent id -> its id on the wall board (`{nn}` is the table).
FORWARD = {"graph:wall-themes": "themes:{nn}", "feedback-round:status": "feedback:{nn}"}


def forward(nn: str, intent: ViewIntent) -> ViewIntent | None:
    """Table `nn`'s own intent as the wall reads it, or None for one the wall does not draw."""
    if intent.audience != "room":
        return None
    if intent.id == f"poster:{nn}":
        return intent
    target = FORWARD.get(intent.id)
    return dataclasses.replace(intent, id=target.format(nn=nn)) if target else None


def _intent(intent_id: str, payload: dict) -> ViewIntent:
    return ViewIntent(id=intent_id, block="external-display", kind="status", audience="room",
                      payload=payload)


def table_terms(board: list[ViewIntent]) -> list[dict]:
    """The `terms:<nn>` entries of one table's board; [] when it holds no terms."""
    for intent in board:
        p = intent.payload if isinstance(intent.payload, dict) else {}
        if intent.id == "words-confirmed" and isinstance(p.get("confirmed"), list):
            out = [{"term": w["word"], "persons": [x for x in w.get("persons") or []
                                                   if isinstance(x, str)],
                    "mentions": w["mentions"] if isinstance(w.get("mentions"), int) else 1}
                   for w in p["confirmed"] if isinstance(w, dict) and isinstance(w.get("word"), str)
                   and w["word"].strip()]
            if out:
                return out
    for intent in board:
        p = intent.payload if isinstance(intent.payload, dict) else {}
        if intent.id == "graph:wall-themes" and isinstance(p.get("input_ids"), list):
            return [{"term": w, "persons": [], "mentions": 1} for w in p["input_ids"]
                    if isinstance(w, str) and w.strip()]
    return []


def table_speaker(board: list[ViewIntent]) -> str | None:
    """The seat placeholder whose turn runs at this table (the interview block's `turn`
    intent), None between turns."""
    for intent in board:
        p = intent.payload if isinstance(intent.payload, dict) else {}
        if intent.id == "turn" and intent.audience == "room" \
                and p.get("state") in TURN_ACTIVE_STATES and isinstance(p.get("person"), str):
            return p["person"]
    return None


def table_state(step, past_role_finding: bool, logged_in: bool,
                roles: dict | None = None, login: dict | None = None,
                speaking: str | None = None) -> dict:
    """The `table:<nn>` payload a table's wire step stands for."""
    state: dict = {"sort": step in SORT_STEPS, "prologue": step in PROLOGUE_STEPS,
                   "feedback": step == "feedback", "logged_in": logged_in}
    if roles:
        state["roles"] = roles
    if login:
        state["login"] = login
    if speaking:
        state["speaking"] = speaking
    if step == "role_finding" or past_role_finding:
        state["role_finding"] = {"active": step == "role_finding", "introduce": False}
    return state


def room_intents(room, log: Callable[[str], None] = lambda line: None) -> list[ViewIntent]:
    runtime = room.room_runtime
    with getattr(runtime, "_lock", None) or contextlib.nullcontext():
        intents = list(runtime.intents.current())   # prunes expired ones: the runtime's lock
    for nn, table in sorted(room.tables.items()):
        lock = getattr(table, "_lock", None) or contextlib.nullcontext()
        try:
            with lock:
                step = table.wire.step
                seats = table.seats.seats_payload(
                    token=room.token_for(nn), base_url=room.base_url,
                    short_token=room.short_token(nn), step=step,
                    small_tables=room.small_tables)
                past = table.wire.past_role_finding
                shorts = [str(table.seats.roles.get(n, {}).get("short") or "")
                          for n in range(1, len(seats.get("mic") or []) + 1)]
        except Exception as e:  # noqa: BLE001 -- one broken table never blanks the wall
            log(f"external display: table {nn} skipped: {type(e).__name__}")
            continue
        connected = seats.get("connected")
        connected = connected if isinstance(connected, list) else []
        roles = {f"P{n}": shorts[n - 1] for n in connected
                 if isinstance(n, int) and 1 <= n <= len(shorts) and shorts[n - 1]}
        login = {"roles": shorts, "mic": list(seats.get("mic") or [])} if any(shorts) else None
        try:
            runtime = getattr(table, "runtime", None)    # a table without one has no board
            with getattr(runtime, "_lock", None) or contextlib.nullcontext():
                board = list(runtime.intents.current()) if runtime is not None else []
        except Exception as e:  # noqa: BLE001 -- one broken table never blanks the wall
            log(f"external display: table {nn} board skipped: {type(e).__name__}")
            board = []
        intents.append(_intent(f"seats:{nn}", seats))
        intents.append(_intent(f"table:{nn}", table_state(
            step, past, bool(connected), roles, login, speaking=table_speaker(board))))
        intents.extend(f for f in (forward(nn, i) for i in board) if f is not None)
        terms = table_terms(board)
        if terms:
            intents.append(ViewIntent(id=f"terms:{nn}", block="external-display", kind="artefact",
                                      audience="room", payload={"terms": terms}))
    return intents
