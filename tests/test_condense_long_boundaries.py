# CoThinker — boundary tests for the condense block's long-format modes
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_condense_long_boundaries.py

Pins the two thresholds of the interview and phase-summary modes
(`plugins/condense/interview.py`, `plugins/condense/phase_summary.py`)
exactly: one step below drops, one step at the threshold keeps."""
from __future__ import annotations

from plugins.condense.interview import MIN_QUOTE_WORDS, _is_fragment
from plugins.condense.phase_summary import MIN_QUOTE_LINE_LETTERS, _filter_quotes


def test_is_fragment_boundary_at_min_quote_words():
    assert MIN_QUOTE_WORDS == 4
    assert _is_fragment("one two three") is True
    assert _is_fragment("one two three four") is False
    assert _is_fragment("one two three four five") is False


def test_filter_quotes_boundary_at_min_quote_line_letters():
    """A non-verbatim quoted passage is stripped from its line; fewer than
    `MIN_QUOTE_LINE_LETTERS` letters left and the whole line is dropped."""
    assert MIN_QUOTE_LINE_LETTERS == 12
    texts = ["something else entirely"]
    assert _filter_quotes('"ignored" ABCDEFGHIJK', texts) == ""
    assert _filter_quotes('"ignored" ABCDEFGHIJKL', texts) == "ABCDEFGHIJKL"
