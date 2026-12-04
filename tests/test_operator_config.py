"""The operator's configuration report (`--config-from-env`): per group
whether it is configured, never a value -- checked with a sentinel secret in
every variable of the stack, across the status, the push channel, the
served console files and the process's own log output."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from fastapi.testclient import TestClient

from shared.stack_config import VARS
from surfaces.operator.__main__ import build_fixture_app, mount_console

REPO = Path(__file__).resolve().parents[1]
CONSOLE = REPO / "surfaces" / "operator_console"
TOKEN = "operator-config-test-token"
SENTINEL = "sentinel-secret-4711"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def _environ() -> dict:
    env = {v.name: SENTINEL for v in VARS}
    env.update(COTHINKER_AGENT="api", STT_ENGINE="speechmatics-eu")
    return env


def _client() -> TestClient:
    return TestClient(mount_console(build_fixture_app(TOKEN, environ=_environ()), CONSOLE))


def test_status_reports_every_group_and_no_value():
    with _client() as client:
        r = client.get("/operator/status", headers=AUTH)
    assert r.status_code == 200
    config = {g["name"]: g["state"] for g in r.json()["config"]}
    assert config == {"agent": "configured", "stt": "configured", "call": "configured",
                      "tokens": "configured"}
    assert SENTINEL not in r.text


def test_without_the_flag_the_status_has_no_config_report():
    with TestClient(build_fixture_app(TOKEN)) as client:
        assert client.get("/operator/status", headers=AUTH).json()["config"] == []


def test_the_console_is_served_same_origin_and_carries_no_value():
    with _client() as client:
        page = client.get("/console/index.html")
        views = client.get("/console/views.js")
    assert page.status_code == 200 and 'data-panel="config"' in page.text
    assert views.status_code == 200
    assert SENTINEL not in page.text + views.text


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_the_running_process_never_prints_or_pushes_a_value(tmp_path):
    token_file = tmp_path / "token"
    token_file.write_text(TOKEN)
    port = _free_port()
    env = dict(os.environ, **_environ(), PYTHONPATH=str(REPO))
    proc = subprocess.Popen(
        [sys.executable, "-m", "surfaces.operator", "--fixtures", "--config-from-env",
         "--console-dir", str(CONSOLE), "--token-file", str(token_file),
         "--host", "127.0.0.1", "--port", str(port)],
        cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        body, event = "", ""
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not body:
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{port}/operator/status", headers=AUTH)
                with urllib.request.urlopen(req, timeout=5) as r:
                    body = r.read().decode()
            except OSError:
                time.sleep(0.3)
        req = urllib.request.Request(f"http://127.0.0.1:{port}/operator/events", headers=AUTH)
        with urllib.request.urlopen(req, timeout=10) as r:
            while "data:" not in event:
                event += r.readline().decode()
    finally:
        proc.terminate()
        log, _ = proc.communicate(timeout=20)
    assert json.loads(body)["config"], body
    assert '"config"' in event
    assert SENTINEL not in body + event + log
