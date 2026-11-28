# tests/test_acceptance_seg_run.py
import io
import json

import pytest

from demo.acceptance import seg_run

BASE = ["--port", "6151", "--pcm-port", "6153", "--eou", "1", "--max-delay", "2",
        "--clip", "x.wav", "--ref", "x.txt", "--out", "o.jsonl", "--stt-python", "p"]


def _with(**over):
    argv = list(BASE)
    for flag, value in over.items():
        argv[argv.index("--" + flag) + 1] = value
    return argv


def test_refuses_live_ports():
    assert seg_run.main(_with(port="5051")) == 2


def test_refuses_live_pcm_port():
    assert seg_run.main(_with(**{"pcm-port": "5053"})) == 2


def test_rejects_paths_outside_repo_without_private(tmp_path):
    clip = tmp_path / "c.wav"
    ref = tmp_path / "r.txt"
    clip.write_bytes(b"")
    ref.write_text("Hallo.\n")
    argv = _with(clip=str(clip), ref=str(ref))
    assert seg_run.main(argv) == 2


def test_result_line_has_numbers_only():
    line = seg_run.result_line(label="clip-a", eou=1.0, max_delay=2.0, gaps="track-a", seed=1, minutes=2.0,
                               finals=["Wir starten die Testphase im Januar."],
                               ref_text="Wir starten die Testphase im Januar.")
    assert line["f1"] == 1.0 and "finals" not in line and all(not isinstance(v, list) for v in line.values())


def test_sse_final_texts_keeps_only_finals():
    stream = io.BytesIO(
        b": keep-alive\n\n"
        + b'data: {"type": "partial", "text": "Wir star"}\n\n'
        + b'data: {"type": "final", "text": "Wir starten."}\n\n'
        + b"data: not json\n\n"
        + b'data: {"type": "final", "text": "  "}\n\n'
        + b'data: {"type": "final", "text": "Fertig."}\n\n')
    assert list(seg_run.sse_final_texts(stream)) == ["Wir starten.", "Fertig."]


def test_stt_command_uses_second_instance_flags():
    cmd = seg_run.stt_command("py", port=6151, eou=1.5, max_delay=2.5)
    assert cmd[:4] == ["py", "-m", "fundusapps.stt_server", "--host"]
    assert "6151" in cmd and "speechmatics-rt" in cmd
    assert cmd[cmd.index("--eou-silence") + 1] == "1.5"
    assert cmd[cmd.index("--max-delay") + 1] == "2.5"


def test_stt_command_parses_with_the_real_stt_parser(monkeypatch):
    import importlib
    import sys
    import tempfile
    from pathlib import Path
    pytest.importorskip("dotenv")
    stt_dir = str(seg_run.STT_DIR)
    logdir = str(Path(tempfile.gettempdir()) / "seg-x" / "log")
    cmd = seg_run.stt_command("py", port=6151, eou=1.5, max_delay=2.5, pcm_port=6153,
                              log_folder=logdir)
    assert cmd.index(f"--log_folder={logdir}") < cmd.index("speechmatics-rt")
    argv = cmd[cmd.index("fundusapps.stt_server") + 1:]
    monkeypatch.syspath_prepend(stt_dir)
    monkeypatch.chdir(seg_run.STT_DIR / "fundusapps")  # no .env to override the env below
    keys = ("STT_HOST", "STT_PORT", "SST_AUDIO_DEVICES", "STT_AUDIO_DEVICES_SR")
    for k in keys:
        monkeypatch.delenv(k, raising=False)
    child = seg_run.stt_env({}, 6151, 6153)
    for k in keys:
        monkeypatch.setenv(k, child[k])
    monkeypatch.setattr(sys, "argv", ["stt_server"] + argv)
    saved = {k: sys.modules.pop(k) for k in list(sys.modules) if k.startswith("fundusapps.stt_server")}
    try:
        try:
            mod = importlib.import_module("fundusapps.stt_server.args")
        except ImportError as e:
            pytest.skip(f"stt parser needs an optional dependency: {e.name}")
        a = mod.args
    finally:
        for k in [k for k in sys.modules if k.startswith("fundusapps.stt_server")]:
            del sys.modules[k]
        sys.modules.update(saved)
    assert a.backend == "speechmatics-rt"
    assert a.audio_devices == ["tcp:127.0.0.1:6153"]
    assert a.eou_silence == 1.5 and a.max_delay == 2.5 and a.port == 6151
    assert a.log_folder == logdir and a.log_folder != "logs/sst_server"
    assert not Path(a.log_folder).resolve().is_relative_to(seg_run.STT_DIR.resolve())


class _Stream:
    """Fake SSE response: yields lines, then optionally raises."""

    def __init__(self, lines, raises=None):
        self.lines, self.raises = lines, raises

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        yield from self.lines
        if self.raises:
            raise self.raises


FINAL = b'data: {"type": "final", "text": "Wir starten."}\n'


def _collect(open_stream, stop_first=False):
    col = seg_run.Collector(open_stream)
    if stop_first:
        col.stop.set()
    col.run()
    return col


def test_collector_timeout_midway_fails():
    col = _collect(lambda: _Stream([FINAL], raises=TimeoutError("read timed out")))
    with pytest.raises(RuntimeError, match="truncated"):
        col.check()


def test_collector_not_connected_aborts():
    def boom():
        raise ConnectionRefusedError()
    col = _collect(boom)
    assert col.settled.is_set() and not col.connected.is_set()
    with pytest.raises(RuntimeError, match="not established"):
        col.check()


def test_collector_zero_finals_fails():
    col = _collect(lambda: _Stream([b": keep-alive\n"], raises=None), stop_first=True)
    with pytest.raises(RuntimeError, match="no final"):
        col.check()


def test_collector_early_stream_end_fails():
    col = _collect(lambda: _Stream([FINAL]))
    with pytest.raises(RuntimeError, match="truncated"):
        col.check()


def test_collector_complete_run_passes():
    col = _collect(lambda: _Stream([FINAL]), stop_first=True)
    col.check()
    assert col.finals == ["Wir starten."]


def test_refuses_port_in_use():
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen(1)
        assert seg_run.main(_with(port=str(s.getsockname()[1]))) == 2
        assert seg_run.main(_with(**{"pcm-port": str(s.getsockname()[1])})) == 2


def test_result_line_carries_repeat():
    kw = dict(label="c", eou=1.0, max_delay=2.0, gaps=None, seed=None, minutes=1.0,
              finals=["Wir starten."], ref_text="Wir starten.")
    assert seg_run.result_line(**kw, repeat=2)["repeat"] == 2
    assert seg_run.result_line(**kw)["repeat"] is None


def test_repeat_below_one_refused(tmp_path):
    assert seg_run.main(["--stt-python", "py", "--port", "6151", "--pcm-port", "6153",
                         "--eou", "1", "--max-delay", "2", "--clip", "c", "--ref", "r",
                         "--out", str(tmp_path / "o"), "--repeat", "0"]) == 2


def _fail_with(monkeypatch, exc, argv):
    def boom(a):
        raise exc
    monkeypatch.setattr(seg_run, "_run", boom)
    monkeypatch.setattr(seg_run, "_port_in_use", lambda p: False)
    return seg_run.main(argv)


def test_runtime_error_message_printed(monkeypatch, capsys):
    argv = _with(clip="demo/acceptance/seg_run.py", ref="demo/acceptance/seg_run.py")
    assert _fail_with(monkeypatch, RuntimeError("no final events collected"), argv) == 1
    assert "RuntimeError: no final events collected" in capsys.readouterr().err


def test_runtime_error_message_hidden_in_private(monkeypatch, capsys):
    argv = _with() + ["--private"]
    assert _fail_with(monkeypatch, RuntimeError("secret"), argv) == 1
    err = capsys.readouterr().err
    assert "RuntimeError" in err and "secret" not in err


def test_other_errors_type_only(monkeypatch, capsys):
    argv = _with(clip="demo/acceptance/seg_run.py", ref="demo/acceptance/seg_run.py")
    assert _fail_with(monkeypatch, OSError("/private/path"), argv) == 1
    err = capsys.readouterr().err
    assert "OSError" in err and "/private" not in err


def _run_args(tmp_path, **kw):
    import types
    ref = tmp_path / "r.txt"
    ref.write_text("Wir starten.", encoding="utf-8")
    d = dict(ref=str(ref), clip="c.wav", gaps=None, seed=None, ffmpeg="ffmpeg",
             stt_python="py", port=6151, pcm_port=6153, eou=1.0, max_delay=2.0,
             label="x", private=False, repeat=1)
    d.update(kw)
    return types.SimpleNamespace(**d)


class _Child:
    def __init__(self, events):
        self.events, self.stopped = events, False

    def poll(self):
        return 0 if self.stopped else None

    def terminate(self):
        self.stopped = True
        self.events.append("stop")

    def wait(self, timeout=None):
        return 0


class _Open(_Stream):
    """Open stream: one final, then silence until the harness gives up and the read times out."""

    def __init__(self):
        super().__init__([FINAL])

    def __iter__(self):
        yield from self.lines
        import time
        time.sleep(1.5)
        raise TimeoutError("read timed out")


def _patch_run(monkeypatch, events, child, feed_rc=0):
    monkeypatch.setattr(seg_run, "_prepare_wav",
                        lambda *a, **k: events.append("decode") or 1.0)

    def popen(cmd, **kw):
        events.append("spawn")
        assert f"--log_folder=" in " ".join(cmd)
        return child
    monkeypatch.setattr(seg_run.subprocess, "Popen", popen)
    monkeypatch.setattr(seg_run, "_wait_port", lambda *a, **k: True)
    monkeypatch.setattr(seg_run.urllib.request, "urlopen", lambda *a, **k: _Open())

    class R:
        returncode = feed_rc

    def run(cmd, **kw):
        events.append("feed")
        return R()
    monkeypatch.setattr(seg_run.subprocess, "run", run)


def test_run_decodes_before_spawn_and_stops_child(tmp_path, monkeypatch):
    events = []
    child = _Child(events)
    _patch_run(monkeypatch, events, child)
    monkeypatch.setattr(seg_run, "POST_FEED_COLLECT_S", 0.5)
    line = seg_run._run(_run_args(tmp_path))
    assert events.index("decode") < events.index("spawn") < events.index("feed")
    assert events[-1] == "stop" and child.stopped
    assert line["repeat"] == 1


def test_run_stops_child_when_feed_fails(tmp_path, monkeypatch):
    events = []
    child = _Child(events)
    _patch_run(monkeypatch, events, child, feed_rc=1)
    with pytest.raises(RuntimeError, match="feed_wav failed"):
        seg_run._run(_run_args(tmp_path))
    assert child.stopped and events.index("decode") < events.index("spawn")


def test_prepare_wav_decodes_at_the_fed_rate(tmp_path):
    import shutil
    import subprocess
    import wave
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("ffmpeg not available")
    src = tmp_path / "x.wav"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "sine=frequency=440:duration=3", "-ar", "48000",
                    str(src)], check=True)
    out = tmp_path / "out.wav"
    minutes = seg_run._prepare_wav(src, None, 0, ffmpeg, out)
    assert minutes == pytest.approx(3 / 60, abs=0.01)
    with wave.open(str(out), "rb") as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1
        assert w.getnframes() == pytest.approx(3 * 16000, abs=800)
