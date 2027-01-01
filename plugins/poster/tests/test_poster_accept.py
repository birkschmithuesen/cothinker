# CoThinker — plugins/poster/tests/test_poster_accept.py: acceptance rules and the compose seam
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pins each rejection rule of `accept_title` / `accept_motif`, the
never-raises contract of `agent.run`, and the template registration of the
block in the workshop's Closing phase."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from plugins.poster import agent
from plugins.poster.poster import LETTERING_WORDS, TITLE_MAX_WORDS, accept_motif, accept_title

TEMPLATE = Path(__file__).resolve().parents[3] / "templates" / "inscribe" / "template.toml"


def test_title_word_limit_is_exactly_six():
    assert TITLE_MAX_WORDS == 6
    assert accept_title("one two three four five six") == "one two three four five six"
    assert accept_title("one two three four five six seven") is None


def test_title_with_placeholder_is_rejected():
    assert accept_title("The night of P1") is None
    assert accept_title("The night of P12") is None
    assert accept_title("The night of Pine") == "The night of Pine"


@pytest.mark.parametrize("bad", ["»Quoted«", "A »quote", "quote« B"])
def test_title_with_guillemets_is_rejected(bad):
    assert accept_title(bad) is None


@pytest.mark.parametrize("bad", ["Two\nlines", "Two\rlines", "Trailing\nbreak here"])
def test_title_with_line_break_is_rejected(bad):
    assert accept_title(bad) is None


def test_title_plain_is_accepted_and_quotes_are_stripped():
    assert accept_title('  "The lamp"  ') == "The lamp"


def test_motif_with_lettering_word_is_rejected():
    assert accept_motif("A lamp in a window") == "A lamp in a window"
    for word in LETTERING_WORDS:
        assert accept_motif(f"A lamp with a {word} in the corner") is None, word
        assert accept_motif(f"A lamp with a {word.upper()} in the corner") is None, word
    assert set(LETTERING_WORDS) >= {"logo", "watermark", "signature", "caption"}


def test_motif_with_placeholder_or_guillemet_is_rejected():
    assert accept_motif("P1 stands by the lamp") is None
    assert accept_motif("»We should start« said the lamp") is None


def _reply(obj) -> str:
    return json.dumps(obj)


def test_agent_run_returns_the_string_field():
    assert agent.run(lambda s, u: _reply({"title": "Lamp"}), "s", "u", "title") == "Lamp"


def test_agent_run_never_raises_on_a_failing_compose():
    def boom(system, user):
        raise RuntimeError("backend down")

    assert agent.run(boom, "s", "u", "title") is None
    assert agent.run(agent.no_text_backend, "s", "u", "title") is None


@pytest.mark.parametrize("reply", [
    "not json at all",
    "",
    None,
    _reply(["title"]),
    _reply("title"),
    _reply(3),
    _reply({"other": "x"}),
    _reply({"title": 3}),
    _reply({"title": None}),
    _reply({"title": ["a"]}),
])
def test_agent_run_gives_none_for_an_unusable_reply(reply):
    assert agent.run(lambda s, u: reply, "s", "u", "title") is None


def test_poster_is_in_the_closing_phase_of_the_workshop_template():
    data = tomllib.loads(TEMPLATE.read_text(encoding="utf-8"))
    closing = [p for p in data["phases"] if p["id"] == "9" and p.get("format") == "workshop"]
    assert len(closing) == 1
    assert "poster" in closing[0]["blocks"]
