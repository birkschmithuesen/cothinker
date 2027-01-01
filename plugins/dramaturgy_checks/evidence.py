# CoThinker — plugins/dramaturgy_checks/evidence.py: verbatim quote
# verification (issue #74)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The quote-evidence check, ported from the long format's
`dramaturgie/beleg.py`: a judge model's finding is worthless if the quote it
names does not actually occur in the material it saw, no matter how
plausible the finding sounds.

One rule: does the quote, after normalizing, occur verbatim in the
material? Normalizing collapses whitespace runs to one space and turns
typographic quotation marks into straight ones, then nothing else -- a
plain substring match (`beleg.py`'s own `interview_theater.zitat`, kept
unchanged in substance; `shared/text_match.py` does not exist yet on this
branch, see issue #74's brief).

This module checks the quote only -- the retry-on-judge-reply loop
`beleg.py` also carries is for judge-model checks, out of scope here per
the issue ("Out: model-judged checks")."""
from __future__ import annotations

import unicodedata

from .mechanics import Finding

#: Below this length (after normalizing) a quote is not evidence, just a
#: word -- and a word is found in any text.
MIN_QUOTE_LENGTH = 15

_QUOTE_TRANSLATIONS = str.maketrans({
    "„": '"', "“": '"', "”": '"', "»": '"', "«": '"',
    "‚": "'", "‘": "'", "’": "'",
})


def normalize(text: str) -> str:
    """Whitespace runs to one space, typographic quotation marks to
    straight ones. Nothing else."""
    text = unicodedata.normalize("NFC", text or "").translate(_QUOTE_TRANSLATIONS)
    return " ".join(text.split())


def verbatim(quote: str, material: str) -> bool:
    """Substring match after normalizing both sides. Enclosing quotation
    marks on the quote are also stripped: the model often supplies them
    even though the material itself does not carry them."""
    q, m = normalize(quote).strip("\"'"), normalize(material)
    return bool(q) and bool(m) and q in m


def _reason(quote: str, material: str) -> str | None:
    """None means the quote is verified; otherwise an English sentence for
    the finding text."""
    if not (quote or "").strip():
        return "No quote was given."
    core = normalize(quote).strip("\"'")
    if len(core) < MIN_QUOTE_LENGTH:
        return (f"The quote is shorter than {MIN_QUOTE_LENGTH} characters "
                f"after normalization -- too short to check.")
    if verbatim(quote, material):
        return None
    return "The quote does not appear verbatim in the scene's text."


def check_quote(quote: str, material: str, scene_id: int) -> list[Finding]:
    reason = _reason(quote, material)
    if reason is None:
        return []
    return [Finding("quote_evidence", "hard", scene_id, reason)]
