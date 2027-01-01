# CoThinker — plugins/condense/quotes.py: keep only verbatim quotes
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A quote is only kept when it is a verbatim substring of what was said.
The check itself is `shared.text_match.is_verbatim`; this module only adds
condense's de-duplication and its log token."""
from __future__ import annotations

from typing import Callable, Iterable, Optional

from shared.text_match import is_verbatim

# Condense has always accepted any non-empty verbatim quote (the interview
# step sets its own word minimum), so it opts out of the shared 15-char floor.
CONDENSE_MIN_LEN = 1


def verbatim_quotes(quotes: Iterable[object], segment_texts: Iterable[str],
                    log: Optional[Callable[[str], None]] = None) -> list[str]:
    """Returns the quotes that occur verbatim in one of `segment_texts`,
    de-duplicated, in order. Every other quote is dropped and logged."""
    texts = list(segment_texts)
    kept: list[str] = []
    for q in quotes:
        if isinstance(q, str) and any(is_verbatim(q, t, CONDENSE_MIN_LEN) for t in texts):
            if q not in kept:
                kept.append(q)
        elif log is not None:
            log("condense_quote_dropped")      # never the quote text (target.md §9)
    return kept
