"""STT engine selection (ADR 0028): `STT_ENGINE` picks the engine that
serves the STT API (`GET /events`, `GET /status`) inside the `stt` service.

`STT_ENGINE` is read here and nowhere else. An engine registers with
`register(Engine(...))`: its name, the variables it needs, the command that
serves the STT API, and a one-line data-protection note (the full note per
engine is in `docs/self-hosting.md`; `tests/test_self_hosting_doc.py` keeps
the two in step).

Refusal, never fallback: an unknown name, an engine whose required
variables are empty, or an engine whose package is missing from the image
stops with exit code 2 and a message naming the engine and the missing
variable NAMES -- never a value. No other engine is tried.

    python -m deploy.stt_engine              # start the configured engine
    python -m deploy.stt_engine --check      # only validate the choice
    python -m deploy.stt_engine --prefetch   # download the local model (whisper profile)
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from shared.stack_config import BY_NAME, STT_ENGINE_REQUIRED

REPO = Path(__file__).resolve().parents[1]
ENV = "STT_ENGINE"
DEFAULT_ENGINE = BY_NAME["STT_ENGINE"].default
DEFAULT_LANGUAGE = BY_NAME["STT_LANGUAGE"].default
DEFAULT_WHISPER_MODEL = BY_NAME["WHISPER_MODEL"].default
# The STT server's own audio input: PCM over TCP on loopback only
# (stt/fundusapps/stt_server/pcm_source.py), fed by the listen-only tap.
PCM_INPUT = "tcp:127.0.0.1:5053"


class EngineRefused(Exception):
    """The configured engine cannot start. The message names variables,
    never their values."""


@dataclass(frozen=True)
class Engine:
    name: str
    required: tuple[str, ...]
    command: Callable[[Mapping[str, str], str, int], list[str]]
    cwd: str
    note: str
    needs_modules: tuple[str, ...] = ()


ENGINES: dict[str, Engine] = {}


def register(engine: Engine) -> Engine:
    if engine.name in ENGINES:
        raise ValueError(f"engine {engine.name!r} registered twice")
    ENGINES[engine.name] = engine
    return engine


def _value(environ: Mapping[str, str], name: str, default: str) -> str:
    return (environ.get(name) or "").strip() or default


def _replay_command(environ, host, port):
    return [sys.executable, "-m", "deploy.replay_stt", "--host", host, "--port", str(port)]


def _speechmatics_command(environ, host, port):
    return [sys.executable, "-m", "fundusapps.stt_server", "--host", host, "--port", str(port),
            "speechmatics-rt", "--language", _value(environ, "STT_LANGUAGE", DEFAULT_LANGUAGE),
            "--max-speakers", "10"]


def _whisper_command(environ, host, port):
    return [sys.executable, "-m", "fundusapps.stt_server", "--host", host, "--port", str(port),
            "whisper", "--model", _value(environ, "WHISPER_MODEL", DEFAULT_WHISPER_MODEL),
            "--device", "cpu", "--compute_type", "int8",
            "--language", _value(environ, "STT_LANGUAGE", DEFAULT_LANGUAGE)]


# What the STT server (stt/fundusapps/stt_server) imports at start; the stt
# image installs it only when built for an engine that runs that server
# (deploy/Dockerfile, build argument STT_ENGINE).
STT_SERVER_MODULES = ("fastapi", "uvicorn", "jinja2", "numpy", "samplerate", "vosk", "websockets")

register(Engine(
    name="replay", required=STT_ENGINE_REQUIRED["replay"], command=_replay_command, cwd=".",
    note="invented meeting, no audio is processed and nothing leaves the machine"))
register(Engine(
    name="speechmatics-eu", required=STT_ENGINE_REQUIRED["speechmatics-eu"],
    command=_speechmatics_command, cwd="stt",
    note="audio is sent to Speechmatics' EU endpoint for transcription",
    needs_modules=STT_SERVER_MODULES))
register(Engine(
    name="whisper-local", required=STT_ENGINE_REQUIRED["whisper-local"],
    command=_whisper_command, cwd="stt",
    note="audio stays on this machine; the model is downloaded once",
    needs_modules=STT_SERVER_MODULES + ("faster_whisper",)))


def select(environ: Mapping[str, str], *,
           has_module: Callable[[str], bool] = lambda m: importlib.util.find_spec(m) is not None,
           ) -> Engine:
    name = _value(environ, "STT_ENGINE", DEFAULT_ENGINE)
    engine = ENGINES.get(name)
    if engine is None:
        known = ", ".join(sorted(ENGINES))
        raise EngineRefused(
            f"{ENV}={name[:40]!r} is not a known engine (known: {known}). "
            "Nothing was started and no other engine is tried.")
    missing = [v for v in engine.required if not (environ.get(v) or "").strip()]
    if missing:
        raise EngineRefused(
            f"{ENV}={engine.name} needs {', '.join(missing)} in .env. "
            "Nothing was started and no other engine is tried.")
    absent = [m for m in engine.needs_modules if not has_module(m)]
    if absent:
        raise EngineRefused(
            f"{ENV}={engine.name} needs {', '.join(absent)}, which this image does not have. "
            "The stt image is built per engine: run `docker compose up --build`. "
            "Nothing was started and no other engine is tried.")
    return engine


def process_env(environ: Mapping[str, str], host: str, port: int) -> dict:
    """The engine's environment: the service's own, plus the four settings
    `stt/fundusapps/stt_server/args.py` requires at import time."""
    env = dict(environ)
    env.update(STT_HOST=host, STT_PORT=str(port), SST_AUDIO_DEVICES=PCM_INPUT,
               STT_AUDIO_DEVICES_SR="16000")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO / "stt"), str(REPO),
                                                      env.get("PYTHONPATH", "")]))
    return env


def _exec(argv: list[str], cwd: Path, env: dict) -> None:   # pragma: no cover - replaces the process
    os.chdir(cwd)
    os.execvpe(argv[0], argv, env)


def _download(model: str) -> None:                          # pragma: no cover - network
    from faster_whisper.utils import download_model
    download_model(model)


def prefetch(environ: Mapping[str, str], *, download: Callable[[str], None] = _download,
             has_module: Callable[[str], bool] = lambda m: importlib.util.find_spec(m) is not None,
             ) -> str:
    """The whisper profile's one-shot model download. Returns what it did."""
    if _value(environ, "STT_ENGINE", DEFAULT_ENGINE) != "whisper-local":
        return "nothing to prefetch: STT_ENGINE is not whisper-local"
    select(environ, has_module=has_module)
    model = _value(environ, "WHISPER_MODEL", DEFAULT_WHISPER_MODEL)
    download(model)
    return f"whisper model {model} is ready"


def main(argv: list[str] | None = None, environ: Mapping[str, str] | None = None, *,
         run: Callable[[list[str], Path, dict], None] = _exec,
         has_module: Callable[[str], bool] = lambda m: importlib.util.find_spec(m) is not None,
         download: Callable[[str], None] = _download) -> int:
    ap = argparse.ArgumentParser(prog="python -m deploy.stt_engine")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=5051)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="validate the choice, start nothing")
    mode.add_argument("--prefetch", action="store_true", help="download the local Whisper model")
    a = ap.parse_args(argv)
    environ = os.environ if environ is None else environ
    try:
        if a.prefetch:
            print(f"stt: {prefetch(environ, download=download, has_module=has_module)}", flush=True)
            return 0
        engine = select(environ, has_module=has_module)
    except EngineRefused as e:
        print(f"stt: {e}", file=sys.stderr, flush=True)
        return 2
    if a.check:
        print(f"stt: engine {engine.name} is configured ({engine.note})", flush=True)
        return 0
    print(f"stt: starting engine {engine.name} ({engine.note})", flush=True)
    run(engine.command(environ, a.host, a.port), REPO / engine.cwd,
        process_env(environ, a.host, a.port))
    return 0


if __name__ == "__main__":
    sys.exit(main())
