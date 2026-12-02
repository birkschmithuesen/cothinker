"""gateway/api_worker.py: the meeting's main turn over the Agent API
(ADR 0005), unit-level and through the real consumer."""
from __future__ import annotations

import http.server
import io
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import api_worker  # noqa: E402
from fake_openai import MARKER  # noqa: E402

from shared.agent import FakeAgentPort  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
API_WORKER = REPO / "gateway" / "api_worker.py"


def _run(lines: list[dict], environ: dict, port=None) -> tuple[int, list[dict]]:
    stdin = io.StringIO("".join(json.dumps(m) + "\n" for m in lines))
    stdout = io.StringIO()
    code = api_worker.main(["--session-id", "s1", "--model", "ignored"], environ=environ,
                           stdin=stdin, stdout=stdout,
                           port_factory=lambda url, key: port or FakeAgentPort())
    return code, [json.loads(z) for z in stdout.getvalue().splitlines()]


ENV = {"COTHINKER_AGENT_URL": "http://agent:8642", "API_SERVER_KEY": "k" * 16}


def test_ready_then_one_result_per_turn_with_the_agents_reply():
    code, out = _run([{"type": "turn", "id": "t1", "prompt": "hello"},
                      {"type": "other"},
                      {"type": "turn", "id": "t2", "prompt": "again"}], ENV)
    assert code == 0
    assert out[0] == {"type": "ready", "session_id": "s1"}
    results = [m for m in out if m["type"] == "result"]
    assert [(r["id"], r["ok"], r["failed"], r["final"]) for r in results] == [
        ("t1", True, False, "hello"), ("t2", True, False, "again")]


def test_the_main_turn_keeps_one_agent_session():
    port = FakeAgentPort()
    _run([{"type": "turn", "id": f"t{i}", "prompt": "x"} for i in range(3)], ENV, port)
    assert len(port.opened) == 1


@pytest.mark.parametrize("environ", [
    {"API_SERVER_KEY": "k" * 16},
    {"COTHINKER_AGENT_URL": "http://agent:8642"},
    {"COTHINKER_AGENT_URL": "http://agent:8642", "COTHINKER_AGENT_KEY_ENV": "OTHER_KEY",
     "API_SERVER_KEY": "k" * 16},
])
def test_without_url_or_key_it_refuses_naming_variables_only(environ):
    code, out = _run([], environ)
    assert code == 2
    assert out[0]["type"] == "log" and out[0]["level"] == "error"
    assert "COTHINKER_AGENT_URL" in out[0]["text"]
    assert "k" * 16 not in out[0]["text"]


def test_a_failed_turn_is_a_failed_result_not_a_crash():
    port = FakeAgentPort()
    from shared.agent import Event
    port.script("x", [Event(kind="failed", reason="run.failed")])
    _code, out = _run([{"type": "turn", "id": "t1", "prompt": "x"}], ENV, port)
    [result] = [m for m in out if m["type"] == "result"]
    assert result["ok"] is False and result["failed"] is True
    assert "agent turn failed" in result["error"]


# ---------------------------------------------------- through the real consumer
def _fake_hermes(reply: str):
    """A Hermes API server double: `/api/sessions` + `/chat/stream` SSE."""
    seen = {"auth": [], "turns": 0}
    sse = ("event: assistant.delta\n"
           f"data: {json.dumps({'delta': reply})}\n\n"
           "event: run.completed\n"
           'data: {"usage": {"input_tokens": 1}}\n\n').encode("utf-8")

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            self.rfile.read(length)
            seen["auth"].append(self.headers.get("Authorization"))
            if self.path.endswith("/chat/stream"):
                seen["turns"] += 1
                body, ctype = sse, "text/event-stream"
            else:
                body, ctype = json.dumps({"session": {"id": "sess-1"}}).encode(), "application/json"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, seen


def test_a_stage_proposal_comes_through_the_agent_api_into_the_stage_file(tmp_path):
    from consumer_harness import run_consumer
    reply = "```json\n" + json.dumps({"buehne": [{"action": "mirror", "text": MARKER}]}) + "\n```"
    server, seen = _fake_hermes(reply)
    try:
        run = run_consumer(
            tmp_path, finals=["We plan the reading weekend."],
            extra_args=["--worker-command", f"{sys.executable} {API_WORKER}"],
            env_extra={"COTHINKER_AGENT_URL": f"http://127.0.0.1:{server.server_address[1]}",
                       "API_SERVER_KEY": "ci-key-0123456789"},
            until=lambda sd: MARKER in (sd / "buehne.json").read_text(encoding="utf-8"))
    finally:
        server.shutdown()
        server.server_close()
    assert run.returncode == 0 and not run.timed_out, run.log
    assert (run.stage_json or {}).get("mirror") == MARKER
    assert seen["turns"] >= 1
    assert set(seen["auth"]) == {"Bearer ci-key-0123456789"}
