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
