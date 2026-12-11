import importlib.util
import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ACC = Path(__file__).resolve().parent.parent / "demo" / "acceptance"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ACC / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_default_sentence_count_has_unique_keywords():
    tts = _load("make_tts")
    n = 2 * 24
    sents = tts.sentences(n)
    assert len({kw for _, kw in sents}) == n
    assert all(kw in text for text, kw in sents)


def test_too_many_sentences_is_a_clear_error(tmp_path):
    tts = _load("make_tts")
    with pytest.raises(ValueError, match="at most"):
        tts.sentences(len(tts.KEYWORDS) + 1)
    with pytest.raises(SystemExit) as e:
        tts.main(["--out-dir", str(tmp_path), "--per-speaker", "99"])
    assert e.value.code == 2


def _fake_espeak(tmp: Path, seconds: float) -> Path:
    script = tmp / "fake-espeak"
    script.write_text(
        "#!%s\nimport sys, wave\n"
        "out = sys.argv[sys.argv.index('-w') + 1]\n"
        "w = wave.open(out, 'wb'); w.setnchannels(1); w.setsampwidth(2)\n"
        "w.setframerate(22050); w.writeframes(b'\\0\\0' * int(22050 * %r))\n"
        "w.close()\n" % (sys.executable, seconds))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def _ffmpeg():
    from shutil import which
    f = which("ffmpeg")
    if not f:
        pytest.skip("ffmpeg not available")
    return f


def test_default_run_gives_at_least_55s_speech_per_speaker(tmp_path):
    ff = _ffmpeg()
    fake = _fake_espeak(tmp_path, 2.5)  # nominal espeak sentence length
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(ACC / "make_tts.py"),
                        "--out-dir", str(out), "--espeak", str(fake),
                        "--ffmpeg", ff], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    line = dict(p.split("=") for p in r.stdout.split())
    assert float(line["alex_speech_s"]) >= 55
    assert float(line["sam_speech_s"]) >= 55
    assert len(json.loads((out / "script.json").read_text())["events"]) == 48


def test_short_speech_fails(tmp_path):
    ff = _ffmpeg()
    fake = _fake_espeak(tmp_path, 1.0)
    r = subprocess.run([sys.executable, str(ACC / "make_tts.py"),
                        "--out-dir", str(tmp_path / "o"), "--espeak",
                        str(fake), "--ffmpeg", ff],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "need >=" in r.stderr


def test_participant_requires_cdp_port():
    pytest.importorskip("websocket")
    p = _load("participant")
    with pytest.raises(SystemExit) as e:
        p.main(["--url-file", "x", "--name", "A", "--wav", "w"])
    assert e.value.code == 2


def test_participant_accepts_stats_out(tmp_path):
    pytest.importorskip("websocket")
    p = _load("participant")
    a = p.build_arg_parser().parse_args(
        ["--url-file", "x", "--name", "A", "--wav", "w", "--cdp-port", "9301",
         "--stats-out", str(tmp_path / "stats.json")])
    assert a.stats_out == str(tmp_path / "stats.json")
    assert a.stats_timeout == 15


def test_gather_stats_script_awaits_every_captured_peer_connection():
    pytest.importorskip("websocket")
    p = _load("participant")
    assert "window.__pcs" in p.CAPTURE_PEER_CONNECTIONS_SCRIPT
    assert "getStats" in p.GATHER_STATS_SCRIPT


# --------------------------------------------------------------------------
# participant.py: waiting for the Jitsi iframe's execution context
# --------------------------------------------------------------------------


def _created(ctx_id, frame_id, default=True):
    return {"method": "Runtime.executionContextCreated",
            "params": {"context": {"id": ctx_id, "auxData": {
                "frameId": frame_id, "isDefault": default}}}}


def _destroyed(ctx_id):
    return {"method": "Runtime.executionContextDestroyed",
            "params": {"executionContextId": ctx_id}}


_CLEARED = {"method": "Runtime.executionContextsCleared", "params": {}}


class _FakeCdpSocket:
    """A CDP websocket stand-in. Answers every request in order; holds
    `later` events back until `release_after` requests were sent, then
    queues them ahead of that request's reply -- the way Chrome interleaves
    events and replies on one socket. Contexts in `pcs` report a peer
    connection; contexts in `dead` answer like a torn-down frame."""

    def __init__(self, pending=(), later=(), release_after=0, pcs=(), dead=()):
        self.inbox = [json.dumps(e) for e in pending]
        self.later = list(later)
        self.release_after = release_after
        self.pcs, self.dead = set(pcs), set(dead)
        self.sent = []
        self.reads = 0

    def send(self, raw):
        msg = json.loads(raw)
        self.sent.append(msg)
        if self.later and len(self.sent) >= self.release_after:
            self.inbox += [json.dumps(e) for e in self.later]
            self.later = []
        self.inbox.append(json.dumps({"id": msg["id"], **self._answer(msg)}))

    def recv(self):
        self.reads += 1
        return self.inbox.pop(0)

    def _answer(self, msg):
        method, params = msg["method"], msg.get("params", {})
        if method == "Page.getFrameTree":
            return {"result": {"frameTree": {
                "frame": {"id": "TOP"},
                "childFrames": [{"frame": {"id": "JITSI"}}]}}}
        if method == "Runtime.evaluate" and "contextId" in params:
            ctx = params["contextId"]
            if ctx in self.dead:
                return {"error": {"code": -32000, "message":
                                  "Cannot find context with specified id"}}
            return {"result": {"result": {"type": "boolean",
                                          "value": ctx in self.pcs}}}
        if method == "Runtime.evaluate":
            return {"result": {"result": {"type": "number", "value": 1}}}
        return {"result": {}}


class _Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def _cdp(monkeypatch, sock):
    p = _load("participant")
    monkeypatch.setattr(p.websocket, "create_connection",
                        lambda url, timeout=None: sock)
    return p, p.Cdp("ws://fake")


def test_find_iframe_context_alone_never_reads_the_socket(monkeypatch):
    """Characterization of the old wait loop: an event still waiting on
    the socket is invisible to find_iframe_context(), however often it is
    asked -- a loop of only that plus sleep() can never see it."""
    pytest.importorskip("websocket")
    sock = _FakeCdpSocket(pending=[_created(7, "JITSI")])
    _, cdp = _cdp(monkeypatch, sock)
    for _ in range(3):
        assert cdp.find_iframe_context("JITSI") is None
    assert sock.reads == 0


def test_pump_reads_pending_events(monkeypatch):
    pytest.importorskip("websocket")
    sock = _FakeCdpSocket(pending=[_created(7, "JITSI")])
    _, cdp = _cdp(monkeypatch, sock)
    cdp.pump()
    assert cdp.find_iframe_context("JITSI") == 7


def test_find_iframe_context_takes_the_newest_live_default_context(monkeypatch):
    pytest.importorskip("websocket")
    _, cdp = _cdp(monkeypatch, _FakeCdpSocket())
    cdp.events = [_created(7, "JITSI"), _created(9, "JITSI")]
    assert cdp.find_iframe_context("JITSI") == 9
    cdp.events = [_created(7, "JITSI"), _destroyed(7)]
    assert cdp.find_iframe_context("JITSI") is None
    cdp.events = [_created(7, "JITSI"), _CLEARED]
    assert cdp.find_iframe_context("JITSI") is None
    cdp.events = [_created(7, "JITSI"), _created(8, "JITSI", default=False)]
    assert cdp.find_iframe_context("JITSI") == 7
    cdp.events = [_created(7, "OTHER")]
    assert cdp.find_iframe_context("JITSI") is None


def test_wait_stats_context_pumps_until_the_iframe_context_arrives(monkeypatch):
    """The context event is not there when the wait starts; it arrives
    only after a few requests. The wait must keep reading the socket."""
    pytest.importorskip("websocket")
    sock = _FakeCdpSocket(later=[_created(7, "JITSI")], release_after=5,
                          pcs={7})
    p, cdp = _cdp(monkeypatch, sock)
    assert cdp.events == []
    clock = _Clock()
    assert p.wait_stats_context(cdp, 15, sleep=clock.sleep, clock=clock) == 7
    assert clock.t == 1.0  # two rounds without the event, found in the third


def test_wait_stats_context_follows_a_replaced_iframe(monkeypatch):
    """Jitsi replaces its iframe: the first context is gone by the time it
    is evaluated in (CDP error), a newer one arrives later. The error is
    'not ready yet', not a crash; the newer context wins."""
    pytest.importorskip("websocket")
    sock = _FakeCdpSocket(pending=[_created(7, "JITSI")],
                          later=[_created(9, "JITSI")], release_after=4,
                          pcs={9}, dead={7})
    p, cdp = _cdp(monkeypatch, sock)
    clock = _Clock()
    assert p.wait_stats_context(cdp, 15, sleep=clock.sleep, clock=clock) == 9


def test_wait_stats_context_gives_up_at_the_deadline(monkeypatch):
    pytest.importorskip("websocket")
    p, cdp = _cdp(monkeypatch, _FakeCdpSocket())
    clock = _Clock()
    assert p.wait_stats_context(cdp, 2, sleep=clock.sleep, clock=clock) is None
    assert 2.0 <= clock.t <= 2.5
