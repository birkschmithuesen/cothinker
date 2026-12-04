# CoThinker — shared/text_match.py: the one verbatim-quote check
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A plain text primitive: is this quote a verbatim part of that text?

One rule, used by every block that anchors a quote: after normalising both
sides (Unicode NFKC, case-folded, whitespace collapsed, typographic quotes
and dashes mapped to ASCII) the quote must be a contiguous substring of the
text. Nothing else is tolerated -- a quote glued together from two separate
fragments of the text is not a substring and fails. No LLM, no block logic.
"""
from __future__ import annotations

import re
import unicodedata

DEFAULT_MIN_LEN = 15

_MAP = str.maketrans({
    "„": '"', "“": '"', "”": '"', "»": '"', "«": '"',
    "‚": "'", "‘": "'", "’": "'", "‹": "'", "›": "'",
    "‐": "-", "‑": "-", "‒": "-", "–": "-",
    "—": "-", "―": "-", "−": "-",
})


def normalise(s: str) -> str:
    """NFKC, casefold, typographic quotes/dashes to ASCII, whitespace runs to
    one space, trimmed."""
    s = unicodedata.normalize("NFKC", s or "").casefold().translate(_MAP)
    return re.sub(r"\s+", " ", s).strip()


def is_verbatim(quote: str, text: str, min_len: int = DEFAULT_MIN_LEN) -> bool:
    """True when `quote` (surrounding quote characters stripped) occurs in
    `text` after normalising both. A quote shorter than `min_len` characters
    after normalisation never counts: a three-word fragment passes a substring
    test almost anywhere and proves nothing."""
    q = normalise(quote).strip("\"'").strip()
    t = normalise(text)
    if not q or not t or len(q) < min_len:
        return False
    return q in t
