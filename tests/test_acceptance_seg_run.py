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
    from pathlib import Path
    pytest.importorskip("dotenv")
    stt_dir = str(seg_run.STT_DIR)
    cmd = seg_run.stt_command("py", port=6151, eou=1.5, max_delay=2.5, pcm_port=6153)
    argv = cmd[cmd.index("fundusapps.stt_server") + 1:]
    monkeypatch.syspath_prepend(stt_dir)
    monkeypatch.chdir(seg_run.STT_DIR / "fundusapps")  # no .env to override the env below
    for k, v in {"STT_HOST": "h", "STT_PORT": "1", "SST_AUDIO_DEVICES": "x",
                 "STT_AUDIO_DEVICES_SR": "16000"}.items():
        monkeypatch.setenv(k, v)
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
