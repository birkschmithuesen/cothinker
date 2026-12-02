"""tests/fake_openai.py, the CI job `agent-fake-llm`'s model double."""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fake_openai import MARKER, MODEL, REPLY, serve  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def url():
    server = serve("127.0.0.1", 0)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def _post(url: str, body: dict) -> bytes:
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.read()


def _get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read())


def test_a_plain_completion_answers_the_reply(url):
    out = json.loads(_post(url + "/v1/chat/completions",
                           {"model": "m", "messages": [{"role": "user", "content": "hi"}]}))
    assert out["choices"][0]["message"]["content"] == REPLY
    assert out["choices"][0]["finish_reason"] == "stop"


def test_a_streamed_completion_reassembles_to_the_reply_and_ends_done(url):
    raw = _post(url + "/chat/completions", {"model": "m", "stream": True, "messages": []}).decode()
    datas = [line[len("data: "):] for line in raw.splitlines() if line.startswith("data: ")]
    assert datas[-1] == "[DONE]"
    text = "".join(json.loads(d)["choices"][0]["delta"].get("content", "") for d in datas[:-1])
    assert text == REPLY


def test_models_and_the_request_counter(url):
    assert _get(url + "/v1/models")["data"][0]["id"] == MODEL
    assert _get(url + "/requests") == {"chat_completions": 0}
    _post(url + "/v1/chat/completions", {"messages": []})
    assert _get(url + "/requests") == {"chat_completions": 1}


def test_the_reply_is_a_stage_proposal_the_demo_never_makes():
    body = json.loads(REPLY[len("```json\n"):-len("\n```")])
    assert body["buehne"] == [{"action": "mirror", "text": MARKER}]
    meeting = (REPO / "deploy" / "demo" / "meeting.jsonl").read_text(encoding="utf-8")
    assert MARKER not in meeting
