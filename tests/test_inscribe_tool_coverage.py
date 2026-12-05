# CoThinker — tests for the InScribe template's agent tool coverage (issue #84)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Starts a real session on the InScribe template (the `workshop` format --
`production` is not on this branch yet) and asserts the agent's tool list is
exactly the union of every started block's own tools, plus the phase tools
the runtime itself adds. A block the template names but no package yet
backs (`SessionRuntime.missing_blocks`) contributes no tools, the same way
the runtime already treats it everywhere else.

python3 -m pytest -q tests/test_inscribe_tool_coverage.py
"""
from __future__ import annotations

from pathlib import Path

from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.templates import load_template

REPO = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = REPO / "templates" / "inscribe" / "template.toml"


def test_tool_list_equals_union_of_started_blocks_tools(tmp_path):
    template = load_template(TEMPLATE_PATH, format="workshop")
    rt = SessionRuntime(RuntimeConfig(
        template=template, session_dir=tmp_path / "session", group_dir=tmp_path / "group",
        language="en", clock=lambda: 1.0))
    rt.start()

    expected: set[str] = set()
    for ref in template.blocks:
        block = rt.get(ref.id)
        if block is None:
            continue  # not yet backed by a package -- rt.missing_blocks covers this elsewhere
        get_tools = getattr(block, "tools", None)
        if get_tools is None:
            continue
        expected.update(spec.name for spec in get_tools())
    if len(template.phases) > 1:
        expected.update({"phase_status", "set_phase"})

    actual = [spec.name for spec in rt.tools()]
    assert len(actual) == len(set(actual)), "duplicate tool names in the agent's tool list"
    assert set(actual) == expected
