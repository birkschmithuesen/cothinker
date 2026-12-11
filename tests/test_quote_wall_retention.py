# CoThinker — issue #380: delete_after purges the instance data and closes the host
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_retention.py"""
from __future__ import annotations

from fastapi.testclient import TestClient

from shared.results_store import ResultsStore
from tests.quote_wall_harness import AUTH, BEFORE, DAY, OCTET, ONE_S, act, feed_ids, make_app, start, wait, wall


def seed(tmp_path):
    store = ResultsStore(tmp_path / "data" / "results.sqlite3")
    store.add_contribution(contribution_id="c-1", question_id="q1", crew="Blue Herons",
                           transcript="We met here every summer as children.", late=False, at_ms=1)
    store.publish({"id": "quote-c-1", "kind": "quote", "active": True, "published_at": 1, "changed_at": 1,
                   "payload": {"quote": "We met here every summer as children.", "question_id": "q1",
                               "question": "Q?", "crew": "Blue Herons"}})


def test_before_the_date_nothing_is_deleted(tmp_path, monkeypatch):
    seed(tmp_path)
    with TestClient(make_app(tmp_path, monkeypatch, today=BEFORE)) as c:
        assert feed_ids(c) == ["quote-c-1"]


def test_on_the_date_the_station_closes_and_the_feed_is_empty(tmp_path, monkeypatch):
    seed(tmp_path)
    with TestClient(make_app(tmp_path, monkeypatch, today=DAY)) as c:
        wait(lambda: wall(c)["station"]["paused_reason"] == "closed")
        assert (feed_ids(c), c.get("/curation/api/items", headers=AUTH).json()["items"]) == ([], [])


def test_no_crew_name_survives_the_purge(tmp_path, monkeypatch):
    seed(tmp_path)
    with TestClient(make_app(tmp_path, monkeypatch, today=DAY)) as c:
        wait(lambda: wall(c)["station"]["paused_reason"] == "closed")
    leftovers = [p for p in (tmp_path / "data").rglob("*") if p.is_file() and b"Blue Herons" in p.read_bytes()]
    assert leftovers == []


def test_a_closed_host_refuses_every_write(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, today=BEFORE)) as c:
        cid = start(c)
        c.app.state.host.close_for_good()
        codes = (act(c, {"kind": "tap", "intent_id": "station:next", "target": "next"}).status_code,
                 c.put(f"/station/contributions/{cid}/chunks/0", content=ONE_S, headers=OCTET).status_code,
                 c.post(f"/station/contributions/{cid}/complete", json={"count": 0}).status_code)
        assert codes == (409, 409, 409)


def test_the_host_is_closed_before_the_purge_deletes_anything(tmp_path, monkeypatch):
    import shared.retention as retention
    seen = []
    real = retention.purge
    app_box = []

    def spy(data_dir):
        seen.append(app_box[0].state.host.closed)
        return real(data_dir)

    monkeypatch.setattr(retention, "purge", spy)
    seed(tmp_path)
    app = make_app(tmp_path, monkeypatch, today=DAY)
    app_box.append(app)
    with TestClient(app) as c:
        wait(lambda: wall(c)["station"]["paused_reason"] == "closed")
    assert seen == [True]
