# CoThinker — plugins/research/collect.py: one bounded research run (issue #81)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Orchestrates one `run_research(question)` call: search, fetch at most
`broker.MAX_SEITEN` pages, ask the model for claims, keep only the ones whose
evidence is verbatim on their page, and store the survivors as material of
`question`."""
from __future__ import annotations

from . import broker, core_claims
from .index import Index


def run(index: Index, llm, language: str, search_url: str, fetch_url: str, question: str) -> dict:
    """Returns `{"error": "<code>: <detail>"}` or `{"data": ..., "rev": ...}`."""
    try:
        hits = broker.search(search_url, question, limit=broker.MAX_SEITEN)
    except broker.BrokerError as e:
        return {"error": f"search_failed: {e.token}"}
    pages = []
    fetch_errors = 0
    for hit in hits[:broker.MAX_SEITEN]:
        try:
            text = broker.fetch(fetch_url, hit["url"])
        except broker.BrokerError:
            fetch_errors += 1
            continue
        if text.strip():
            pages.append({"url": hit["url"], "title": hit["title"], "text": text})
    if llm is None:
        return {"error": "no_llm: research needs a model"}
    picks, dropped = core_claims.select_claims(llm, pages, question, language)
    state = index.add_cards(question, picks)
    return {"data": {"question": question, "cards": picks, "searched_pages": len(pages),
                     "fetch_errors": fetch_errors, "dropped": dropped},
            "rev": state["rev"]}
