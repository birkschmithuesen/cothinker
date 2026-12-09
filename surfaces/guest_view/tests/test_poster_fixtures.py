# CoThinker — tests for the guest view poster fixtures (issue #333)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Poster titles and subtitles must not be clipped by the right image edge."""
from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "posters"
POSTERS = sorted(FIXTURES.glob("poster-0?.png"))
MARGIN = 60  # the left margin of the title; the right margin must match
TITLE_ROWS = (900, 1060)
SUBTITLE_ROWS = (1060, 1200)


def _rightmost_ink(im: Image.Image, rows: tuple[int, int], is_ink) -> int:
    px = im.load()
    width = im.width
    best = -1
    for y in range(*rows):
        for x in range(width - 1, best, -1):
            if is_ink(px, x, y):
                best = x
                break
    return best


def _bright(px, x, y):
    # Title text is cream; the illustration above y=900 is excluded by rows.
    return sum(px[x, y]) > 600


def _differs_from_background(px, x, y):
    # The text band sits on a vertical gradient: compare with the row's far left.
    return max(abs(a - b) for a, b in zip(px[x, y], px[2, y])) > 40


def test_there_are_three_posters():
    assert [p.name for p in POSTERS] == ["poster-01.png", "poster-02.png", "poster-03.png"]


@pytest.mark.parametrize("poster", POSTERS, ids=lambda p: p.name)
def test_title_keeps_right_margin(poster):
    im = Image.open(poster).convert("RGB")
    right = _rightmost_ink(im, TITLE_ROWS, _bright)
    assert right >= 0, "no title ink found"
    assert right <= im.width - MARGIN, f"title ink reaches x={right}"


@pytest.mark.parametrize("poster", POSTERS, ids=lambda p: p.name)
def test_subtitle_keeps_right_margin(poster):
    im = Image.open(poster).convert("RGB")
    right = _rightmost_ink(im, SUBTITLE_ROWS, _differs_from_background)
    assert right >= 0, "no subtitle ink found"
    assert right <= im.width - MARGIN, f"subtitle ink reaches x={right}"
