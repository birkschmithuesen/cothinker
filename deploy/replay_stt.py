"""The `replay` STT engine (ADR 0028): an invented meeting on the STT API wire.

Serves the same two routes the consumer and the operator read from a real
STT server (`stt/fundusapps/stt_server/app.py`):

    GET /events   SSE, one `final` per meeting line, at the line's `t_end`
                  (divided by `--speed`) counted from the first connection
    GET /status   {"engine": "replay", "finals_total": n, "finals_delivered": k}

No audio, no key, no outbound connection. A line already delivered to one
connection is never sent again to a later one: a consumer that reconnects
must not file the same utterance twice (a real STT server does not replay
either).

The meeting file is JSON lines of `{"t_start", "t_end", "speaker", "text"}`
(the shape of `tests/fixtures/reflect_meeting.jsonl`); other keys are
ignored here (`agent` is read by `tests/fake_worker.py`).

No existing piece serves this: `demo/acceptance/replay.py`'s `_server` binds
loopback only and replays from the start on every connection, and importing
that module pulls the acceptance tooling (jiwer, PyYAML) into the runtime.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RECOGNIZER_ID = "replay"
DEFAULT_MEETING = Path(__file__).resolve().parent / "demo" / "meeting.jsonl"
KEEPALIVE_S = 15.0


def check_lines(lines: list) -> list[dict]:
    """The meeting lines, validated: numbers for `t_start`/`t_end`,
    `t_start <= t_end`, `t_start` never going back, a non-empty `speaker`
    and `text`. Raises ValueError naming the first bad line (1-based)."""
    last_start = 0.0
    out = []
    for n, line in enumerate(lines, start=1):
        if not isinstance(line, dict):
            raise ValueError(f"meeting line {n}: not an object")
        t_start, t_end = line.get("t_start"), line.get("t_end")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                   for v in (t_start, t_end)):
            raise ValueError(f"meeting line {n}: t_start/t_end must be numbers")
        if t_start > t_end:
            raise ValueError(f"meeting line {n}: t_start after t_end")
        if t_start < last_start:
            raise ValueError(f"meeting line {n}: t_start goes back")
        for key in ("speaker", "text"):
            if not isinstance(line.get(key), str) or not line[key].strip():
                raise ValueError(f"meeting line {n}: empty {key}")
        last_start = float(t_start)
        out.append(line)
    return out


def load_meeting(path: str | Path) -> list[dict]:
    lines = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if raw.strip():
            lines.append(json.loads(raw))
    return check_lines(lines)


def wire_final(line: dict, index: int, timestamp: float) -> dict:
    """One meeting line as a `final` on the STT wire (`shared/stt.py`)."""
    return {"type": "final", "recognizer_id": RECOGNIZER_ID,
            "timestamp": timestamp, "text": line["text"],
            "turn_id": f"r{index + 1}", "t_start": float(line["t_start"]),
            "t_end": float(line["t_end"]), "speaker": line["speaker"],
            "backend": "replay"}


class Timeline:
    """The shared clock of one replay: starts at the first connection and
    remembers how many lines any connection has delivered."""

    def __init__(self, lines: list[dict], speed: float = 1.0,
                 clock=time.monotonic) -> None:
        if speed <= 0:
            raise ValueError("speed must be positive")
        self.lines = lines
        self.speed = speed
        self._clock = clock
        self._t0: float | None = None
        self._delivered = 0
        self._lock = threading.Lock()

    def start(self) -> tuple[float, int]:
        """`(t0, first index this connection sends)`."""
        with self._lock:
            if self._t0 is None:
                self._t0 = self._clock()
            return self._t0, self._delivered

    def delivered(self, index: int) -> None:
        with self._lock:
            self._delivered = max(self._delivered, index + 1)

    def due_at(self, t0: float, index: int) -> float:
        return t0 + float(self.lines[index]["t_end"]) / self.speed

    def status(self) -> dict:
        with self._lock:
            return {"engine": "replay", "finals_total": len(self.lines),
                    "finals_delivered": self._delivered}


def make_handler(timeline: Timeline, stop: threading.Event, hold_open: bool):
    class Handler(BaseHTTPRequestHandler):
        def _json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            if self.path == "/status":
                return self._json(200, timeline.status())
            if self.path != "/events":
                return self._json(404, {"detail": "not found"})
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            t0, first = timeline.start()
            try:
                for i in range(first, len(timeline.lines)):
                    wait = timeline.due_at(t0, i) - timeline._clock()
                    if stop.wait(max(0.0, wait)):
                        return
                    ev = wire_final(timeline.lines[i], i, time.time())
                    self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    timeline.delivered(i)
                while hold_open and not stop.wait(KEEPALIVE_S):
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
            except OSError:
                pass

        def log_message(self, *args):
            pass

    return Handler


def serve_lines(lines: list, *, host: str, port: int, speed: float = 1.0,
                hold_open: bool = True) -> ThreadingHTTPServer:
    """Starts the replay server on a daemon thread and returns it;
    `server.shutdown()` stops it, `server.timeline` is its clock."""
    timeline = Timeline(check_lines(list(lines)), speed=speed)
    stop = threading.Event()
    server = ThreadingHTTPServer((host, port), make_handler(timeline, stop, hold_open))
    server.daemon_threads = True
    server.timeline = timeline
    original_shutdown = server.shutdown

    def shutdown() -> None:
        stop.set()
        original_shutdown()

    server.shutdown = shutdown
    threading.Thread(target=server.serve_forever, daemon=True, name="replay-stt").start()
    return server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m deploy.replay_stt")
    ap.add_argument("--meeting", default=str(DEFAULT_MEETING))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5051)
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args(argv)
    lines = load_meeting(a.meeting)
    server = serve_lines(lines, host=a.host, port=a.port, speed=a.speed)
    print(f"replay engine: {len(lines)} lines, listening on {a.host}:{a.port}", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
