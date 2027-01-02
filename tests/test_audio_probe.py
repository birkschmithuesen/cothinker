"""The runner sound probe reports a silent, failing or hanging case as such."""
from __future__ import annotations

import sys

import numpy as np

from tools.ci.audio_probe import RATE, run_case, tone_share


def test_only_the_played_tone_counts_as_heard():
    t = np.arange(RATE) / RATE
    noise = np.random.default_rng(1).normal(size=RATE)
    assert tone_share(0.1 * np.sin(2 * np.pi * 1000 * t)) > 0.99
    assert tone_share(noise) < 0.01
    assert tone_share(np.zeros(RATE)) == 0.0


def test_a_case_reports_its_result_or_its_failure():
    def run(code, limit=20):
        return run_case("x", "test", limit, [sys.executable, "-c", code])

    assert run("print('noise'); print('{\"rms\": 0.1}')")["rms"] == 0.1
    assert "exit 1: RuntimeError: no device" in run("raise RuntimeError('no device')")["error"]
    assert run("import time; time.sleep(30)", 0.5)["error"] == "no answer within 0 s"
