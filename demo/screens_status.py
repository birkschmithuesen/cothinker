#!/usr/bin/env python3
# CoThinker — demo/screens_status.py: the connected screens, for demo.sh status
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Prints one `screens: ...` line from the screens block's `connected.json`
in the live session folder (ADR 0037 rule 4). The session folder comes from
the pointer file the consumer writes; a report older than `ttl_s` is gone.

    screens_status.py SESSION_POINTER_FILE
"""
import json
import sys
import time
from pathlib import Path


def line(pointer: Path, now: float) -> str:
    try:
        session = Path(pointer.read_text().strip())
        data = json.loads((session / "screens" / "connected.json").read_text())
        ttl = float(data["ttl_s"])
        live = [s for s in data["screens"] if now - float(s["last_seen"]) <= ttl]
    except (OSError, ValueError, KeyError, TypeError):
        live = []
    if not live:
        return "screens: none connected"
    return "screens: " + ", ".join(
        f"{s['name']} ({s['width']}x{s['height']} {s['orientation']})" for s in live)


if __name__ == "__main__":
    print(line(Path(sys.argv[1]), time.time()))
