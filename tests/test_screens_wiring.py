# CoThinker — the screens wiring on the consumer's start path (issue #314)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The screens tests build their session through the harness, which calls
`wire_screens` itself -- so they stay green when the real consumer forgets to.
The default template carries no `screens` block, so a real consumer process
cannot show it either. This pins the consumer's own call: it passes the
session's block host and the call lane object to `wire_screens`, and that
call really gives the lane the block's overview and order report.

    python3 -m pytest -q tests/test_screens_wiring.py
"""
from __future__ import annotations

import ast
from pathlib import Path

from gateway.block_host_wiring import build_session_blocks, wire_screens
from tests.screens_harness import TEMPLATE

CONSUMER = Path(__file__).resolve().parents[1] / "gateway" / "consumer.py"


def _calls(name: str) -> list[ast.Call]:
    tree = ast.parse(CONSUMER.read_text(encoding="utf-8"))
    return [n for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name]


def test_the_consumer_wires_the_screens_block_to_the_call_lane():
    calls = _calls("wire_screens")
    assert len(calls) == 1, "gateway/consumer.py must call wire_screens exactly once"
    args = [a.id for a in calls[0].args if isinstance(a, ast.Name)]
    assert args == ["session_blocks", "lanes"]


def test_wire_screens_gives_the_lane_the_overview_and_the_order_report(tmp_path):
    template = tmp_path / "template.toml"
    template.write_text(TEMPLATE, encoding="utf-8")
    session_dir = tmp_path / "s"
    session_dir.mkdir()
    blocks = build_session_blocks(session_dir=session_dir, sink=lambda i: None,
                                  log=lambda *a: None, template_path=template)

    class Lane:
        screen_lines = None
        screen_order_result = None

    lane = Lane()
    wire_screens(blocks, lane)
    assert lane.screen_lines == blocks.get("screens").screen_lines
    assert lane.screen_order_result == blocks.get("screens").take_order_result
