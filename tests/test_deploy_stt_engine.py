"""STT engine selection (deploy/stt_engine.py, ADR 0028): one engine by
`STT_ENGINE`, refusal instead of fallback."""
from __future__ import annotations

import pytest

from deploy import stt_engine
from deploy.stt_engine import ENGINES, Engine, EngineRefused, main, prefetch, register, select

SENTINEL = "sentinel-secret-4711"


def _started(environ, *, has_module=lambda m: True, argv=()):
    calls = []
    code = main(list(argv), environ, run=lambda a, cwd, env: calls.append((a, cwd, env)),
                has_module=has_module, download=lambda m: calls.append(("download", m)))
    return code, calls


def test_no_engine_set_means_the_zero_key_replay():
    assert select({}).name == "replay"


def test_the_shipped_engines_are_exactly_these_three():
    assert set(ENGINES) == {"replay", "speechmatics-eu", "whisper-local"}


def test_the_registry_and_the_config_registry_name_the_same_requirements():
    from shared.stack_config import STT_ENGINE_REQUIRED
    assert {n: e.required for n, e in ENGINES.items()} == STT_ENGINE_REQUIRED


def test_an_unknown_engine_refuses_and_starts_nothing(capsys):
    code, calls = _started({"STT_ENGINE": "cloud-x"})
    assert code == 2 and calls == []
    err = capsys.readouterr().err
    assert "STT_ENGINE='cloud-x' is not a known engine" in err
    assert "no other engine is tried" in err


def test_a_cloud_engine_without_its_key_refuses_and_never_falls_back(capsys):
    code, calls = _started({"STT_ENGINE": "speechmatics-eu", "SPEECHMATICS_API_KEY": "  "})
    assert code == 2 and calls == []
    assert "STT_ENGINE=speechmatics-eu needs SPEECHMATICS_API_KEY in .env" in capsys.readouterr().err


def test_an_image_built_for_another_engine_refuses_with_the_rebuild_command(capsys):
    code, calls = _started({"STT_ENGINE": "whisper-local"},
                           has_module=lambda m: m != "faster_whisper")
    assert code == 2 and calls == []
    err = capsys.readouterr().err
    assert "STT_ENGINE=whisper-local needs faster_whisper" in err
    assert "docker compose up --build" in err


def test_the_replay_engine_needs_no_package_beyond_the_runtime_image():
    assert select({}, has_module=lambda m: False).name == "replay"


def test_replay_starts_the_replay_server_on_the_stt_port():
    code, [(argv, cwd, env)] = _started({})
    assert code == 0
    assert argv[1:] == ["-m", "deploy.replay_stt", "--host", "0.0.0.0", "--port", "5051"]
    assert cwd == stt_engine.REPO


def test_speechmatics_starts_the_stt_server_in_stt_with_its_required_settings():
    code, [(argv, cwd, env)] = _started({"STT_ENGINE": "speechmatics-eu",
                                         "SPEECHMATICS_API_KEY": SENTINEL,
                                         "STT_LANGUAGE": "de"})
    assert code == 0
    assert argv[1:4] == ["-m", "fundusapps.stt_server", "--host"]
    assert argv[argv.index("speechmatics-rt") + 1:argv.index("speechmatics-rt") + 3] == ["--language", "de"]
    assert cwd == stt_engine.REPO / "stt"
    assert env["SST_AUDIO_DEVICES"] == "tcp:127.0.0.1:5053"
    assert env["STT_PORT"] == "5051" and env["STT_AUDIO_DEVICES_SR"] == "16000"
    assert SENTINEL not in " ".join(argv)


def test_whisper_runs_on_cpu_with_the_configured_model():
    code, [(argv, _cwd, _env)] = _started({"STT_ENGINE": "whisper-local", "WHISPER_MODEL": "base"})
    assert code == 0
    tail = argv[argv.index("whisper"):]
    assert tail[:7] == ["whisper", "--model", "base", "--device", "cpu", "--compute_type", "int8"]


@pytest.mark.parametrize("environ", [
    {"STT_ENGINE": "nope", "SPEECHMATICS_API_KEY": SENTINEL, "LLM_API_KEY": SENTINEL},
    {"STT_ENGINE": "speechmatics-eu", "SPEECHMATICS_API_KEY": SENTINEL},
])
def test_no_message_ever_carries_a_secret_value(environ, capsys):
    _started(environ, argv=["--check"])
    out = capsys.readouterr()
    assert SENTINEL not in out.out + out.err


def test_check_starts_nothing():
    code, calls = _started({"STT_ENGINE": "replay"}, argv=["--check"])
    assert code == 0 and calls == []


def test_prefetch_downloads_only_for_whisper():
    got = []
    assert prefetch({"STT_ENGINE": "replay"}, download=got.append).startswith("nothing to prefetch")
    assert prefetch({"STT_ENGINE": "whisper-local", "WHISPER_MODEL": "tiny"},
                    download=got.append, has_module=lambda m: True) == "whisper model tiny is ready"
    assert got == ["tiny"]


def test_registering_a_name_twice_is_an_error():
    with pytest.raises(ValueError, match="registered twice"):
        register(Engine(name="replay", required=(), command=lambda e, h, p: [], cwd=".", note=""))


def test_a_new_engine_registers_and_is_selected_by_name(monkeypatch):
    monkeypatch.setitem(ENGINES, "example-engine", Engine(
        name="example-engine", required=("EXAMPLE_KEY",), command=lambda e, h, p: ["x"],
        cwd=".", note="example"))
    with pytest.raises(EngineRefused, match="needs EXAMPLE_KEY"):
        select({"STT_ENGINE": "example-engine"})
    assert select({"STT_ENGINE": "example-engine", "EXAMPLE_KEY": "k"}).name == "example-engine"


def test_the_image_makes_the_stt_servers_log_folder_writable_for_the_service_user():
    """The STT server creates `logs/` in its working directory at import; the
    image copies the tree as root, so the folder must be made and chowned there."""
    from pathlib import Path
    dockerfile = (Path(__file__).resolve().parents[1] / "deploy" / "Dockerfile").read_text()
    text = dockerfile.replace("\\\n", " ")
    before_user = text.split("\nUSER ")[0]
    runs_server = [e for e in ENGINES.values() if e.needs_modules]
    assert runs_server
    for engine in runs_server:
        logs = f"{engine.cwd}/logs"
        mkdir = [l for l in before_user.splitlines() if "mkdir" in l and logs in l]
        chown = [l for l in before_user.splitlines() if "chown" in l and logs in l]
        assert mkdir and chown, f"{engine.name}: {logs} is not made and chowned before USER"
