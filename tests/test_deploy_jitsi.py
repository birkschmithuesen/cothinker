"""Profile jitsi, the Python half: the meeting page launcher and session
endpoint, and the listen-only tap launcher (deploy/launch.py). The
compose half (images, `docker compose --profile jitsi config`) is the CI
job `profiles`."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from deploy import launch
from deploy.launch import Refused, main

REPO = Path(__file__).resolve().parents[1]
SENTINEL = "sentinel-secret-4711"
CALL = {"JITSI_JWT_SECRET": SENTINEL, "MEETING_TOKEN": "meet-tok",
        "JITSI_PUBLIC_URL": "https://meet.example.org", "MEETING_ROOM": "riverside"}


def test_the_meeting_page_needs_its_secret_and_token():
    with pytest.raises(Refused, match="needs JITSI_JWT_SECRET, MEETING_TOKEN"):
        launch.meeting({})


def test_the_meeting_launcher_maps_env_onto_the_session_endpoint():
    argv, env, banner = launch.meeting(CALL, token_factory=lambda: "throwaway")
    assert argv[1].endswith("demo/session_server.py")
    assert (env["DEMO_TOKEN"], env["DEMO_DOMAIN"], env["DEMO_ROOM"]) == (
        "meet-tok", "meet.example.org", "riverside")
    assert env["STAGE_TOKEN"] == "throwaway"
    assert env["DEMO_SESSION_HOST"] == "0.0.0.0" and env["DEMO_SESSION_PORT"] == "8094"
    assert banner == "Meeting page: http://localhost:8094/meeting/?t=meet-tok"
    assert SENTINEL not in banner


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _session_server(extra: dict):
    port = _free_port()
    _argv, meeting_env, _banner = launch.meeting(CALL, token_factory=lambda: "s")
    env = dict(os.environ)
    env.update(meeting_env)
    env.update(extra, DEMO_SESSION_HOST="127.0.0.1", DEMO_SESSION_PORT=str(port))
    proc = subprocess.Popen([sys.executable, str(REPO / "demo" / "session_server.py")],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(base + "/api/session", timeout=2)
        except urllib.error.HTTPError:
            break                                   # up: 404 for a missing token
        except OSError:
            time.sleep(0.1)
    return proc, base


def _status(url: str) -> int:
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def test_the_session_endpoint_serves_the_page_and_answers_beside_it():
    proc, base = _session_server({})
    try:
        with urllib.request.urlopen(base + "/meeting/", timeout=5) as r:
            assert "api/session" in r.read().decode()
        with urllib.request.urlopen(base + "/meeting/api/session?t=meet-tok&name=Ada", timeout=5) as r:
            body = json.loads(r.read())
        assert body["domain"] == "meet.example.org" and body["room"] == "riverside"
        assert _status(base + "/meeting/api/session?t=wrong&name=Ada") == 404
    finally:
        proc.terminate()
        _out, err = proc.communicate(timeout=10)
    assert "meet-tok" not in err and SENTINEL not in err


def test_without_a_page_file_the_meeting_path_is_not_served():
    proc, base = _session_server({"DEMO_PAGE_FILE": ""})
    try:
        assert _status(base + "/meeting/") == 404
        assert _status(base + "/api/session?t=meet-tok&name=Ada") == 200
    finally:
        proc.terminate()
        proc.communicate(timeout=10)


def test_the_tap_refuses_the_replay_engine():
    with pytest.raises(Refused, match="needs STT_ENGINE=speechmatics-eu or whisper-local"):
        launch.tap(dict(CALL, STT_ENGINE="replay"), Path("/tmp/p"))
    with pytest.raises(Refused, match="needs STT_ENGINE"):
        launch.tap(CALL, Path("/tmp/p"))


def test_the_tap_joins_as_robo_with_the_url_in_the_environment_only(tmp_path):
    chromium, argv, env = launch.tap(dict(CALL, STT_ENGINE="speechmatics-eu"), tmp_path)
    assert chromium[0] == "chromium" and "--no-sandbox" in chromium
    assert "--remote-debugging-port=9223" in chromium
    assert argv[1:3] == ["-m", "fundusapps.bbb_tap"]
    assert argv[argv.index("--pcm") + 1] == "tcp:127.0.0.1:5053"
    assert env["BBB_JOIN_URL"].startswith("https://meet.example.org/riverside?jwt=")
    assert not any("jwt=" in a for a in chromium + argv)


def test_main_starts_the_browser_before_the_tap(tmp_path):
    order = []
    code = main(["tap", "--token-dir", str(tmp_path)], dict(CALL, STT_ENGINE="whisper-local"),
                run=lambda a, e: order.append(("tap", a[2])),
                start_browser=lambda a: order.append(("browser", a[0])))
    assert code == 0
    assert order == [("browser", "chromium"), ("tap", "fundusapps.bbb_tap")]
