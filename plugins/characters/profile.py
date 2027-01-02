# CoThinker — plugins/characters/profile.py: language profile (issue #76)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A figure's language profile, ported from the previous long-format
application's language-profile module: a short analysis plus the few
quotes that actually back it.

A quote counts as evidence only when it occurs, literally, in the
figure's own transcript, after normalising whitespace and typographic
quotation marks to their plain forms. An invented quote would be worse
than none: it would go on to shape every scene line written in that
figure's voice. A reply with no quote that survives this check keeps no
profile either -- the analysis is only as good as what backs it."""
from __future__ import annotations

import re
import unicodedata

MAX_QUOTES = 5

_QUOTE_MARKS = str.maketrans({
    "„": '"', "“": '"', "”": '"', "»": '"', "«": '"',
    "‚": "'", "‘": "'", "’": "'",
})


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").translate(_QUOTE_MARKS)
    return re.sub(r"\s+", " ", text).strip()


def quote_in_transcript(quote: str, transcript: str) -> bool:
    """A plain substring check after normalising both sides; enclosing
    quote marks on `quote` are stripped first since a model often repeats
    them even though the transcript itself carries none."""
    q = _normalise(quote).strip("\"'")
    t = _normalise(transcript)
    return bool(q) and bool(t) and q in t


def build_language_profile(transcript: str, reply: dict) -> dict:
    """`reply` is `{"profile": str, "quotes": [str, ...]}`, as asked of
    the model (replaced by a fixed reply in every test here: this
    function never calls one itself). Verified quotes are kept in the
    order given, deduplicated, capped at `MAX_QUOTES`; a reply nobody
    could back drops the whole profile, not just the quote."""
    if not (transcript or "").strip():
        return {"profile": None, "quotes": [], "status": "no_transcript"}

    verified: list[str] = []
    for quote in reply.get("quotes", []) or []:
        quote = (quote or "").strip()
        if quote and quote_in_transcript(quote, transcript) and quote not in verified:
            verified.append(quote)
        if len(verified) >= MAX_QUOTES:
            break

    if not verified:
        return {"profile": None, "quotes": [], "status": "no_quote"}

    profile = (reply.get("profile") or "").strip()
    return {"profile": profile, "quotes": verified, "status": "ok"}
