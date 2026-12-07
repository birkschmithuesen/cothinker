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

# What the invented tables show at each cue of the workshop: connected, role finding
# (None | "active" | "done"), the sort and prologue steps, the feedback step, terms.
CUE_PLAN = {
    "0": dict(connected=False),
    "0b": dict(connected=True),
    "1": dict(connected=True, roles="active"),
    "1b": dict(connected=True, roles="done"),
    "2": dict(connected=True, roles="done", sort=True),
    "3": dict(connected=True, roles="done", sort=True, terms=True),
    "4": dict(connected=True, roles="done", sort=True, terms=True, speaking=True),
    "5": dict(connected=True, roles="done", sort=True, terms=True),
    "6": dict(connected=True, roles="done", sort=True, terms=True),
    "7": dict(connected=True, roles="done", sort=True, terms=True, prologue=True),
    "8": dict(connected=True, roles="done", sort=True, terms=True, prologue=True, feedback=True),
    "9": dict(connected=True, roles="done", sort=True, terms=True, prologue=True, feedback=True),
}
VIEWS = ("graph", "timer")


def _read_states() -> dict:
    return tomllib.loads(STATES.read_text(encoding="utf-8"))


def servable_states() -> set[str]:
    """The states of `states.toml` this launcher can set up."""
    setup = _read_states().get("setup", {})
    return {name for name, row in setup.items()
            if row.get("view") in VIEWS or row.get("cue") in CUE_PLAN}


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
            "mic": ["allowed" if n % 2 == 0 else "blocked" for n in range(count)]}))
        if plan.get("terms"):
            out.append(_status(f"terms:{nn}", {"terms": [
                {"term": term, "persons": [f"P{1 + n % count}"], "mentions": 1 + n}
                for n, term in enumerate(TERMS[nn])]}, kind="artefact"))
        finding = None
        if plan.get("roles") == "active":
            finding = {"active": True, "introduce": False}
        elif plan.get("roles") == "done":
            finding = {"active": False, "introduce": False}
        out.append(_status(f"table:{nn}", {
            "roles": {f"P{n + 1}": r for n, r in enumerate(roles)},
            "login": {"roles": roles, "mic": ["allowed"] * len(roles)} if roles else {},
            "speaking": "P1" if plan.get("speaking") and nn == "01" else None,
            "sort": bool(plan.get("sort")), "prologue": bool(plan.get("prologue")),
            "released": bool(plan.get("feedback")), "feedback": bool(plan.get("feedback")),
            "role_finding": finding, "logged_in": True}))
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
    shown = display_mod.attach(runtime, instance,
                               poster_source=scen.poster_bytes if scen is not None else None)
    carrier = next(iter(blocks.values()))
    if meeting:
        for intent in projection_intents(time.time()):
            carrier.ctx.emit(intent)
    else:
        ids = [p.id for p in template.phases]
        for step in ids[1:ids.index(setup["cue"]) + 1]:
            runtime.advance(step, "setup")
        for intent in table_intents(CUE_PLAN[setup["cue"]]):
            carrier.ctx.emit(intent)
        if scen is not None:
            for nn, intents in scen.table_intents(ids, setup["cue"]).items():
                for intent in intents:
                    forwarded = room_source.forward(nn, intent)
                    if forwarded is not None:
                        carrier.ctx.emit(forwarded)
        if setup["cue"] != ids[0]:
            shown.start()
    runtime.render()
    return runtime, shown


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python3 -m surfaces.external_display", description=__doc__)
    p.add_argument("--state", required=True, metavar="<state>",
                   help="a state of states.toml (wall-0 ... floor-9, wall-graph, wall-timer)")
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
