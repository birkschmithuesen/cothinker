# CoThinker — the Meet Dev start profile of the demo kit (#376)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`demo/profiles/meet-dev/cothinker-demo-consumer.service` replaces the
standard consumer unit (same name, installed in its place): the Meet Dev
template, the continuous call lane, no `--policy`, no decider.

    python3 -m pytest -q tests/test_demo_meet_dev_profile.py
"""
from __future__ import annotations

import ast
import shlex
from pathlib import Path

from gateway import block_host_wiring as bhw

CONTINUOUS_ENV = "COTHINKER_CALL_LANE_CONTINUOUS"   # gateway/call_lane.py, ADR 0031
ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "demo" / "profiles" / "meet-dev" / "cothinker-demo-consumer.service"
STANDARD = ROOT / "demo" / "systemd" / "cothinker-demo-consumer.service"


def _lines(path: Path, key: str) -> list[str]:
    return [l[len(key):] for l in path.read_text(encoding="utf-8").splitlines()
            if l.startswith(key)]


def _execstart(path: Path) -> list[str]:
    return shlex.split(_lines(path, "ExecStart=")[0])


def _defined_flags() -> set[str]:
    tree = ast.parse((ROOT / "gateway" / "consumer.py").read_text(encoding="utf-8"))
    return {a.value for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == "add_argument"
            for a in n.args if isinstance(a, ast.Constant) and str(a.value).startswith("--")}


def test_the_profile_selects_meet_dev_and_the_continuous_call_lane():
    env = _lines(PROFILE, "Environment=")
    assert f"{bhw.TEMPLATE_ENV}=meet-dev" in env
    assert f"{CONTINUOUS_ENV}=1" in env
    assert bhw.template_path_for("meet-dev").is_file()


def test_the_profile_has_no_policy_and_no_decider():
    text = PROFILE.read_text(encoding="utf-8")
    assert "--policy" not in _execstart(PROFILE)
    assert "COTHINKER_DECIDER=" not in text, "no decider is set"
    # An EnvironmentFile (demo.env) must not be able to bring one back.
    unset = " ".join(_lines(PROFILE, "UnsetEnvironment=")).split()
    assert "COTHINKER_DECIDER" in unset
    assert "--lanes" in _execstart(PROFILE), "the call lane needs --lanes"


def test_the_profile_only_passes_flags_the_session_host_defines():
    used = {t for t in _execstart(PROFILE) if t.startswith("--")}
    assert used <= _defined_flags(), sorted(used - _defined_flags())


def test_the_standard_unit_is_unchanged_in_its_defaults():
    """Reflect stays the default: the standard unit selects no template and
    still runs --policy with its decider."""
    text = STANDARD.read_text(encoding="utf-8")
    assert bhw.TEMPLATE_ENV not in text and "--template" not in text
    assert "--policy" in _execstart(STANDARD)
    assert "COTHINKER_DECIDER=jev" in text


def test_the_profile_keeps_the_directives_of_a_consumer_unit():
    text = PROFILE.read_text(encoding="utf-8")
    for needle in ("RestartSec=3", "KillMode=control-group", "Restart=on-failure",
                   "TimeoutStopSec=90", "COTHINKER_SESSION_POINTER=%t/cothinker-demo/session.path",
                   "--lane-call-worker-command"):
        assert needle in text, needle
