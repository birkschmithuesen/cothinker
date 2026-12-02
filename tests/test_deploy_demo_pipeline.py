"""The zero-key demo end to end, without Docker: the replay engine, the real
consumer with the recorded answers and the real stage, started with the
same command lines `deploy/launch.py` builds for the compose services.
The compose-level run of the same thing is the CI job `demo`."""
from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

from deploy import launch
from deploy.replay_stt import DEFAULT_MEETING, load_meeting, serve_lines

TOKEN = "pipeline-test-token"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _swap(argv: list[str], flag: str, value: str) -> list[str]:
    argv = list(argv)
    argv[argv.index(flag) + 1] = value
    return argv


def _parts(port: int) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/parts?t={TOKEN}", timeout=5) as r:
        return json.loads(r.read())


def _scripted(action: str) -> set:
    out = set()
    for line in load_meeting(DEFAULT_MEETING):
        for item in (line.get("agent") or {}).get("buehne", []):
            if item["action"] == action:
                out.add(item["text"])
    return out


def test_the_invented_meeting_fills_the_stage_through_the_real_pipeline(tmp_path):
    stt = serve_lines(load_meeting(DEFAULT_MEETING), host="127.0.0.1", port=0, speed=8.0)
    procs = []
    base = {k: v for k, v in os.environ.items() if not k.startswith(("COTHINKER_", "FAKE_WORKER"))}
    try:
        argv, env = launch.consumer(base, tmp_path / "data")
        argv = _swap(argv, "--stt", f"http://127.0.0.1:{stt.server_address[1]}")
        procs.append(subprocess.Popen(argv + ["--pause", "0.5"], env=env, cwd=launch.REPO,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        port = _free_port()
        argv, env, _banner = launch.stage(dict(base, STAGE_TOKEN=TOKEN), tmp_path / "data")
        procs.append(subprocess.Popen(_swap(_swap(argv, "--port", str(port)), "--host", "127.0.0.1"),
                                      env=env, cwd=launch.REPO,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        first, last = None, {}
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                last = _parts(port)
            except OSError:
                time.sleep(0.5)
                continue
            first = first or last["mark"]
            if last.get("decisions") and last.get("mirror") and last.get("headline"):
                break
            time.sleep(0.5)
    finally:
        for p in procs:
            p.send_signal(signal.SIGTERM)
        for p in procs:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()
        stt.shutdown()
        stt.server_close()
    assert last.get("headline") in _scripted("headline"), last
    assert last.get("mirror") in _scripted("mirror"), last
    assert last["mark"] != first
    pointer = Path(tmp_path / "data" / "run" / "session.path")
    assert pointer.is_file(), "the contract service follows this pointer"
