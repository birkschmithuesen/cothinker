# CoThinker — tests of the shared verbatim check
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`shared/text_match.py`: the one verbatim check.

    python3 -m pytest -q tests/test_shared_text_match.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shared.text_match import DEFAULT_MIN_LEN, is_verbatim, normalise  # noqa: E402

TEXT = "Ada said:  we should plan the budget early, and Ben agreed with her."


def test_normalise_maps_quotes_dashes_case_and_space():
    assert normalise("  “Hello”\n\tWORLD – ok ") == '"hello" world - ok'


def test_verbatim_after_normalisation():
    assert is_verbatim("We should plan the budget EARLY", TEXT)


def test_surrounding_quote_characters_are_stripped():
    assert is_verbatim("“we should plan the budget early”", TEXT)


def test_glued_quote_fails():
    assert not is_verbatim("we should plan the budget agreed with her", TEXT)


def test_short_quote_fails_by_default_but_min_len_is_adjustable():
    assert not is_verbatim("Ben agreed", TEXT)
    assert is_verbatim("Ben agreed", TEXT, min_len=1)


def test_empty_inputs_fail():
    assert not is_verbatim("", TEXT, min_len=0)
    assert not is_verbatim("Ben", "", min_len=0)


def test_min_len_boundary_is_inclusive():
    # exactly DEFAULT_MIN_LEN (15) characters passes, one fewer fails
    fifteen, fourteen = "plan the budget", "plan the budge"
    assert (len(fifteen), len(fourteen)) == (15, 14)
    assert DEFAULT_MIN_LEN == 15
    assert is_verbatim(fifteen, TEXT)
    assert not is_verbatim(fourteen, TEXT)
    # same boundary with an explicit min_len
    assert is_verbatim(fourteen, TEXT, min_len=14)
    assert not is_verbatim(fourteen, TEXT, min_len=15)
