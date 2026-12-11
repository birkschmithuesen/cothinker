# CoThinker — surfaces/inscribe_workshop: the setup actions of a design-gate state
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A state of `states.toml` names its checkpoint, the cue up to which the instance's fixture
scenario plays, who holds the seats, and an ordered `script` of actions. Every action is one
call of an existing `Room` entry point -- no runtime of its own. Unknown keys, actions or values
raise `ValueError`: a skipped action would render a wrong state silently."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

SETUP_KEYS = frozenset({"phase", "seat", "page", "others", "mic", "frames", "script",
                        "scenario_upto", "checkpoint"})
VALUES = {"page": {None, "desk", "god"}, "others": {None, "connected", "desk", "held"},
          "mic": {None, "allow", "pending"}, "frames": {None, "off"}}
SEAT_OPS = {"intro": {"speak": "vorstellen_speak", "done": "vorstellen_done"},
            "speak": {"request": "speak_request", "done": "speak_done"}}
TURN_OPS = ("start", "done")
KINDS = ("intro", "turn", "pick", "say", "speak")
TABLE_SIZE = 5


@dataclass(frozen=True)
class Action:
    kind: str
    value: int | str
    op: str | None = None


def _seat(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= TABLE_SIZE


def check_setup(setup: Mapping, phase_ids: Sequence[str]) -> None:
    unknown = set(setup) - SETUP_KEYS
    if unknown:
        raise ValueError(f"state setup: unknown key(s) {sorted(unknown)}")
    for key, allowed in VALUES.items():
        if setup.get(key) not in allowed:
            raise ValueError(f"state setup: {key} = {setup.get(key)!r} not one of {sorted(map(str, allowed))}")
    ids = list(phase_ids)
    phase = setup.get("phase")
    if phase not in ids:
        raise ValueError(f"state setup: unknown phase {phase!r}")
    upto = setup.get("scenario_upto", phase)
    if upto not in ids or ids.index(upto) > ids.index(phase):
        raise ValueError(f"state setup: scenario_upto {upto!r} is not a cue at or before {phase!r}")
    parse_script(setup.get("script"))


def parse_script(raw: object) -> list[Action]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("script: expected an array of action tables")
    out: list[Action] = []
    for i, entry in enumerate(raw):
        if not isinstance(entry, Mapping):
            raise ValueError(f"script[{i}]: expected a table")
        kinds = [k for k in entry if k != "op"]
        if len(kinds) != 1 or kinds[0] not in KINDS:
            raise ValueError(f"script[{i}]: unknown action {sorted(entry)!r}")
        kind, value, op = kinds[0], entry[kinds[0]], entry.get("op")
        if kind in SEAT_OPS:
            if not _seat(value) or op not in SEAT_OPS[kind]:
                raise ValueError(f"script[{i}]: {kind} needs a seat 1-{TABLE_SIZE} and op in {sorted(SEAT_OPS[kind])}")
        elif op is not None:
            raise ValueError(f"script[{i}]: {kind} takes no op")
        elif kind == "turn" and value not in TURN_OPS:
            raise ValueError(f"script[{i}]: turn must be one of {TURN_OPS}")
        elif kind == "pick" and not (isinstance(value, int) and not isinstance(value, bool) and value >= 1):
            raise ValueError(f"script[{i}]: pick needs an option number from 1")
        elif kind == "say" and not (isinstance(value, str) and value):
            raise ValueError(f"script[{i}]: say needs a fixture key")
        out.append(Action(kind, value, op))
    return out


def run_script(room, nn: str, actions: Sequence[Action], speech=None) -> None:
    from shared.surface import UserAction
    for a in actions:
        if a.kind == "intro":
            room.vorstellen_tap(nn, a.value, SEAT_OPS["intro"][a.op])
        elif a.kind == "speak":
            if room.table(nn).step() != "feedback":
                raise ValueError(f"script: speak tap at step {room.table(nn).step()!r}; "
                                 "the room speak queue takes taps only in the feedback step")
            room.speak_tap(nn, a.value, SEAT_OPS["speak"][a.op])
        elif a.kind == "turn":
            room.act_table(nn, UserAction("turn:control", "tap", "operator", {"op": a.value},
                                          room.clock()))
        elif a.kind == "pick":
            shown = room.table(nn).runtime.get("interview-round")._turns.flow.round.payload()
            options = shown["options"]
            if a.value > len(options):
                raise ValueError(f"script: pick {a.value} but the round shows {len(options)} options")
            room.act_table(nn, UserAction("questions:round", "tap", "operator",
                                          {"op": "pick", "question_id": shown["question_id"],
                                           "option_id": options[a.value - 1]["id"]}, room.clock()))
        elif a.kind == "say":
            if speech is None:
                raise ValueError(f"script: say {a.value!r} needs the instance's speech fixture "
                                 "(fixtures/workshop-speech.json)")
            speech.play(room, a.value)
