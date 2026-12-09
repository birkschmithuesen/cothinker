# CoThinker — surfaces/external_display: launcher
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`python3 -m surfaces.external_display --state <state> [--port N] [--instance DIR]`

Serves the wall, floor and room pages with invented content, for the design gate: a runtime
on the workshop template (or, for the projection states, on the meeting template) is advanced
to the state's cue, an `ExternalDisplay` is attached and the pages are served. Three invented
tables (Ada, Ben, Cleo, made-up terms) stand in for the room. Prints
`state=<state> <url>` and serves until stopped. `--instance DIR` (or the instance environment
variable) gives the layout, words and icons of an instance; without one the generic room is used.
The instance's fixture scenario (`fixtures/one-day.json`), when present, adds its block intents
up to the state's cue, forwarded as the room does (`room_source.forward`).
Exit 2 with a message on bad input."""
from __future__ import annotations

import argparse
import dataclasses
import os
import shutil
import sys
import tempfile
import time
import tomllib
from pathlib import Path

from shared import instance as instance_mod
from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.surface import ViewIntent
from shared.templates import load_template
from surfaces.external_display import display as display_mod
from surfaces.external_display import room_source, scenario as scenario_mod
from surfaces.external_display.app import create_app

REPO = Path(__file__).resolve().parents[2]
STATES = Path(__file__).resolve().parent / "states.toml"
WORKSHOP = REPO / "templates" / "inscribe" / "template.toml"
MEETING = REPO / "templates" / "reflect" / "template.toml"
TOKEN = "example-display-token"
SURFACE = display_mod.NAME

PEOPLE = {"01": ["Ada", "Ben", "Cleo"], "02": ["Ben", "Cleo"], "03": ["Cleo"]}
SHORTS = ["Keeper", "Technician", "Scout"]
TERMS = {"01": ["lantern", "river", "bridge", "garden"], "02": ["harbour", "lantern", "map"],
         "03": ["spare", "compass"]}

# The reference run's checkpoints in run order: a cue, or a cue's sub-state.
CHECKPOINTS = ("0", "0b-open", "0b-login", "0b", "1", "1b", "1b-speak-P1", "1b-speak-P2",
               "1b-speak-P3", "1b-speak-P4", "1b-speak-P5", "2", "3", "3-ask", "3-picked",
               "3-answer", "3-listen", "3-terms", "4", "5", "5-nach-12", "6", "6-fertig", "7",
               "8", "8-queue", "8-graph", "9")

# What the invented tables show at each checkpoint: (cue, plan). Plan keys: connected; roles
# (active | introduce | done); mic (allowed | blocked); speaking (None | "all" | {table: person});
# terms (None = all of the table's words, 0 = none, k = the first k); sort, prologue, feedback;
# posters and keywords (default True: forward the fixture's poster:* / feedback:*); queue (a
# queue:room intent); elapsed_s (the display clock runs this far ahead after the first draw).
_IN = dict(connected=True, roles="done")
CHECKPOINT_PLAN = {
    "0": ("0", dict(connected=False)),
    "0b-open": ("0b", dict(connected=False)),
    "0b-login": ("0b", dict(connected=True, mic="blocked")),
    "0b": ("0b", dict(connected=True)),
    "1": ("1", dict(connected=True, roles="active")),
    "1b": ("1b", dict(connected=True, roles="introduce")),
    **{f"1b-speak-P{n}": ("1b", dict(connected=True, roles="introduce", speaking={"01": f"P{n}"}))
       for n in range(1, 6)},
    "2": ("2", dict(_IN, terms=0)),
    "3": ("3", dict(_IN, speaking="all", terms=0)),
    "3-ask": ("3", dict(_IN, speaking="all", terms=1)),
    "3-picked": ("3", dict(_IN, speaking="all", terms=1)),
    "3-answer": ("3", dict(_IN, speaking="all", terms=2)),
    "3-listen": ("3", dict(_IN, speaking="all", terms=3)),
    "3-terms": ("3", dict(_IN, speaking="all")),
    "4": ("4", dict(_IN, speaking="all")),
    "5": ("5", dict(_IN, sort=True)),
    "5-nach-12": ("5", dict(_IN, sort=True, elapsed_s=720)),
    "6": ("6", dict(_IN, sort=True, posters=False)),
    "6-fertig": ("6", dict(_IN, sort=True)),
    "7": ("7", dict(_IN, sort=True, prologue=True)),
    "8": ("8", dict(_IN, sort=True, prologue=True, feedback=True, keywords=False)),
    "8-queue": ("8", dict(_IN, sort=True, prologue=True, feedback=True, keywords=False, queue=True)),
    "8-graph": ("8", dict(_IN, sort=True, prologue=True, feedback=True, queue=True)),
    "9": ("9", dict(_IN, sort=True, prologue=True, feedback=True, queue=True)),
}
PAGES = ("wall", "floor", "room")
VIEWS = ("graph", "timer")


def _read_states() -> dict:
    return tomllib.loads(STATES.read_text(encoding="utf-8"))


def servable_states() -> set[str]:
    """The states of `states.toml` this launcher can set up."""
    setup = _read_states().get("setup", {})
    return {name for name, row in setup.items()
            if row.get("view") in VIEWS or row.get("checkpoint") in CHECKPOINT_PLAN}


def _status(intent_id: str, payload: dict, kind: str = "status") -> ViewIntent:
    return ViewIntent(id=intent_id, block="demo", kind=kind, audience="room", payload=payload)


def table_intents(plan: dict) -> list[ViewIntent]:
    """The per-table intents the room would put on the board, for one cue's plan."""
    if not plan.get("connected"):
        return []
    out = []
    for nn, names in PEOPLE.items():
        count = len(names)
        roles = SHORTS[:count] if plan.get("roles") else []
        out.append(_status(f"seats:{nn}", {
            "connected": list(range(1, count + 1)), "icons": [""] * count,
            "login_at": [1000 * (n + 1) for n in range(count)], "names": names,
            "mic": ["blocked" if plan.get("mic") == "blocked" or n % 2 else "allowed"
                    for n in range(count)]}))
        k = plan.get("terms")
        if k != 0:
            out.append(_status(f"terms:{nn}", {"terms": [
                {"term": term, "persons": [f"P{1 + n % count}"], "mentions": 1 + n}
                for n, term in enumerate(TERMS[nn][:k])]}, kind="artefact"))
        finding = {"active": {"active": True, "introduce": False},
                   "introduce": {"active": False, "introduce": True},
                   "done": {"active": False, "introduce": False}}.get(plan.get("roles"))
        speaking = plan.get("speaking")
        speaker = "P1" if speaking == "all" else (speaking or {}).get(nn)
        out.append(_status(f"table:{nn}", {
            "roles": {f"P{n + 1}": r for n, r in enumerate(roles)},
            "login": {"roles": roles, "mic": ["allowed"] * len(roles)} if roles else {},
            "speaking": speaker,
            "sort": bool(plan.get("sort")), "prologue": bool(plan.get("prologue")),
            "released": bool(plan.get("feedback")), "feedback": bool(plan.get("feedback")),
            "role_finding": finding, "logged_in": True}))
    if plan.get("queue"):
        out.append(_status("queue:room", {"speaking": {"pid": "01:P1", "name": "Ada"},
                                          "waiting": [{"pid": "02:P2", "name": "Cleo"}]}, kind="queue"))
    return out


def projection_intents(now: float) -> list[ViewIntent]:
    return [
        _status("agenda:current", {
            "current": 1, "current_text": "Budget", "next": 2, "next_text": "Hiring", "total": 2,
            "item_started_at": now - 90.0, "item_budget_s": 600.0, "meeting_deadline": None,
            "anchor_at": now - 90.0}, kind="timer"),
        _status("graph:session", {
            "nodes": [{"id": "n1", "label": "Budget"}, {"id": "n2", "label": "Hiring"},
                      {"id": "n3", "label": "Office"}],
            "edges": [{"from": "n1", "to": "n2"}, {"from": "n2", "to": "n3"}]}, kind="graph"),
    ]


class _Demo:
    """A block that only carries the invented intents into the runtime."""
    api_version = 1

    def __init__(self, block_id: str) -> None:
        self.id = block_id
        self.ctx = None

    def start(self, ctx, config) -> None:
        self.ctx = ctx

    def on_event(self, ev):
        return ()

    def stop(self) -> None:
        pass


def build(state: str, instance, session_dir: Path):
    """A started runtime and its attached display, set up to show `state`. The runtime keeps
    its session files in `session_dir`, which the caller owns and removes."""
    setup = _read_states().get("setup", {}).get(state)
    if setup is None or state not in servable_states():
        raise KeyError(state)
    meeting = setup.get("view") in VIEWS
    template = load_template(MEETING if meeting else WORKSHOP, None if meeting else "workshop")
    template = dataclasses.replace(
        template, optional_surfaces=tuple(template.optional_surfaces) + (SURFACE,))
    blocks: dict[str, _Demo] = {}

    def load(block_id: str) -> _Demo:
        return blocks.setdefault(block_id, _Demo(block_id))

    runtime = SessionRuntime(RuntimeConfig(template=template, session_dir=session_dir,
                                           instance=instance, language="en",
                                           log=lambda line: None), load=load)
    runtime.start()
    scen = None if meeting else scenario_mod.load(instance)
    offset = [0.0]
    shown = display_mod.attach(runtime, instance, clock=lambda: time.time() + offset[0],
                               poster_source=scen.poster_bytes if scen is not None else None)
    carrier = next(iter(blocks.values()))
    if meeting:
        for intent in projection_intents(time.time()):
            carrier.ctx.emit(intent)
    else:
        ids = [p.id for p in template.phases]
        cue, plan = CHECKPOINT_PLAN[setup["checkpoint"]]
        for step in ids[1:ids.index(cue) + 1]:
            runtime.advance(step, "setup")
        for intent in table_intents(plan):
            carrier.ctx.emit(intent)
        dropped = (("poster:",) if plan.get("posters") is False else ()) + \
                  (("feedback:",) if plan.get("keywords") is False else ())
        if scen is not None:
            for nn, intents in scen.table_intents(ids, cue).items():
                for intent in intents:
                    forwarded = room_source.forward(nn, intent)
                    if forwarded is not None and not forwarded.id.startswith(dropped):
                        carrier.ctx.emit(forwarded)
        if cue != ids[0]:
            shown.start()
    runtime.render()
    if not meeting and plan.get("elapsed_s"):
        shown.wall_state()                      # the timer's t0 is taken now ...
        offset[0] = float(plan["elapsed_s"])    # ... and the page sees the room this much later
    return runtime, shown


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python3 -m surfaces.external_display", description=__doc__)
    p.add_argument("--state", required=True, metavar="<state>",
                   help="a state of states.toml (<wall|floor|room>-<checkpoint>, wall-graph, wall-timer)")
    p.add_argument("--instance", type=Path, help="instance directory (else the environment's)")
    p.add_argument("--icons", type=Path,
                   help="directory of object icons (<name>.svg; else the instance's "
                        "external-display/icons)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8780)
    return p


def _fail(msg: str) -> int:
    print(f"external_display: {msg}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    a = _parser().parse_args(argv)
    if a.state not in servable_states():
        return _fail(f"unknown --state {a.state!r}")
    instance = None
    if a.instance is not None or os.environ.get(instance_mod.ENV_DIR):
        try:
            instance = instance_mod.load(a.instance)
        except instance_mod.InstanceError as e:
            return _fail(str(e))
    session_dir = Path(tempfile.mkdtemp(prefix="external-display-"))
    try:
        return _serve(a, instance, session_dir)
    finally:
        shutil.rmtree(session_dir, ignore_errors=True)


def _serve(a, instance, session_dir: Path) -> int:
    runtime, shown = build(a.state, instance, session_dir)
    row = _read_states()["setup"][a.state]
    page, view = row["page"], row.get("view")
    query = f"?t={TOKEN}" + (f"&view={view}" if view else "")
    icons = a.icons
    if icons is None and instance is not None:
        icons = instance.root / "content" / "external-display" / "icons"
    print(f"state={a.state} http://{a.host}:{a.port}/{page}{query}", flush=True)
    import uvicorn
    try:
        uvicorn.run(create_app(shown, token=TOKEN, instance=instance, icons_dir=icons), host=a.host, port=a.port)
    finally:
        runtime.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
