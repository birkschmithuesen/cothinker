# CoThinker — the screens skill's examples are valid screen pages (issue #314)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""What the skill tells the agent must work: every example block is cut out
by the call lane's own parser, has no external URL, fits the size cap and
is accepted by the screens block.

    python3 -m pytest -q tests/test_screens_skill.py
"""
import re
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
import screen_marker  # noqa: E402

from plugins.screens import MAX_HTML_BYTES  # noqa: E402

SKILL = Path(__file__).resolve().parents[1] / "plugins/screens/profile/skills/screens/SKILL.md"


def _blocks():
    body = SKILL.read_text(encoding="utf-8").split("---", 2)[2]
    return screen_marker.extract_blocks(textwrap.dedent(body))[1]


def test_the_skill_has_front_matter_and_the_three_examples():
    text = SKILL.read_text(encoding="utf-8")
    assert text.startswith("---\nname: screens\n")
    for heading in ("A big sentence", "A diagram", "Several screens at once"):
        assert heading in text


def test_the_examples_are_cut_out_by_the_lanes_parser():
    targets = [t for t, _ in _blocks()]
    assert {"1", "2"} <= set(targets)
    assert all(t.isdigit() for t in targets), targets


def test_no_example_reaches_for_the_network():
    for target, html in _blocks():
        assert not re.search(r"https?://(?!www\.w3\.org/2000/svg)", html), target
        assert not re.search(r"<(link|iframe|form|base)\b|src=|@import|fetch\(", html), target
        assert len(html.encode()) < MAX_HTML_BYTES
        assert "<title>" in html, target
