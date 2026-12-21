"""Service launchers of the compose stack (deploy/launch.py)."""
from __future__ import annotations

import stat
import sys

import pytest

from deploy import launch
from deploy.launch import Refused, main, worker_command

SENTINEL = "sentinel-secret-4711"


def _flag(argv: list[str], name: str) -> str:
    return argv[argv.index(name) + 1]


def test_the_default_agent_is_the_fake_worker_with_the_recorded_meeting():
    command, extra = worker_command({})
    assert command.endswith("tests/fake_worker.py")
    assert extra == {"FAKE_WORKER_SCRIPT": str(launch.MEETING)}


def test_api_mode_runs_the_api_worker_against_the_agent_url():
    command, extra = worker_command({"COTHINKER_AGENT": "api", "API_SERVER_KEY": "k" * 8})
    assert command.endswith("gateway/api_worker.py")
    assert extra == {"COTHINKER_AGENT_URL": "http://hermes:8642"}


@pytest.mark.parametrize("environ, needle", [
    ({"COTHINKER_AGENT": "api"}, "needs API_SERVER_KEY"),
    ({"COTHINKER_AGENT": "api", "API_SERVER_KEY": "short"}, "needs API_SERVER_KEY"),
    ({"COTHINKER_AGENT": "openai"}, "is neither 'fake' nor 'api'"),
])
def test_a_bad_agent_choice_refuses(environ, needle):
    with pytest.raises(Refused, match=needle):
        worker_command(environ)


def test_consumer_reads_the_stt_service_and_writes_into_the_data_volume(tmp_path):
    argv, env = launch.consumer({}, tmp_path)
    assert argv[1].endswith("gateway/consumer.py")
    assert _flag(argv, "--stt") == "http://stt:5051"
    assert _flag(argv, "--spool-dir") == str(tmp_path / "spool")
    assert env["COTHINKER_PROJECT_DIR"] == str(tmp_path / "project")
    assert env["COTHINKER_SESSION_POINTER"] == str(tmp_path / "run" / "session.path")
    assert env["COTHINKER_INSTANCE_DIR"].endswith("instances/example")
    assert (tmp_path / "project" / ".git").is_dir()


def test_stage_uses_the_configured_token_or_a_fresh_one(tmp_path):
    argv, env, banner = launch.stage({"STAGE_TOKEN": "tok-1", "STAGE_PORT": "9000"}, tmp_path)
    assert _flag(argv, "--token") == "tok-1"
    assert banner == "CoThinker is running. Open the stage: http://localhost:9000/?t=tok-1"
    argv, _env, banner = launch.stage({}, tmp_path, token_factory=lambda: "fresh")
    assert _flag(argv, "--token") == "fresh" and banner.endswith(":8020/?t=fresh")
    assert env["COTHINKER_PROJECT_DIR"] == str(tmp_path / "project")


def test_contract_follows_the_consumers_session_pointer(tmp_path):
    argv, env, banner = launch.contract({}, tmp_path)
    assert argv[1:3] == ["-m", "surfaces.contract"]
    assert _flag(argv, "--live-pointer") == str(tmp_path / "run" / "session.path")
    assert env["COTHINKER_SPOOL_DIR"] == str(tmp_path / "spool")
    assert banner == "Surface contract API docs: http://localhost:8092/docs"


def test_operator_gets_a_private_token_file_and_reports_the_config(tmp_path):
    argv, _env, banner = launch.operator({"OPERATOR_TOKEN": "op-1"}, tmp_path)
    token_file = tmp_path / "operator.token"
    assert token_file.read_text() == "op-1\n"
    assert stat.S_IMODE(token_file.stat().st_mode) == 0o600
    assert "--config-from-env" in argv and "--fixtures" in argv
    assert _flag(argv, "--console-dir").endswith("surfaces/operator_console")
    assert banner == "Operator console: http://localhost:8093/console/index.html?token=op-1"


def test_main_refuses_with_exit_2_and_starts_nothing(tmp_path, capsys):
    calls = []
    code = main(["consumer", "--data", str(tmp_path)],
                {"COTHINKER_AGENT": "api", "API_SERVER_KEY": "x", "LLM_API_KEY": SENTINEL},
                run=lambda a, e: calls.append(a))
    assert code == 2 and calls == []
    out = capsys.readouterr()
    assert "consumer: COTHINKER_AGENT=api needs API_SERVER_KEY" in out.err
    assert SENTINEL not in out.out + out.err


def test_main_prints_the_banner_and_runs_the_child_with_the_repo_on_the_path(tmp_path, capsys):
    calls = []
    assert main(["stage", "--data", str(tmp_path)], {"STAGE_TOKEN": "t"},
                run=lambda a, e: calls.append((a, e))) == 0
    [(argv, env)] = calls
    assert argv[0] == sys.executable
    assert env["PYTHONPATH"].split(":")[0] == str(launch.REPO)
    assert "Open the stage: http://localhost:8020/?t=t" in capsys.readouterr().out


def test_summary_names_engine_model_template_blocks_and_never_a_secret():
    line = launch.startup_summary({
        "STT_ENGINE": "whisper-local", "STT_LANGUAGE": "de", "WHISPER_MODEL": "medium",
        "COTHINKER_AGENT": "api", "LLM_MODEL": "some-model",
        "API_SERVER_KEY": SENTINEL, "LLM_API_KEY": SENTINEL, "SPEECHMATICS_API_KEY": SENTINEL,
        "STAGE_TOKEN": SENTINEL})
    for part in ("whisper-local", "(de)", "model: medium", "some-model", "template: reflect",
                 "capture-bullets", "demo: no"):
        assert part in line
    assert "blocks:" in line and "\n" not in line
    assert SENTINEL not in line


def _compose():
    import yaml
    return yaml.safe_load((launch.REPO / "compose.yaml").read_text(encoding="utf-8"))


def _rendered_env(service: str, dotenv: dict[str, str]) -> dict[str, str]:
    """The environment compose would hand `service`: ${VAR:-default} resolved
    against the .env values."""
    import re
    raw = _compose()["services"][service].get("environment") or {}
    if isinstance(raw, list):
        raw = dict(item.split("=", 1) for item in raw)
    sub = lambda m: dotenv.get(m.group(1)) or m.group(2) or ""
    return {k: re.sub(r"\$\{(\w+):-([^}]*)\}", sub, str(v)) for k, v in raw.items()}


@pytest.mark.parametrize("service", ["consumer", "stage"])
def test_launch_reads_only_variables_compose_passes(service):
    # Each service that prints the summary must itself be given every
    # variable the summary reads; the stack passes no template variable.
    from deploy import compose_check as cc
    summary_reads = cc.env_reads([launch.REPO / "deploy" / "launch.py"]) & SUMMARY_VARS
    passed = set(_compose()["services"][service]["environment"])
    assert summary_reads <= passed, summary_reads - passed


SUMMARY_VARS = {"STT_ENGINE", "STT_LANGUAGE", "WHISPER_MODEL", "COTHINKER_AGENT", "LLM_MODEL"}


@pytest.mark.parametrize("service", ["consumer", "stage"])
def test_the_stack_summary_reflects_a_non_demo_env(service, tmp_path, capsys):
    dotenv = {"STT_ENGINE": "whisper-local", "WHISPER_MODEL": "medium", "STT_LANGUAGE": "de",
              "COTHINKER_AGENT": "api", "LLM_MODEL": "some-model",
              "API_SERVER_KEY": "k" * 8, "STAGE_TOKEN": "t"}
    environ = _rendered_env(service, dotenv)
    assert main([service, "--data", str(tmp_path)], environ, run=lambda a, e: None) == 0
    line = [l for l in capsys.readouterr().out.splitlines() if l.startswith("STT:")][0]
    for part in ("whisper-local", "(de)", "model: medium", "agent: api",
                 "model: some-model", "demo: no"):
        assert part in line


@pytest.mark.parametrize("environ, demo", [
    ({"STT_ENGINE": "replay", "COTHINKER_AGENT": "api"}, "yes"),
    ({"STT_ENGINE": "whisper-local", "COTHINKER_AGENT": "fake"}, "yes"),
    ({"STT_ENGINE": "whisper-local", "COTHINKER_AGENT": "api"}, "no"),
])
def test_demo_is_yes_when_either_side_is_recorded(environ, demo):
    assert launch.startup_summary(environ).endswith(f"demo: {demo}")


def test_main_prints_the_summary_for_the_consumer_too(tmp_path, capsys):
    assert main(["consumer", "--data", str(tmp_path)], {}, run=lambda a, e: None) == 0
    assert capsys.readouterr().out.startswith("STT: replay")


def test_summary_of_the_demo_names_the_recorded_answers_and_reflect_blocks():
    line = launch.startup_summary({})
    assert "replay" in line and "recorded demo answers" in line
    assert "template: reflect" in line and "capture-bullets" in line and "demo: yes" in line


def test_main_prints_the_summary_after_the_unchanged_banner(tmp_path, capsys):
    from deploy.ci.smoke import token_from_logs
    environ = {"STAGE_TOKEN": "t", "API_SERVER_KEY": SENTINEL}
    assert main(["stage", "--data", str(tmp_path)], environ, run=lambda a, e: None) == 0
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert lines[0] == "CoThinker is running. Open the stage: http://localhost:8020/?t=t"
    assert token_from_logs(out) == "t"
    assert "STT:" in lines[1] and SENTINEL not in out
