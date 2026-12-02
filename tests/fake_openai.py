"""Fake OpenAI-compatible chat completions server, for the CI job
`agent-fake-llm` (no real key, no network).

Every chat completion answers with `REPLY`: the fenced JSON reply the
consumer files, carrying one stage proposal whose text is `MARKER`. The
recorded demo answers (`deploy/demo/meeting.jsonl`) never contain
`MARKER`, so `MARKER` on the stage proves the proposal came through the
Hermes agent and this server, not from the fake worker.

    GET  /v1/models                -> one model, `fake-model`
    POST /v1/chat/completions      -> `REPLY`, streamed when `"stream": true`
    GET  /requests                 -> {"chat_completions": n}

The `/v1` prefix is optional on every route.

    python3 tests/fake_openai.py --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MARKER = "Proposal through the agent API"
MODEL = "fake-model"
REPLY = "```json\n" + json.dumps({
    "verlauf": ["The agent API answered."],
    "buehne": [{"action": "mirror", "text": MARKER}],
}) + "\n```"


class Counter:
    def __init__(self) -> None:
        self.n = 0
        self.lock = threading.Lock()

    def add(self) -> None:
        with self.lock:
            self.n += 1


def _completion(model: str) -> dict:
    return {"id": "chatcmpl-fake", "object": "chat.completion", "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": REPLY}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


def _chunks(model: str) -> list[dict]:
    base = {"id": "chatcmpl-fake", "object": "chat.completion.chunk",
            "created": int(time.time()), "model": model}
    return [
        {**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": REPLY},
                              "finish_reason": None}]},
        {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}},
    ]


def make_handler(counter: Counter):
    class Handler(BaseHTTPRequestHandler):
        def _route(self) -> str:
            path = self.path.split("?", 1)[0]
            return path[len("/v1"):] if path.startswith("/v1/") else path

        def _json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            route = self._route()
            if route == "/models":
                return self._json(200, {"object": "list",
                                        "data": [{"id": MODEL, "object": "model", "owned_by": "fake"}]})
            if route == "/requests":
                return self._json(200, {"chat_completions": counter.n})
            return self._json(404, {"error": {"message": "not found"}})

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                body = {}
            if self._route() != "/chat/completions":
                return self._json(404, {"error": {"message": "not found"}})
            counter.add()
            model = str(body.get("model") or MODEL)
            if not body.get("stream"):
                return self._json(200, _completion(model))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for chunk in _chunks(model):
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode("utf-8"))
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

        def log_message(self, *args):
            pass

    return Handler


def serve(host: str, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(Counter()))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True, name="fake-openai").start()
    return server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tests/fake_openai.py")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args(argv)
    serve(a.host, a.port)
    print(f"fake OpenAI-compatible server on {a.host}:{a.port}", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
