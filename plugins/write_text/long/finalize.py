# CoThinker — plugins/write_text/long/finalize.py: the final version of a scene text (issue #87)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Deterministic clean-up of a scene text a group accepts as final, and the check that proves it.

`finalize_text` builds on `script.final_text` (no open-marker lines, quote boxes and interview
numbers as plain text) and adds what a text edited by hand may still carry: numbered beats lose
their number, header blocks (a Markdown heading, a `SCENE 2` line) are dropped. `text_counters`
counts what is left of each kind; after `finalize_text` every counter is 0. No model is involved.
Pure functions: no state, no I/O."""
from __future__ import annotations

import re
from typing import Optional

from .script import _INTERVIEW_NO, _OPEN_INLINE, _OPEN_LINE, final_text

_HEADER = re.compile(r"^\s*(?:#{1,6}\s.*|[*_\s]*(?:SCENE|SCENA|SZENE)\s+\d+\b.*)$", re.I)
_BEAT = re.compile(r"^(\s*)\d+[.)]\s+")

COUNTERS = ("open_markers", "quote_boxes", "interview_numbers", "numbered_beats", "header_blocks")


def finalize_text(text: Optional[str]) -> str:
    lines = [line for line in (text or "").split("\n") if not _HEADER.match(line)]
    cleaned = final_text("\n".join(_BEAT.sub(r"\1", line) for line in lines)) or ""
    return cleaned


def text_counters(text: Optional[str]) -> dict:
    counts = dict.fromkeys(COUNTERS, 0)
    for line in (text or "").split("\n"):
        if _HEADER.match(line):
            counts["header_blocks"] += 1
            continue
        if _OPEN_LINE.match(line) or _OPEN_INLINE.search(line):
            counts["open_markers"] += 1
        if line.lstrip().startswith(">"):
            counts["quote_boxes"] += 1
        if _BEAT.match(line):
            counts["numbered_beats"] += 1
        counts["interview_numbers"] += len(_INTERVIEW_NO.findall(line))
    return counts
