# CoThinker — the offline buffer module in headless Chromium with context.set_offline (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/quote_wall/tests/test_offline_buffer_chromium.py

A test server speaks the live protocol (the host's, design spec Q18) and mounts
the real upload router over a `MemoryUploadSink`."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from surfaces.contract.check import _ServerThread
from surfaces.quote_wall.chunks import parse_frame
from surfaces.quote_wall.upload import MemoryUploadSink, create_upload_router

HERE = Path(__file__).resolve().parent
STATIC = HERE.parent / "static"


def make_app(seen):
    sink = MemoryUploadSink(on_chunk=lambda c, s, p: seen["chunks"].append(s),
                            on_complete=lambda c, n, late: seen["complete"].append((c, n, [x[0] for x in late])))
    app = FastAPI()
    app.include_router(create_upload_router(sink))

    @app.websocket("/station/audio")
    async def audio(ws: WebSocket, contribution: str):
        await ws.accept()
        sink.open(contribution)
        try:
            while True:
                seq, pcm = parse_frame(await ws.receive_bytes())
                sink.live(contribution, seq, pcm)
                await ws.send_text(json.dumps({"type": "ack", "seq": seq}))
        except WebSocketDisconnect:
            pass

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    app.mount("/harness", StaticFiles(directory=HERE), name="harness")
    return app


@pytest.fixture
def run():
    sync_api = pytest.importorskip("playwright.sync_api")
    seen = {"chunks": [], "complete": []}
    server = _ServerThread(make_app(seen))
    base = server.start()
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"chromium unavailable: {exc}")
        context = browser.new_context()
        page = context.new_page()
        # Bounded waits: a lost completion must fail a test, not hang the run.
        page.set_default_timeout(20000)
        page.goto(f"{base}/harness/offline_harness.html")
        page.wait_for_function("window.harnessReady === true")
        yield page, context, seen
        browser.close()
    server.stop()


def stop_bounded(page, limit_ms=20000):
    """harness.stop(), but a stop() that never resolves fails instead of hanging."""
    page.evaluate(
        "limit => Promise.race([harness.stop(), new Promise((_, reject) =>"
        " setTimeout(() => reject(new Error('stop() did not resolve')), limit))])"
        ".then(() => null)",
        limit_ms,
    )


def wait_until(predicate, timeout_s=10.0):
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("condition not reached")


def live_three_then_offline_three(page, context, seen):
    page.evaluate("harness.start('c-1')")
    page.evaluate("harness.push(3)")
    wait_until(lambda: len(seen["chunks"]) == 3)
    page.wait_for_function("harness.pendingAcks() === 0")
    context.set_offline(True)
    page.wait_for_function("harness.state() === 'offline'")
    page.evaluate("harness.push(3)")


def test_offline_chunks_are_kept_in_indexeddb(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    wait_until(lambda: page.evaluate("harness.records()") == 4)  # 3 chunks + 1 contribution record
    assert seen["chunks"] == [0, 1, 2]


def test_after_reconnect_the_late_chunks_arrive_in_order(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    context.set_offline(False)
    stop_bounded(page)
    assert seen["complete"] == [("c-1", 6, [3, 4, 5])]


def test_indexeddb_is_empty_after_the_upload(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    context.set_offline(False)
    stop_bounded(page)
    assert page.evaluate("harness.records()") == 0


def test_stopping_while_offline_completes_after_reconnect(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    page.evaluate("harness.stop(); null")
    context.set_offline(False)
    page.wait_for_function("harness.state() === 'sent'", timeout=15000)
    assert seen["complete"] == [("c-1", 6, [3, 4, 5])]


def test_a_live_only_recording_completes_without_late_chunks(run):
    page, _, seen = run
    page.evaluate("harness.start('c-1')")
    page.evaluate("harness.push(2)")
    stop_bounded(page)
    assert (seen["complete"], page.evaluate("harness.records()")) == ([("c-1", 2, [])], 0)


def test_the_page_shows_offline_while_the_network_is_down(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    assert "offline" in page.evaluate("harness.states")


def answer(page, suffix, status, body):
    """Make the server answer every request ending in `suffix` with a fixed status."""
    page.route(f"**/station/contributions/**{suffix}", lambda route: route.fulfill(
        status=status, content_type="application/json", body=json.dumps(body)))


def test_records_are_deleted_when_the_server_forgot_the_contribution(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    answer(page, "/chunks/*", 404, {"detail": "unknown contribution"})
    context.set_offline(False)
    page.wait_for_function("harness.state() === 'failed'")
    assert page.evaluate("harness.records()") == 0


def test_records_are_deleted_when_complete_finds_no_contribution(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    answer(page, "/complete", 404, {"detail": "unknown contribution"})
    context.set_offline(False)
    page.evaluate("harness.stop(); null")
    page.wait_for_function("harness.state() === 'failed'")
    assert page.evaluate("harness.records()") == 0


def test_an_already_complete_contribution_is_settled_and_its_records_deleted(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    answer(page, "/complete", 409, {"detail": "contribution already complete"})
    context.set_offline(False)
    page.evaluate("harness.stop(); null")
    page.wait_for_function("harness.state() === 'sent'")
    assert page.evaluate("harness.records()") == 0
