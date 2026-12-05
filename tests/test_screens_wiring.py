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


def _is_lanes_is_not_none(test: ast.expr) -> bool:
    return (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
            and test.left.id == "lanes" and len(test.ops) == 1
            and isinstance(test.ops[0], ast.IsNot)
            and isinstance(test.comparators[0], ast.Constant)
            and test.comparators[0].value is None)


def test_the_wire_call_is_live_code_under_the_real_lanes_guard():
    """G2: presence is not enough; a dead branch (`if False:`) keeps the call
    in the AST. The call must sit directly in the body of the real
    `if lanes is not None:` -- no constant guard, no other condition.

    Mutant: `if lanes is not None:` -> `if False:` (red).

    Why not drive the real consumer: it runs as a subprocess
    (tests/consumer_harness.py), whose lane objects a test cannot inspect, and
    the default template carries no `screens` block.
    """
    tree = ast.parse(CONSUMER.read_text(encoding="utf-8"))
    guarded = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.If) and _is_lanes_is_not_none(node.test)
        and any(isinstance(st, ast.Expr) and isinstance(st.value, ast.Call)
                and isinstance(st.value.func, ast.Name) and st.value.func.id == "wire_screens"
                for st in node.body)
    ]
    assert len(guarded) == 1, "wire_screens must be called directly under `if lanes is not None:`"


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
