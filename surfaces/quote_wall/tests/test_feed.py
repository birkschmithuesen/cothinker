# CoThinker — level-1 tests for the public quote feed (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/quote_wall/tests/test_feed.py"""
from __future__ import annotations

from fastapi.testclient import TestClient

from shared.results_store import ResultsStore
from surfaces.quote_wall.feed import create_feed_app

ALLOWED = "https://www.example.org"


def quote_item(n: int, at: int = 1765280190000) -> dict:
    return {"id": f"quote-c-{n}", "kind": "quote", "active": True, "published_at": at, "changed_at": at,
            "payload": {"quote": f"Quote number {n} stays here.", "question_id": "q1",
                        "question": "What should this place keep?", "crew": "Blue Herons",
                        "contribution_id": f"c-{n}", "span": {"start": 0, "end": 10}, "language": "en"}}


def client(tmp_path, origins=(ALLOWED,)):
    store = ResultsStore(tmp_path / "results.sqlite3")
    return store, TestClient(create_feed_app(store, list(origins), clock=lambda: 1765280200.0))


def test_the_feed_carries_its_schema_version(tmp_path):
    _, c = client(tmp_path)
    assert c.get("/v1/quotes").json()["schema_version"] == 1


def test_the_feed_lists_an_active_quote(tmp_path):
    store, c = client(tmp_path)
    store.publish(quote_item(1))
    assert c.get("/v1/quotes").json()["quotes"] == [{
        "id": "quote-c-1", "quote": "Quote number 1 stays here.", "question_id": "q1",
        "question": "What should this place keep?", "crew": "Blue Herons",
        "published_at": "2025-12-09T11:36:30Z"}]


def test_an_inactive_quote_is_not_in_the_feed(tmp_path):
    store, c = client(tmp_path)
    store.publish(quote_item(1))
    store.set_active("quote-c-1", False, 1765280195000)
    assert c.get("/v1/quotes").json()["quotes"] == []


def test_a_reactivated_quote_is_back_in_the_feed(tmp_path):
    store, c = client(tmp_path)
    store.publish(quote_item(1))
    store.set_active("quote-c-1", False, 1)
    store.set_active("quote-c-1", True, 2)
    assert [q["id"] for q in c.get("/v1/quotes").json()["quotes"]] == ["quote-c-1"]


def test_the_feed_is_newest_first(tmp_path):
    store, c = client(tmp_path)
    store.publish(quote_item(1, at=1000))
    store.publish(quote_item(2, at=2000))
    assert [q["id"] for q in c.get("/v1/quotes").json()["quotes"]] == ["quote-c-2", "quote-c-1"]


def test_the_feed_may_be_cached_for_two_seconds_only(tmp_path):
    _, c = client(tmp_path)
    assert c.get("/v1/quotes").headers["cache-control"] == "public, max-age=2"


def test_an_allowed_origin_gets_the_cors_header(tmp_path):
    _, c = client(tmp_path)
    r = c.get("/v1/quotes", headers={"Origin": ALLOWED})
    assert r.headers.get("access-control-allow-origin") == ALLOWED


def test_an_origin_not_on_the_list_gets_no_cors_header(tmp_path):
    _, c = client(tmp_path)
    r = c.get("/v1/quotes", headers={"Origin": "https://other.example.net"})
    assert "access-control-allow-origin" not in r.headers


def test_an_empty_allow_list_sends_no_cors_header(tmp_path):
    _, c = client(tmp_path, origins=())
    r = c.get("/v1/quotes", headers={"Origin": ALLOWED})
    assert "access-control-allow-origin" not in r.headers


def test_the_feed_is_read_only(tmp_path):
    _, c = client(tmp_path)
    assert c.post("/v1/quotes", json={}).status_code == 405
