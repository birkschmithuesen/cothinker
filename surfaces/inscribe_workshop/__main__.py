# CoThinker — surfaces/inscribe_workshop: launcher
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`python3 -m surfaces.inscribe_workshop --run DIR [--instance DIR] [--tables 01-10]`

Serves the phone page and one socket per table. `--print-urls BASE` prints the
seat-card links and exits. `--state phone-<id>`, `desk-<id>` or `god-<id>` (a state
of `states.toml`) advances a fresh run to that state's cue and prints the seat, desk
or overview desk URL of the first configured table, for the design gate. Exit 2 with a message on bad input."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib
from pathlib import Path

from shared import instance as instance_mod
from shared.templates import TemplateError, load_template
from surfaces.inscribe_workshop.app import MAX_FRAME, PING_TIMEOUT_S, create_app
from surfaces.inscribe_workshop.links import (SECRET_ENV, parse_table_languages, parse_tables,
                                              seat_url, table_token)
from surfaces.inscribe_workshop.room import TABLE_SIZE, Room
from surfaces.inscribe_workshop.strings import SUPPORTED

REPO = Path(__file__).resolve().parents[2]
STATES = Path(__file__).resolve().parent / "states.toml"
TEMPLATE_NAME = "inscribe"
TEMPLATE_FORMAT = "workshop"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python3 -m surfaces.inscribe_workshop", description=__doc__)
    p.add_argument("--instance", type=Path, help="instance directory (else COTHINKER_INSTANCE_DIR)")
    p.add_argument("--run", type=Path, help="run directory (required unless --print-urls)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8770)
    p.add_argument("--tables", default="01-10")
    p.add_argument("--language", default="en")
    p.add_argument("--table-language", default="", metavar="NN=code,...")
    p.add_argument("--base-url", default=None, help="public base URL (short links need it)")
    p.add_argument("--token", default=None, help="one literal token for every table")
    p.add_argument("--print-urls", default=None, metavar="BASE", help="print seat links and exit")
    p.add_argument("--state", default=None, metavar="phone-<id>",
                   help="advance a fresh run to this design-gate state and print the seat URL "
                        "of the first configured table")
    return p


def _fail(msg: str) -> int:
    print(f"inscribe_workshop: {msg}", file=sys.stderr)
    return 2


def _seat_others(room, nn: str, own_seat: int, phones: bool = True) -> None:
    """Log every seat but `own_seat` in with its microphone allowed (in-process phones that
    only listen; none when `phones` is false -- the desk page's own seat frames are the
    seats), and tell the interview round that all five seats are present -- the table as a
    seated room has it; `own_seat` is the page the driver opens itself."""
    from surfaces.inscribe_workshop.room import TABLE_SIZE, Connection
    from shared.surface import UserAction
    table = room.table(nn)
    for seat in range(1, TABLE_SIZE + 1):
        if phones and seat != own_seat:
            conn = Connection(lambda line: True)
            table.connect(conn)
            table.on_text(conn, json.dumps({"type": "hello", "seat": seat,
                                            "device": f"design-gate-seat-{seat}"}))
            table.on_text(conn, json.dumps({"type": "mic_permission", "allowed": True}))
        room.act_table(nn, UserAction("seat:presence", "tap", "operator",
                                      {"seat": seat, "connected": True}, room.clock()))


def setup_state(room, template, setup: dict, tables, base: str, attach=None) -> str:
    """Advance a fresh room to `setup`'s cue, play the instance's fixture scenario up to it
    (when the instance ships one), and return the URL of the state's page. `others = "connected"`
    seats the rest of the table with in-process phones, `"desk"` leaves the seats to the desk
    page's own frames; either way the table is present and the driver then calls `attach(url)`: the driver's own phone joins while
    the room is still at its first cue, as a real one does at login -- the role cards and
    the interview turn go only to phones connected when they are sent, and are not sent
    again to one that connects later. `turn = "start"` starts the interview's first turn, `"answer"` also has the asker pick
    the first question card."""
    from shared.surface import UserAction
    from surfaces.external_display import scenario as scenario_mod
    from surfaces.inscribe_workshop import scenario_play
    nn = tables[0]
    page = setup.get("page")
    if page == "desk":
        url = f"{base}/table/{nn}/desk?t={room.token_for(nn)}"
    elif page == "god":
        fragment = "&".join(f"{n}={room.token_for(n)}" for n in tables)
        url = f"{base}/desk?t={room.token_for(nn)}#{fragment}"
    else:
        url = seat_url(base, nn, room.token_for(nn), setup["seat"])
    if setup.get("others") in ("connected", "desk"):
        _seat_others(room, nn, setup["seat"], phones=setup["others"] == "connected")
        if attach is not None:
            attach(url)
    ids = [p.id for p in template.phases]
    for step in ids[1:ids.index(setup["phase"]) + 1]:
        room.advance(step, "setup")
    scen = scenario_mod.load(room.instance)
    if scen is not None:
        scenario_play.play(room, scen, setup["phase"])
    if setup.get("turn") in ("start", "answer"):
        room.act_table(nn, UserAction("turn:control", "tap", "operator", {"op": "start"},
                                      room.clock()))
    if setup.get("turn") == "answer":
        # the asker picks the first card of the round just opened: the interviewee answers
        shown = room.table(nn).runtime.get("interview-round")._turns.flow.round.payload()
        room.act_table(nn, UserAction("questions:round", "tap", "operator",
                                      {"op": "pick", "question_id": shown["question_id"],
                                       "option_id": shown["options"][0]["id"]}, room.clock()))
    return url


def main(argv: list[str] | None = None) -> int:
    a = _parser().parse_args(argv)
    try:
        tables = parse_tables(a.tables)
        table_languages = parse_table_languages(a.table_language, tables) if a.table_language else {}
    except ValueError as e:
        return _fail(str(e))
    if a.language not in SUPPORTED:
        return _fail(f"unsupported --language {a.language!r}; use one of {', '.join(SUPPORTED)}")
    secret = (os.environ.get(SECRET_ENV) or "").strip() or None
    if not (a.token or secret):
        return _fail(f"no token: set {SECRET_ENV} in the environment or pass --token")
    if a.print_urls:
        base = a.print_urls.rstrip("/")
        for nn in tables:
            tok = a.token or table_token(secret, nn)
            print(f"table={nn} {base}/table/{nn}/?t={tok}")
            for seat in range(1, TABLE_SIZE + 1):
                print(f"table={nn} seat={seat} {seat_url(base, nn, tok, seat)}")
        return 0
    if a.run is None:
        return _fail("--run is required")
    setup = None
    if a.state is not None:
        setup = tomllib.loads(STATES.read_text(encoding="utf-8")).get("setup", {}).get(a.state)
        if setup is None:
            return _fail(f"unknown --state {a.state!r}")
    try:
        inst = instance_mod.load(a.instance)
    except instance_mod.InstanceError as e:
        return _fail(str(e))
    if (inst.template_name(), inst.template_format()) != (TEMPLATE_NAME, TEMPLATE_FORMAT):
        return _fail(f"the instance's template is {inst.template_name()}/{inst.template_format()}; "
                     f"this surface serves {TEMPLATE_NAME}/{TEMPLATE_FORMAT}")
    try:
        template = load_template(REPO / "templates" / TEMPLATE_NAME / "template.toml",
                                 TEMPLATE_FORMAT)
    except TemplateError as e:
        return _fail(str(e))
    a.run.mkdir(parents=True, exist_ok=True)
    room = Room(template=template, run_dir=a.run, tables=tables, instance=inst,
                language=a.language, table_languages=table_languages, secret=secret,
                token=a.token, base_url=a.base_url)
    room.start()
    if setup is not None:
        ids = [p.id for p in template.phases]
        if room.current_phase() != ids[0]:
            room.stop()
            return _fail(f"--state needs a fresh run; this one is already at phase "
                         f"{room.current_phase()}")
        base = a.base_url or f"http://{a.host}:{a.port}"
        print(f"state={a.state} {setup_state(room, template, setup, tables, base)}", flush=True)
    import uvicorn
    try:
        uvicorn.run(create_app(room), host=a.host, port=a.port,
                    ws_ping_timeout=PING_TIMEOUT_S, ws_max_size=MAX_FRAME)
    finally:
        room.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
