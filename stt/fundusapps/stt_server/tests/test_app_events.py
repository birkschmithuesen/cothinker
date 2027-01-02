import asyncio
import json
import sys
import threading
import time

import httpx

# Mock sys.argv to avoid argparse error during app import
original_argv = sys.argv.copy()
sys.argv = ["pytest", "vosk"]

from fundusapps.stt_server.app import app
from fundusapps.stt_server.events import EventBus, TranscriptionEvent
from fundusapps.stt_server.tests.http_client import make_client

# Restore original argv
sys.argv = original_argv


def test_events_route_streams_published_events():
    bus = EventBus()
    app.event_bus = bus

    client = make_client(app)
    received = []

    def consume():
        with client.stream("/events") as (status, headers, chunks):
            assert status == 200
            assert headers["Content-Type"].startswith("text/event-stream")
            for raw in chunks:
                if not raw:
                    continue
                line = raw.decode("utf-8").strip()
                if line.startswith("data:"):
                    received.append(json.loads(line[len("data:"):].strip()))
                if len(received) >= 1:
                    break

    t = threading.Thread(target=consume, daemon=True)
    t.start()
    time.sleep(0.1)  # let the subscriber attach

    bus.publish(TranscriptionEvent(
        recognizer_id="left", type="partial", text="hi",
        timestamp=1.0, backend="vosk",
    ))

    t.join(timeout=2.0)
    assert received, "no SSE event received within timeout"
    assert received[0]["text"] == "hi"
    assert received[0]["recognizer_id"] == "left"

def test_open_event_streams_do_not_starve_the_other_routes():
    # More streams than AnyIO has worker threads by default (40); each one
    # holds a thread while it waits for the next event.
    streams = 45
    bus = EventBus()
    app.event_bus = bus
    app.sst_server = None

    async def open_stream():
        async def receive():
            await asyncio.Event().wait()

        async def send(_message):
            pass

        await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                   "method": "GET", "path": "/events", "raw_path": b"/events",
                   "query_string": b"", "root_path": "", "scheme": "http",
                   "headers": []}, receive, send)

    async def main():
        async with app.router.lifespan_context(app):
            tabs = [asyncio.create_task(open_stream()) for _ in range(streams)]
            try:
                async with asyncio.timeout(5):
                    while len(bus._subscribers) < streams:
                        await asyncio.sleep(0.01)
                await asyncio.sleep(0.2)  # let every wait take its thread
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport,
                                             base_url="http://stt") as client:
                    return await asyncio.wait_for(client.get("/status"), 5)
            finally:
                for tab in tabs:
                    tab.cancel()
                await asyncio.gather(*tabs, return_exceptions=True)

    assert asyncio.run(main()).status_code == 200


def test_operator_page_renders():
    app.sst_server = None
    client = make_client(app)
    resp = client.get("/operator")
    assert resp.status_code == 200
    body = resp.text
    assert "STT Operator" in body
    assert 'EventSource("/events")' in body
