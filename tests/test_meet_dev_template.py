# CoThinker — Meet Dev template: only blocks that never act unasked (#376)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The Meet Dev template (ADR 0031) loads only blocks that act on order.

    python3 -m pytest -q tests/test_meet_dev_template.py
"""
from __future__ import annotations

from pathlib import Path

import pytest

from shared.templates import load_template

REPO_ROOT = Path(__file__).resolve().parent.parent
MEET_DEV = REPO_ROOT / "templates" / "meet-dev" / "template.toml"

# Blocks that never call a model, never write minutes or the stage and never
# start work without an order. `screens` acts only on an explicit order.
ACTS_ONLY_ON_ORDER = frozenset({
    "live-transcript", "voice-attribution", "meeting-chat", "status-line",
    "screens"})

# Blocks that may act unasked (model call, minutes/stage write, own work).
MAY_ACT_UNASKED = frozenset({
    "capture-bullets", "topics", "decisions-tasks-questions", "condense",
    "minutes-document", "mirroring-coach", "knowledge-link", "graph",
    "call-window"})


def _ids(path: Path) -> list[str]:
    return [b.id for b in load_template(path).blocks]


def unasked_blocks(path: Path) -> set[str]:
    """Blocks in the template that are not known to act only on order."""
    return set(_ids(path)) - ACTS_ONLY_ON_ORDER


def test_meet_dev_template_lists_exactly_the_decided_blocks():
    assert set(_ids(MEET_DEV)) == ACTS_ONLY_ON_ORDER


def test_no_block_of_the_meet_dev_template_may_act_unasked():
    assert unasked_blocks(MEET_DEV) == set()


@pytest.mark.parametrize("extra", ["decisions-tasks-questions", "mirroring-coach"])
def test_adding_an_unasked_block_turns_the_check_red(tmp_path, extra):
    """Named mutation: the guard above fails on a template with `extra`."""
    mutated = tmp_path / "template.toml"
    mutated.write_text(MEET_DEV.read_text(encoding="utf-8")
                       + f'\n[[plugins]]\nid = "{extra}"\n', encoding="utf-8")
    assert extra in MAY_ACT_UNASKED
    assert unasked_blocks(mutated) == {extra}
