# CoThinker — plugins/research/core_claims.py: closed-list claim selection (issue #81)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The model picks claims from a CLOSED, numbered list of fetched pages; it
cannot invent a source, because nothing invented has a number. Whatever
evidence it quotes is then checked against the text of the page its number
points to (`shared.text_match.is_verbatim`), and a claim that fails is
dropped, never repaired, never shown.

Same closed-list, per-entry verification shape as
`plugins/quote_anchoring/core_quotes.py`; the one verbatim check lives in
`shared/text_match.py`, used by both."""
from __future__ import annotations

import json
from typing import Mapping, Sequence

from shared.text_match import is_verbatim

SYSTEM = (
    "You read a numbered list of fetched web pages and answer one research "
    "question. For every page that carries evidence toward the question, give "
    "the page's number, a short claim in your own words, and an exact quote "
    "copied from that page's text as evidence: contiguous, no omissions, no "
    "paraphrase. Use only the listed pages; never invent a page, a quote or a "
    "source. Answer with JSON only: "
    '{"claims": [{"page": 1, "claim": "...", "evidence": "..."}]}'
)


def build_user_text(question: str, entries: Sequence[Mapping], language: str) -> str:
    """`entries` are `{"number", "url", "title", "text"}`."""
    return json.dumps({
        "language": language,
        "question": question,
        "pages": [{"number": e["number"], "title": e["title"], "text": e["text"]} for e in entries],
    }, ensure_ascii=False)


def parse_reply(raw: str) -> list[dict]:
    """The reply's claim entries, leniently: text around the JSON object is
    ignored, anything malformed yields no entry."""
    s = (raw or "").strip()
    start, end = s.find("{"), s.rfind("}")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(s[start:end + 1])
    except ValueError:
        return []
    rows = data.get("claims") if isinstance(data, dict) else None
    out = []
    for row in rows if isinstance(rows, list) else ():
        if not isinstance(row, dict):
            continue
        page = row.get("page")
        if isinstance(page, bool) or not isinstance(page, int):
            continue
        out.append({"page": page, "claim": str(row.get("claim") or "").strip(),
                    "evidence": str(row.get("evidence") or "").strip()})
    return out


def select_claims(llm, pages: Sequence[Mapping], question: str, language: str) -> tuple[list[dict], dict]:
    """Asks `llm` once about `question`, over `pages` (`url`, `title`, `text`).
    Returns (picks, dropped): each pick is `{"url", "title", "claim", "evidence"}`,
    kept only when its evidence is verbatim in that page's text; `dropped` counts
    what was thrown away, by reason (`unknown_page`, `empty_claim`, `empty_evidence`,
    `not_verbatim`)."""
    entries = [{"number": n, "url": p["url"], "title": p["title"], "text": p["text"]}
              for n, p in enumerate(pages, start=1)]
    by_number = {e["number"]: e for e in entries}
    dropped = {"unknown_page": 0, "empty_claim": 0, "empty_evidence": 0, "not_verbatim": 0}
    picks: list[dict] = []
    if not entries:
        return picks, dropped
    for row in parse_reply(llm.complete(SYSTEM, build_user_text(question, entries, language))):
        entry = by_number.get(row["page"])
        if entry is None:
            dropped["unknown_page"] += 1
        elif not row["claim"]:
            dropped["empty_claim"] += 1
        elif not row["evidence"]:
            dropped["empty_evidence"] += 1
        elif not is_verbatim(row["evidence"], entry["text"]):
            dropped["not_verbatim"] += 1
        else:
            picks.append({"url": entry["url"], "title": entry["title"],
                          "claim": row["claim"], "evidence": row["evidence"]})
    return picks, dropped
