"""The one place the STT server tests talk to the HTTP framework.

Every route test goes through `make_client(app)` / `open_client(app)`. The
assertions in the tests only use the small surface below (`status_code`,
`content_type`, `headers`, `data`, `text`, `get_json()`), so swapping the web
framework means rewriting this module and nothing else.
"""
import asyncio
import json as _json
import queue
import threading
from contextlib import contextmanager

import httpx
from fastapi.testclient import TestClient


class Response:
    def __init__(self, status_code, headers, data):
        self.status_code = status_code
        self.headers = headers
        self.data = data

    @property
    def content_type(self):
        return self.headers.get("Content-Type", "")

    @property
    def text(self):
        return self.data.decode("utf-8")

    def get_json(self):
        return _json.loads(self.data)


class Client:
    def __init__(self, app, test_client):
        self._app = app
        self._c = test_client

    def request(self, method, path, json=None, data=None, content_type=None):
        kwargs = {}
        headers = {}
        if json is not None:
            # Serialised here, not by the client library: NaN must reach the
            # server as the literal `NaN`, the way browsers' JSON.parse-less
            # clients and Flask's test client sent it.
            kwargs["content"] = _json.dumps(json)
            headers["Content-Type"] = "application/json"
        if data is not None:
            kwargs["content"] = data
        if content_type is not None:
            headers["Content-Type"] = content_type
        if headers:
            kwargs["headers"] = headers
        resp = self._c.request(method, path, **kwargs)
        return Response(resp.status_code, resp.headers, resp.content)

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def head(self, path, **kw):
        return self.request("HEAD", path, **kw)

    def put(self, path, **kw):
        return self.request("PUT", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)

    @contextmanager
    def stream(self, path):
        """Open a streaming GET. Yields (status_code, headers, chunks) where
        `chunks` iterates the body as it arrives; leaving the block closes the
        connection the way a browser tab closing does.

        The test client collects a whole response before returning it, which
        never ends for an event stream, so the ASGI app is driven directly."""
        messages = queue.Queue()
        loop = asyncio.new_event_loop()
        leave = {}

        async def main():
            leave["event"] = asyncio.Event()
            leave["loop_ready"] = True
            sent_request = False

            async def receive():
                nonlocal sent_request
                if not sent_request:
                    sent_request = True
                    return {"type": "http.request", "body": b"", "more_body": False}
                await leave["event"].wait()
                return {"type": "http.disconnect"}

            async def send(message):
                messages.put(message)

            scope = {
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                "method": "GET", "path": path, "raw_path": path.encode(),
                "query_string": b"", "root_path": "", "scheme": "http",
                "headers": [], "client": ("127.0.0.1", 50000),
                "server": ("127.0.0.1", 5051),
            }
            try:
                await self._app(scope, receive, send)
            except BaseException as exc:  # surfaced to the test thread below
                messages.put({"type": "error", "exc": exc})
            finally:
                messages.put({"type": "done"})

        thread = threading.Thread(target=lambda: loop.run_until_complete(main()),
                                  daemon=True)
        thread.start()

        def next_message():
            message = messages.get(timeout=30)
            if message["type"] == "error":
                raise message["exc"]
            return message

        start = next_message()
        assert start["type"] == "http.response.start", start
        headers = httpx.Headers([(k.decode("latin-1"), v.decode("latin-1"))
                                 for k, v in start["headers"]])

        def chunks():
            while True:
                message = next_message()
                if message["type"] == "done":
                    return
                if message["type"] == "http.response.body":
                    if message.get("body"):
                        yield message["body"]
                    if not message.get("more_body", False):
                        return

        try:
            yield start["status"], headers, chunks()
        finally:
            loop.call_soon_threadsafe(leave["event"].set)
            thread.join(30)
            loop.close()


def make_client(app):
    """A client for one-off requests."""
    return Client(app, TestClient(app, raise_server_exceptions=False,
                                  follow_redirects=False))


@contextmanager
def open_client(app):
    """A client whose requests share one server instance (one event loop) for
    the whole block, for tests that issue overlapping requests."""
    with TestClient(app, raise_server_exceptions=False, follow_redirects=False) as tc:
        yield Client(app, tc)
