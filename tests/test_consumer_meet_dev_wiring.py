"""The consumer's real wiring under `--template meet-dev`.

Meet Dev deliberately omits the decisions-tasks-questions block, so
`consumer.main()` must run without a decider, a policy or any filing. These
tests run `main()` in-process, up to and through the point where it would
connect to STT: `open_stt` is replaced by a stub that records the call and
raises KeyboardInterrupt, which is the consumer's own clean-shutdown path
(so `finish()` runs too). Nothing here greps source text.
"""
from __future__ import annotations

import subprocess
import sys

import pytest

from gateway import consumer
from gateway.block_host_wiring import template_path_for

DECISIONS = "decisions-tasks-questions"


class _StopAtStt(Exception):
    pass


def _run_main(monkeypatch, tmp_path, template, extra=()):
    proj = tmp_path / "proj"
    proj.mkdir()
    subprocess.run(["git", "init", "-q", str(proj)], check=True)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("COTHINKER_PROJECT_DIR", str(proj))
    monkeypatch.setenv("COTHINKER_CALL_LANE_CONTINUOUS", "1")
    monkeypatch.delenv("COTHINKER_DECIDER", raising=False)
    monkeypatch.setenv("COTHINKER_TEMPLATE", template)

    built = {}
    real_build = consumer.build_session_blocks

    def spy_build(*args, **kwargs):
        host = real_build(*args, **kwargs)
        built["kwargs"] = kwargs
        built["host"] = host
        return host

    stt = {"calls": 0}

    def stub_open_stt(cfg):
        stt["calls"] += 1
        raise KeyboardInterrupt

    monkeypatch.setattr(consumer, "build_session_blocks", spy_build)
    monkeypatch.setattr(consumer, "open_stt", stub_open_stt)
    argv = ["consumer.py", "--lanes", "--max-batch", "2000",
            "--stt", "http://127.0.0.1:9", "--project", "cothinker-demo",
            "--title", "CoThinker Demo", "--participants", "",
            "--mode", "sitzung", "--worker-command", "true",
            "--lane-call-worker-command", "true", *extra]
    monkeypatch.setattr(sys, "argv", argv)
    try:
        consumer.main()
    except SystemExit as e:
        assert e.code in (0, None), f"consumer exited with {e.code!r}"
    return built, stt


def test_meet_dev_main_reaches_stt_without_a_decisions_block(
        monkeypatch, tmp_path):
    built, stt = _run_main(monkeypatch, tmp_path, "meet-dev")
    assert stt["calls"] == 1, "main() never got as far as connecting to STT"
    # The session host runs the selected template, not the default one.
    assert built["kwargs"].get("template_path") == template_path_for("meet-dev")
    assert built["host"].get(DECISIONS) is None


def test_reflect_still_has_its_decisions_block(monkeypatch, tmp_path):
    built, stt = _run_main(monkeypatch, tmp_path, "reflect")
    assert stt["calls"] == 1
    assert built["host"].get(DECISIONS) is not None


def test_policy_under_meet_dev_is_warned_about_and_ignored(
        monkeypatch, tmp_path, capsys):
    built, stt = _run_main(monkeypatch, tmp_path, "meet-dev",
                           extra=("--policy",))
    assert stt["calls"] == 1
    out = capsys.readouterr().out
    assert "--policy ignored" in out
    assert DECISIONS in out
    assert "level-2 orders run on the serial worker" not in out
