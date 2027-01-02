"""The real start of the server stops on a signal while /events is open.

The event stream never ends by itself, and consumers and operator tabs keep it
open for as long as the server runs. The server is started as a subprocess the
way `python -m fundusapps.stt_server` starts it, with audio coming in over
`tcp:` and a fake recogniser in place of a speech provider.
"""
import contextlib
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

STT_ROOT = Path(__file__).resolve().parents[3]

# The real `__main__`, with the recogniser swapped for one that only counts the
# bytes it is handed.
LAUNCHER = """
import runpy
import signal
import sys

from fundusapps.stt_server.backends import BACKENDS
from fundusapps.stt_server.backends.base import RecognizerBackend


class CountingBackend(RecognizerBackend):
    @classmethod
    def from_args(cls, event_bus, args):
        return cls(event_bus)

    def wants_streaming(self):
        return True

    def process_chunk(self, audio, recognizer_id, turn_id=None):
        with open("forwarded.log", "a") as log:
            log.write(f"{audio.nbytes}\\n")
        return iter(())

    def close(self):
        pass


BACKENDS["vosk"] = CountingBackend
# As in a terminal: a test runner started in the background ignores SIGINT.
signal.signal(signal.SIGINT, signal.default_int_handler)
sys.argv[0] = "stt_server"
runpy.run_module("fundusapps.stt_server", run_name="__main__")
"""


def _can_bind(host):
    with socket.socket() as probe:
        try:
            probe.bind((host, 0))
        except OSError:
            return False
    return True


def _free_port(host):
    with socket.socket() as probe:
        probe.bind((host, 0))
        return probe.getsockname()[1]


def _connect_when_up(host, port, process, output):
    deadline = time.monotonic() + 30
    while True:
        try:
            return socket.create_connection((host, port), timeout=5)
        except OSError:
            if process.poll() is not None or time.monotonic() > deadline:
                pytest.fail(f"nothing listens on {host}:{port}\n{output.read_text()}")
            time.sleep(0.05)


def _forwarded(log):
    return sum(map(int, log.read_text().split())) if log.exists() else 0


def _feed(connection, stop):
    while not stop.is_set():
        try:
            connection.sendall(bytes(8192))
        except OSError:
            return
        time.sleep(0.05)


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGINT],
                         ids=["SIGTERM", "SIGINT"])
def test_server_exits_on_signal_while_events_is_open(signum, tmp_path):
    # Not the default address where the machine offers a second one (Linux
    # does), so that a --host which never reaches the server is noticed.
    host = "127.0.0.2" if _can_bind("127.0.0.2") else "127.0.0.1"
    port = _free_port(host)
    audio_port = _free_port("127.0.0.1")
    output = tmp_path / "server.out"
    forwarded = tmp_path / "forwarded.log"

    with output.open("w") as out:
        process = subprocess.Popen(
            [sys.executable, "-c", LAUNCHER,
             "--host", host, "--port", str(port),
             "--audio_devices", f"tcp:127.0.0.1:{audio_port}",
             "--sample_rates", "16000",
             "--log_folder", "logs",
             "vosk", "--kg-url", ""],
            cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(STT_ROOT)},
            stdout=out, stderr=subprocess.STDOUT)

    stop_feeding = threading.Event()
    feeder = None
    try:
        with contextlib.closing(
                _connect_when_up(host, port, process, output)) as events:
            if host != "127.0.0.1":
                with pytest.raises(OSError):
                    socket.create_connection(("127.0.0.1", port), timeout=5).close()
            events.sendall(b"GET /events HTTP/1.1\r\nHost: stt\r\n\r\n")
            assert events.recv(4096).startswith(b"HTTP/1.1 200")

            with contextlib.closing(
                    _connect_when_up("127.0.0.1", audio_port, process, output)) as audio:
                feeder = threading.Thread(target=_feed, args=(audio, stop_feeding),
                                          daemon=True)
                feeder.start()
                deadline = time.monotonic() + 10
                while not _forwarded(forwarded):
                    assert time.monotonic() < deadline, output.read_text()
                    time.sleep(0.05)

                process.send_signal(signum)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    before = _forwarded(forwarded)
                    time.sleep(1)
                    pytest.fail(
                        f"still running 5 s after {signum.name}; audio forwarded "
                        f"to the recogniser in the following second: "
                        f"{_forwarded(forwarded) - before} bytes\n{output.read_text()}")

                # The audio input went with the process.
                feeder.join(timeout=5)
                assert not feeder.is_alive()
    finally:
        stop_feeding.set()
        if process.poll() is None:
            process.kill()
            process.wait()
