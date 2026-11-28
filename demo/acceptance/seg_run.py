# demo/acceptance/seg_run.py
"""Segmentation baseline harness: one clip through a SECOND STT instance.

Starts its own `fundusapps.stt_server` (speechmatics-rt) on a private port
pair, decodes the clip (optionally with seeded packet gaps) to a temp WAV,
feeds it in real time through the tap's tcp: input, collects the `final`
events from `GET /events` until `POST_FEED_COLLECT_S` after the feed ends,
and appends ONE numeric JSON line to `--out`. One `final` event is one
transcript line, so the event text is scored directly.

The live STT is never touched: the ports of the running demo are refused and
only the child this harness started is stopped.

usage: python -m demo.acceptance.seg_run --stt-python PY --port P --pcm-port Q
         --eou S --max-delay S --clip FILE --ref FILE --out JSONL
         [--gaps PROFILE --seed N] [--repeat N] [--label NAME] [--private]
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import wave
from pathlib import Path

if __package__ in (None, ""):  # direct script run
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from demo.acceptance import audio, segmentation  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
STT_DIR = REPO / "stt"
BASELINE = Path(__file__).resolve().parent / "baseline.yaml"

# Live demo ports (demo/demo.sh PORT_RE): STT HTTP and STT PCM input.
LIVE_STT_PORT = 5051
LIVE_PCM_PORT = 5053
# Protocol constant, not a threshold: how long finals are still collected
# after the feed ended, so the last utterance can close.
POST_FEED_COLLECT_S = 10.0
# Bounded wait for the second instance to answer on its port.
STARTUP_WAIT_S = 120.0
STOP_GRACE_S = 10.0
COLLECTOR_JOIN_S = 5.0
# Must exceed the 15 s SSE keep-alive in stt/fundusapps/stt_server/app.py: /events sends
# its first bytes only with the first event or that keep-alive.
CONNECT_WAIT_S = 20.0
# Silent-stream bound of the SSE read; a timeout fails the run (never a partial score).
SSE_READ_TIMEOUT_S = 60.0
RATE = 16000
GENERIC_LABEL = "clip"


def result_line(*, label: str, eou: float, max_delay: float, gaps, seed, minutes: float,
                finals: list[str], ref_text: str, repeat: int | None = None) -> dict:
    """Metadata plus the numbers of `score_clip`; never any text."""
    line = {"label": label, "eou": eou, "max_delay": max_delay, "gaps": gaps,
            "seed": seed, "minutes": minutes, "repeat": repeat}
    line.update(segmentation.score_clip(ref_text, finals))
    return line


def sse_final_texts(stream):
    """Yield the non-empty `text` of every `final` event of an SSE byte stream."""
    for raw in stream:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        try:
            ev = json.loads(line[5:].strip())
        except ValueError:
            continue
        if isinstance(ev, dict) and ev.get("type") == "final":
            text = str(ev.get("text", "")).strip()
            if text:
                yield text


def stt_command(stt_python: str, *, port: int, eou: float, max_delay: float,
                pcm_port: int | None = None, log_folder: str | None = None) -> list[str]:
    cmd = [stt_python, "-m", "fundusapps.stt_server", "--host", "127.0.0.1", "--port", str(port)]
    if log_folder is not None:  # never the default under stt/: that is the live STT log
        cmd.append(f"--log_folder={log_folder}")
    if pcm_port is not None:  # the .env of stt/ wins over the environment
        # One token: `--audio_devices` is nargs='+' and would swallow the backend name.
        cmd.append(f"--audio_devices=tcp:127.0.0.1:{pcm_port}")
    return cmd + ["speechmatics-rt", "--language", "de", "--max-delay", str(max_delay),
                  "--eou-silence", str(eou), "--max-speakers", "10"]


def _inside_repo(p: Path) -> bool:
    try:
        p.resolve().relative_to(REPO)
        return True
    except ValueError:
        return False


def _wait_port(port: int, child, deadline_s: float) -> bool:
    end = time.monotonic() + deadline_s
    while time.monotonic() < end:
        if child.poll() is not None:
            return False
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def _stop(child) -> None:
    if child.poll() is not None:
        return
    child.terminate()
    try:
        child.wait(timeout=STOP_GRACE_S)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


def _prepare_wav(clip: Path, gaps, seed, ffmpeg: str, out: Path) -> float:
    """Decode to 16 kHz mono s16, inject gaps, write `out`; -> minutes."""
    from demo.acceptance import e2e
    with tempfile.TemporaryDirectory() as td:
        pcm = e2e._normalize_wav(clip, ffmpeg, Path(td) / "norm.wav", quiet=True,
                                  rate=RATE)
    if gaps:
        import yaml
        entry = yaml.safe_load(BASELINE.read_text(encoding="utf-8"))["gap_profiles"][gaps]
        pcm = audio.inject_gaps(pcm, RATE, audio.GapProfile.from_baseline(entry), seed)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return len(pcm) / 2 / RATE / 60.0


class Collector:
    """Collects `final` texts from an SSE stream; never hides a truncation.

    `settled` is set once the connection is up or has failed; `connected`
    tells which. `done` is set when the collector ends. `errors` holds the
    exception type name if the stream broke or ended before `stop` was set.
    """

    def __init__(self, open_stream):
        self.open_stream = open_stream
        self.finals: list[str] = []
        self.stop = threading.Event()
        self.connected = threading.Event()
        self.settled = threading.Event()
        self.done = threading.Event()
        self.errors: list[str] = []

    def run(self) -> None:
        try:
            with self.open_stream() as resp:
                self.connected.set()
                self.settled.set()
                for text in sse_final_texts(resp):
                    self.finals.append(text)
                    if self.stop.is_set():
                        break
                else:
                    if not self.stop.is_set():
                        self.errors.append("StreamEnded")
        except OSError as e:  # includes the read timeout
            if not self.stop.is_set():
                self.errors.append(type(e).__name__)
        finally:
            self.settled.set()
            self.done.set()

    def check(self) -> None:
        """Raise unless the collection is complete enough to score."""
        if not self.connected.is_set():
            raise RuntimeError("SSE connection was not established")
        if self.errors:
            raise RuntimeError(f"collection truncated ({self.errors[0]})")
        if not self.finals:
            raise RuntimeError("no final events collected")


def _port_in_use(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1.0):
            return True
    except OSError:
        return False


def stt_env(base: dict, port: int, pcm_port: int) -> dict:
    """Environment of the second STT instance: the host, port, PCM source and sample
    rate its config requires (a scratch checkout has no stt/.env to supply them)."""
    env = dict(base)
    env["STT_HOST"] = "127.0.0.1"
    env["STT_PORT"] = str(port)
    env["SST_AUDIO_DEVICES"] = f"tcp:127.0.0.1:{pcm_port}"
    env["STT_AUDIO_DEVICES_SR"] = str(RATE)
    return env


def _run(a) -> dict:
    ref_text = Path(a.ref).read_text(encoding="utf-8")
    env = stt_env(dict(os.environ), a.port, a.pcm_port)
    with tempfile.TemporaryDirectory() as td:
        # Decode and validate the clip before the (paid) child is started.
        wav = Path(td) / "feed.wav"
        minutes = _prepare_wav(Path(a.clip), a.gaps, a.seed, a.ffmpeg, wav)
        child = subprocess.Popen(
            stt_command(a.stt_python, port=a.port, eou=a.eou, max_delay=a.max_delay,
                        pcm_port=a.pcm_port, log_folder=str(Path(td) / "log")),
            cwd=str(STT_DIR), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        col = Collector(lambda: urllib.request.urlopen(
            f"http://127.0.0.1:{a.port}/events", timeout=SSE_READ_TIMEOUT_S))
        try:
            if not _wait_port(a.port, child, STARTUP_WAIT_S):
                raise RuntimeError("second STT instance did not answer on its port in time")
            threading.Thread(target=col.run, daemon=True).start()
            col.settled.wait(CONNECT_WAIT_S)
            if not col.connected.is_set():
                raise RuntimeError("SSE connection was not established")
            feed = [a.stt_python, "-m", "fundusapps.bbb_tap.feed_wav", str(wav),
                    "--pcm", f"tcp:127.0.0.1:{a.pcm_port}"]
            rc = subprocess.run(feed, cwd=str(STT_DIR), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL).returncode
            if rc != 0:
                raise RuntimeError(f"feed_wav failed (exit {rc})")
            col.done.wait(POST_FEED_COLLECT_S)  # returns early if the collector died
            col.stop.set()
        finally:
            col.stop.set()
            _stop(child)
            col.done.wait(COLLECTOR_JOIN_S)
    col.check()
    label = a.label or (GENERIC_LABEL if a.private else Path(a.clip).stem)
    return result_line(label=label, eou=a.eou, max_delay=a.max_delay, gaps=a.gaps,
                       seed=a.seed, minutes=minutes, repeat=a.repeat, finals=list(col.finals), ref_text=ref_text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stt-python", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--pcm-port", type=int, required=True)
    ap.add_argument("--eou", type=float, required=True)
    ap.add_argument("--max-delay", type=float, required=True)
    ap.add_argument("--clip", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--gaps")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--repeat", type=int,
                    help="repeat number of this config (>=1); written to the line")
    ap.add_argument("--label")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--private", action="store_true",
                    help="clip/ref may be outside the repo; only numbers are written")
    a = ap.parse_args(argv)
    if a.port == LIVE_STT_PORT or a.pcm_port == LIVE_PCM_PORT:
        print("refused: that is a live demo port", file=sys.stderr)
        return 2
    if a.repeat is not None and a.repeat < 1:
        print("--repeat must be >= 1", file=sys.stderr)
        return 2
    if a.gaps and a.seed is None:
        print("--gaps needs --seed", file=sys.stderr)
        return 2
    if not a.private and not (_inside_repo(Path(a.clip)) and _inside_repo(Path(a.ref))):
        print("--clip/--ref must be inside the repo unless --private", file=sys.stderr)
        return 2
    for port in (a.port, a.pcm_port):
        if _port_in_use(port):
            print("refused: a port is already in use (never talk to a foreign instance)",
                  file=sys.stderr)
            return 2
    try:
        line = _run(a)
    except (RuntimeError, OSError, subprocess.CalledProcessError, KeyError) as e:
        # The harness's own RuntimeErrors carry no path or text, so their message is
        # shown (not in --private mode). Anything else: type only, a message could
        # carry a private path.
        if type(e) is RuntimeError and not a.private:
            print(f"run failed: RuntimeError: {e}", file=sys.stderr)
        else:
            print(f"run failed: {type(e).__name__}", file=sys.stderr)
        return 1
    with open(a.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
