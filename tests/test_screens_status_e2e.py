# CoThinker — demo.sh status sees a screen registered through the real block host
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #422: the writer (the screens block, run by `build_session_blocks`
with its real session-scoped state root) and the reader
(`demo/screens_status.py`) must agree on where `connected.json` lives.

    python3 -m pytest -q tests/test_screens_status_e2e.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tests.screens_harness import Session

REPO = Path(__file__).resolve().parent.parent


def test_demo_status_lists_a_screen_registered_through_the_block_host(tmp_path):
    session = Session(tmp_path)
    session.register(session.app(), "1")        # screens:register -> block host
    pointer = tmp_path / "session-pointer"
    pointer.write_text(str(session.session_dir), encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(REPO / "demo" / "screens_status.py"), str(pointer)],
        capture_output=True, text=True, check=True).stdout.strip()
    assert out == "screens: 1 (1920x1080 landscape)"
