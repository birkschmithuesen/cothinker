# CoThinker — level-1 tests for the late-upload routes (issue #380, block 4)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/quote_wall/tests/test_upload.py"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from surfaces.quote_wall.chunks import CHUNK_BYTES
from surfaces.quote_wall.upload import MemoryUploadSink, create_upload_router

OCTET = {"Content-Type": "application/octet-stream"}


def pcm(seq: int, n: int = CHUNK_BYTES) -> bytes:
    return bytes([seq % 256]) * n


def setup():
    seen = {"chunks": [], "complete": []}
    sink = MemoryUploadSink(on_chunk=lambda c, s, p: seen["chunks"].append((c, s)),
                            on_complete=lambda c, n, late: seen["complete"].append((c, n, [x[0] for x in late])))
    app = FastAPI()
    app.include_router(create_upload_router(sink))
    sink.open("c-1")
    return sink, seen, TestClient(app)


def put(client, seq, body=None, cid="c-1"):
    return client.put(f"/station/contributions/{cid}/chunks/{seq}", content=pcm(seq) if body is None else body,
                      headers=OCTET)


def test_health_answers_no_content():
    _, _, c = setup()
    assert c.get("/station/health").status_code == 204


def test_a_new_chunk_is_acknowledged_as_new():
    _, _, c = setup()
    assert put(c, 0).json() == {"contribution_id": "c-1", "seq": 0, "duplicate": False}


def test_a_repeated_chunk_is_acknowledged_as_duplicate_and_counted_once():
    _, seen, c = setup()
    put(c, 0)
    r = put(c, 0)
    assert (r.json()["duplicate"], seen["chunks"]) == (True, [("c-1", 0)])


def test_a_chunk_for_an_unknown_contribution_is_404():
    _, _, c = setup()
    assert put(c, 0, cid="c-9").status_code == 404


def test_a_chunk_over_one_second_is_413():
    _, _, c = setup()
    assert put(c, 0, body=pcm(0, CHUNK_BYTES + 2)).status_code == 413


def test_an_odd_chunk_is_422():
    _, _, c = setup()
    assert put(c, 0, body=b"\x00\x01\x02").status_code == 422


def test_complete_with_a_gap_names_the_missing_chunks():
    sink, _, c = setup()
    sink.live("c-1", 0, pcm(0))
    put(c, 2)
    r = c.post("/station/contributions/c-1/complete", json={"count": 3})
    assert (r.status_code, r.json()) == (409, {"missing": [1]})


def test_complete_hands_over_the_late_chunks_in_seq_order():
    sink, seen, c = setup()
    sink.live("c-1", 0, pcm(0))
    put(c, 2)
    put(c, 1)
    assert c.post("/station/contributions/c-1/complete", json={"count": 3}).status_code == 202
    assert seen["complete"] == [("c-1", 3, [1, 2])]


def test_live_chunks_are_not_handed_over_as_late():
    sink, seen, c = setup()
    sink.live("c-1", 0, pcm(0))
    c.post("/station/contributions/c-1/complete", json={"count": 1})
    assert seen["complete"] == [("c-1", 1, [])]


def test_a_chunk_after_complete_is_refused():
    sink, _, c = setup()
    sink.live("c-1", 0, pcm(0))
    c.post("/station/contributions/c-1/complete", json={"count": 1})
    assert put(c, 1).status_code == 409


def test_completing_twice_is_refused():
    _, _, c = setup()
    c.post("/station/contributions/c-1/complete", json={"count": 0})
    assert c.post("/station/contributions/c-1/complete", json={"count": 0}).status_code == 409


def test_uploads_write_nothing_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sink, _, c = setup()
    put(c, 0)
    c.post("/station/contributions/c-1/complete", json={"count": 1})
    assert list(tmp_path.iterdir()) == []


def test_complete_hands_over_only_chunks_below_the_count():
    sink, seen, c = setup()
    sink.live("c-1", 0, pcm(0))
    put(c, 1)
    put(c, 5)
    c.post("/station/contributions/c-1/complete", json={"count": 2})
    assert seen["complete"] == [("c-1", 2, [1])]


def test_a_blocked_chunk_sink_does_not_block_the_event_loop():
    import asyncio
    import threading

    import httpx

    release = threading.Event()
    unblocked = threading.Event()

    class Slow:
        def known(self, cid):
            return True

        def put_chunk(self, cid, seq, pcm_):
            release.wait(5)  # bounded: a failure must not hang the run
            unblocked.set()
            return True

    app = FastAPI()
    app.include_router(create_upload_router(Slow()))

    @app.get("/ping")
    async def ping():
        return "pong"

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
            upload = asyncio.create_task(client.put("/station/contributions/c-1/chunks/0", content=pcm(0), headers=OCTET))
            await asyncio.sleep(0.2)
            try:
                status = (await client.get("/ping")).status_code
                return status, unblocked.is_set()  # answered while the sink was still blocked?
            finally:
                release.set()
                await upload

    assert asyncio.run(scenario()) == (200, False)
