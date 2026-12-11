# CoThinker — issue #380, review round 1 (R2): pages on another origin
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_cors.py

`api_cors_origins` opens the page API (`/snapshot`, `/events`, `/station/*`,
`/curation/api/*`, the audio WebSocket) to exactly the listed origins; the
feed keeps its own `feed_cors_origins` (the example lists
https://www.example.org); an empty list is same-origin only."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tests.quote_wall_harness import frame, make_app, start, stream

PAGES = "https://pages.example.net"
OTHER = "https://other.example.com"
FEED_ORIGIN = "https://www.example.org"
ALLOW = "access-control-allow-origin"


def preflight(client, path, origin, method="POST", headers="content-type"):
    return client.options(path, headers={"Origin": origin, "Access-Control-Request-Method": method,
                                         "Access-Control-Request-Headers": headers})


@pytest.fixture
def listed(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, api_origins=(PAGES,))) as c:
        yield c


@pytest.fixture
def unlisted(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch)) as c:
        yield c


def test_a_listed_origin_may_post_station_actions(listed):
    reply = preflight(listed, "/station/actions", PAGES)
    assert (reply.status_code, reply.headers.get(ALLOW)) == (200, PAGES)


def test_a_listed_origin_reads_the_snapshot(listed):
    assert listed.get("/snapshot", headers={"Origin": PAGES}).headers.get(ALLOW) == PAGES


def test_a_listed_origin_may_send_the_curation_bearer_header(listed):
    reply = preflight(listed, "/curation/api/items", PAGES, method="GET", headers="authorization")
    assert reply.status_code == 200 and "authorization" in reply.headers["access-control-allow-headers"].lower()


def test_an_unlisted_origin_gets_no_cors_header(listed):
    assert ALLOW not in preflight(listed, "/station/actions", OTHER).headers
    assert ALLOW not in listed.get("/snapshot", headers={"Origin": OTHER}).headers


def test_the_api_list_does_not_open_the_feed(listed):
    assert ALLOW not in listed.get("/feed/v1/quotes", headers={"Origin": PAGES}).headers


def test_an_empty_list_opens_nothing_but_the_feed(unlisted):
    for origin in (FEED_ORIGIN, OTHER):
        assert ALLOW not in preflight(unlisted, "/station/actions", origin).headers
        assert ALLOW not in unlisted.get("/snapshot", headers={"Origin": origin}).headers
        assert ALLOW not in unlisted.get("/station/health", headers={"Origin": origin}).headers
    assert unlisted.get("/feed/v1/quotes", headers={"Origin": FEED_ORIGIN}).headers.get(ALLOW) == FEED_ORIGIN


def test_audio_from_an_unlisted_origin_is_closed_1008(listed):
    cid = start(listed)
    with pytest.raises(WebSocketDisconnect) as info:
        with listed.websocket_connect(f"/station/audio?contribution={cid}", headers={"Origin": OTHER}) as ws:
            ws.send_bytes(frame(0))
            ws.receive_json()
    assert (info.value.code, listed.app.state.host.quota.used_s) == (1008, 0.0)


def test_audio_without_an_origin_is_accepted(unlisted):
    stream(unlisted, start(unlisted), 1)


def test_audio_from_a_listed_origin_is_accepted(listed):
    cid = start(listed)
    with listed.websocket_connect(f"/station/audio?contribution={cid}", headers={"Origin": PAGES}) as ws:
        ws.send_bytes(frame(0))
        assert ws.receive_json() == {"type": "ack", "seq": 0}


def test_audio_from_the_hosts_own_origin_is_accepted(unlisted):
    cid = start(unlisted)
    with unlisted.websocket_connect(f"/station/audio?contribution={cid}",
                                    headers={"Origin": "http://testserver"}) as ws:
        ws.send_bytes(frame(0))
        assert ws.receive_json() == {"type": "ack", "seq": 0}
