"""The stack's variable registry (shared/stack_config.py) and the
generated `.env.example`."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from shared import stack_config
from shared.stack_config import (GROUPS, STATUS_GROUPS, VARS, config_groups, main,
                                 render_env_example, secret_names)

REPO = Path(__file__).resolve().parents[1]
SENTINEL = "sentinel-secret-4711"


def test_env_example_is_generated_from_the_registry():
    assert main(["--check", str(REPO / ".env.example")]) == 0


def test_a_stale_env_example_is_reported(tmp_path, capsys):
    stale = tmp_path / ".env.example"
    stale.write_text(render_env_example().replace("STT_ENGINE=replay", "STT_ENGINE=x"))
    assert main(["--check", str(stale)]) == 1
    assert "out of date" in capsys.readouterr().err


def test_env_is_gitignored():
    lines = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in lines


def test_every_variable_is_named_grouped_commented_and_unique():
    names = [v.name for v in VARS]
    assert len(names) == len(set(names))
    for v in VARS:
        assert re.fullmatch(r"[A-Z][A-Z0-9_]*", v.name), v.name
        assert v.group in GROUPS, v.name
        assert len(v.comment) >= 20, v.name
    assert set(STATUS_GROUPS) <= set(GROUPS)
    assert {v.group for v in VARS} == set(GROUPS)


def test_every_name_the_rules_refer_to_is_a_registered_variable():
    referred = {n for names in stack_config.STT_ENGINE_REQUIRED.values() for n in names}
    referred |= set(stack_config.AGENT_API_REQUIRED) | set(stack_config.CALL_REQUIRED)
    referred |= set(stack_config.TOKEN_VARS)
    assert referred <= set(stack_config.BY_NAME), referred - set(stack_config.BY_NAME)


def test_every_secret_ships_empty():
    for v in VARS:
        if v.secret:
            assert v.default == "", v.name
    assert {"API_SERVER_KEY", "LLM_API_KEY", "SPEECHMATICS_API_KEY", "JITSI_JWT_SECRET"} <= set(secret_names())


def _by_name(groups):
    return {g["name"]: (g["state"], g["missing"]) for g in groups}


def test_without_any_env_the_stack_is_the_zero_key_demo():
    assert _by_name(config_groups({})) == {
        "agent": ("demo", []), "stt": ("demo", []),
        "call": ("off", list(stack_config.CALL_REQUIRED)),
        "tokens": ("generated", ["STAGE_TOKEN", "OPERATOR_TOKEN"]),
    }


@pytest.mark.parametrize("environ, group, expected", [
    ({"COTHINKER_AGENT": "api"}, "agent",
     ("incomplete", ["API_SERVER_KEY", "LLM_BASE_URL", "LLM_MODEL"])),
    ({"COTHINKER_AGENT": "api", "API_SERVER_KEY": "short", "LLM_BASE_URL": "u", "LLM_MODEL": "m"},
     "agent", ("incomplete", ["API_SERVER_KEY"])),
    ({"COTHINKER_AGENT": "api", "API_SERVER_KEY": "k" * 8, "LLM_BASE_URL": "u", "LLM_MODEL": "m"},
     "agent", ("configured", [])),
    ({"COTHINKER_AGENT": "other"}, "agent", ("incomplete", ["COTHINKER_AGENT"])),
    ({"STT_ENGINE": "speechmatics-eu"}, "stt", ("incomplete", ["SPEECHMATICS_API_KEY"])),
    ({"STT_ENGINE": "speechmatics-eu", "SPEECHMATICS_API_KEY": "k"}, "stt", ("configured", [])),
    ({"STT_ENGINE": "whisper-local"}, "stt", ("configured", [])),
    ({"STT_ENGINE": "cloud-x"}, "stt", ("incomplete", ["STT_ENGINE"])),
    ({"JITSI_JWT_SECRET": "s"}, "call",
     ("incomplete", ["JICOFO_AUTH_PASSWORD", "JVB_AUTH_PASSWORD", "MEETING_TOKEN"])),
    ({n: "x" for n in stack_config.CALL_REQUIRED}, "call", ("configured", [])),
    ({"STAGE_TOKEN": "a", "OPERATOR_TOKEN": "b"}, "tokens", ("configured", [])),
])
def test_group_states(environ, group, expected):
    assert _by_name(config_groups(environ))[group] == expected


def test_the_report_never_carries_a_value():
    environ = {v.name: SENTINEL for v in VARS}
    environ.update(COTHINKER_AGENT="api", STT_ENGINE="speechmatics-eu")
    assert SENTINEL not in json.dumps(config_groups(environ))
