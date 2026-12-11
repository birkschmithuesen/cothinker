# CoThinker — level-2 contract: the quote feed answers exactly its published model (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/contract/surface/test_quote_feed_contract.py"""
from __future__ import annotations

from fastapi.testclient import TestClient

from shared.results_store import ResultsStore
from surfaces.contract.quote_feed import QuoteFeed
from surfaces.quote_wall.feed import create_feed_app


def test_every_feed_answer_validates_against_the_model(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish({"id": "quote-c-1", "kind": "quote", "active": True, "published_at": 1, "changed_at": 1,
                   "payload": {"quote": "Q.", "question_id": "q1", "question": "Q?", "crew": "C",
                               "contribution_id": "c-1", "span": {"start": 0, "end": 2}, "language": "en"}})
    body = TestClient(create_feed_app(store, [])).get("/v1/quotes").json()
    assert QuoteFeed.model_validate(body).model_dump() == body


def test_the_feed_schema_names_exactly_its_fields():
    assert set(QuoteFeed.model_json_schema()["properties"]) == {"schema_version", "generated_at", "quotes"}
