#!/usr/bin/env python3
# CoThinker — the meeting's main turn over the Agent API
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software under the GNU Affero General Public
# License, version 3. It comes WITHOUT ANY WARRANTY. See LICENSE.
"""`--worker-command` for `COTHINKER_AGENT=api`: the worker line protocol
of `gateway/worker.py` (`WorkerClient`) on stdin/stdout, every turn sent
through the Agent API (`AgentPort`, ADR 0005) instead of an in-process
agent import.

    in    {"type":"turn","id":"t17","prompt":"..."}
    out   {"type":"ready","session_id":"..."}
    out   {"type":"result","id":"t17","ok":true,"failed":false,
           "partial":false,"final":"...","usage":{...},"error":null}
    out   {"type":"log","level":"error","text":"..."}

The turn itself is `gateway/agent_lane.py`'s `SeamRunner` over
`shared.agent.HermesApiAgentPort` -- the same path the coach lane already
uses with `COTHINKER_AGENT=api`, so the timeout wording, the failure
handling and the session reuse are not a second copy. Unlike a lane, the
main turn keeps ONE agent session for the whole meeting (the serial worker
does not run with `--no-history` either); a failed or timed-out turn drops
it and the next turn opens a fresh one.

Configuration is the agent seam's own (`gateway/consumer.py`
`agent_seam()`): `COTHINKER_AGENT_URL`, and the key in the variable named
by `COTHINKER_AGENT_KEY_ENV` (default `API_SERVER_KEY`). Missing either is
one `log` line naming the variables -- never a value -- and exit code 2.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Callable, Mapping, TextIO

_HERE = Path(__file__).resolve().parent
for _p in (str(_HERE), str(_HERE.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from agent_lane import SeamRunner  # noqa: E402
from lanes import Job  # noqa: E402

# One session for the whole meeting; SeamRunner still drops it after a
# failure or a timeout.
MAIN_TURNS_PER_SESSION = 1_000_000
TURN_TIMEOUT_S = 900.0


def _port(url: str, key: str):
    from shared.agent import HermesApiAgentPort
    return HermesApiAgentPort(url, key, timeout_s=TURN_TIMEOUT_S)


def main(argv: list[str] | None = None, *, environ: Mapping[str, str] | None = None,
         stdin: TextIO | None = None, stdout: TextIO | None = None,
         port_factory: Callable[[str, str], object] = _port) -> int:
    environ = os.environ if environ is None else environ
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    ap = argparse.ArgumentParser(prog="gateway/api_worker.py")
    ap.add_argument("--session-id", required=True)
    a, _ignored = ap.parse_known_args(argv)

    def send(obj: dict) -> None:
        stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        stdout.flush()

    url = (environ.get("COTHINKER_AGENT_URL") or "").strip()
    key_env = (environ.get("COTHINKER_AGENT_KEY_ENV") or "").strip() or "API_SERVER_KEY"
    key = (environ.get(key_env) or "").strip()
    if not url or not key:
        send({"type": "log", "level": "error",
              "text": f"COTHINKER_AGENT=api needs COTHINKER_AGENT_URL and the key in ${key_env}"})
        return 2

    runner = SeamRunner(port_factory(url, key), context_id=a.session_id,
                        turns_per_session=MAIN_TURNS_PER_SESSION,
                        log=lambda *parts: send({"type": "log", "level": "info",
                                                 "text": " ".join(map(str, parts))}))
    send({"type": "ready", "session_id": a.session_id})
    for raw in stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(msg, dict) or msg.get("type") != "turn":
            continue
        result = runner.run(Job(id=str(msg.get("id")), prompt=str(msg.get("prompt") or ""),
                                timeout=TURN_TIMEOUT_S))
        send({"type": "result", "id": msg.get("id"), "ok": bool(result["ok"]),
              "failed": not result["ok"], "partial": False, "final": result["final"],
              "usage": result.get("usage") or {}, "error": result.get("error") or None})
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdin, sys.stdout):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    sys.exit(main())
