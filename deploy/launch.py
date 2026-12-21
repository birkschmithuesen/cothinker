"""Start one service of the Docker Compose stack.

    python -m deploy.launch consumer|stage|contract|operator|meeting|tap [--data DIR]

Each subcommand builds the command line and environment of an existing
entry point (`gateway/consumer.py`, `stage/stage.py`, `surfaces.contract`,
`surfaces.operator`) and replaces itself with it. Paths inside the shared
data volume are fixed here, not configured; what a deployment configures
comes from `.env` (shared/stack_config.py) through `compose.yaml`.

The agent switch (`COTHINKER_AGENT`): `fake` runs `tests/fake_worker.py`
with the invented meeting's recorded answers; `api` runs
`gateway/api_worker.py`, which sends every turn to the Hermes agent service
through the Agent API (ADR 0005). Anything else, or `api` without its URL
and key, stops with exit code 2 and the variable names -- never a value.
"""
from __future__ import annotations

import argparse
import os
import secrets
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Callable, Mapping
from urllib.parse import urlsplit

from shared.stack_config import API_SERVER_KEY_MIN, BY_NAME

REPO = Path(__file__).resolve().parents[1]
MEETING = REPO / "deploy" / "demo" / "meeting.jsonl"
INSTANCE = REPO / "instances" / "example"
STT_URL = "http://stt:5051"
PROJECT = "demo"
TITLE = "Demo meeting"
STAGE_PORT_IN = 8020
CONTRACT_PORT_IN = 8092
OPERATOR_PORT_IN = 8093
MEETING_PORT_IN = 8094
CDP_PORT = 9223


class Refused(Exception):
    """A service cannot start with this configuration."""


def _value(environ: Mapping[str, str], name: str) -> str:
    return (environ.get(name) or "").strip() or BY_NAME[name].default


def layout(data: Path) -> dict[str, Path]:
    return {"project": data / "project", "entities": data / "entities",
            "run": data / "run", "spool": data / "spool"}


def prepare(data: Path, *, git_init: bool) -> dict[str, Path]:
    paths = layout(data)
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    if git_init and not (paths["project"] / ".git").exists():
        subprocess.run(["git", "init", "-q", str(paths["project"])], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return paths


def worker_command(environ: Mapping[str, str]) -> tuple[str, dict]:
    """`(--worker-command, extra env)` for `COTHINKER_AGENT`."""
    mode = _value(environ, "COTHINKER_AGENT")
    py = shlex.quote(sys.executable)
    if mode == "fake":
        return (f"{py} {shlex.quote(str(REPO / 'tests' / 'fake_worker.py'))}",
                {"FAKE_WORKER_SCRIPT": str(MEETING)})
    if mode == "api":
        if len((environ.get("API_SERVER_KEY") or "").strip()) < API_SERVER_KEY_MIN:
            raise Refused(f"COTHINKER_AGENT=api needs API_SERVER_KEY in .env "
                          f"(at least {API_SERVER_KEY_MIN} characters).")
        return (f"{py} {shlex.quote(str(REPO / 'gateway' / 'api_worker.py'))}",
                {"COTHINKER_AGENT_URL": _value(environ, "COTHINKER_AGENT_URL")})
    raise Refused(f"COTHINKER_AGENT={mode[:20]!r} is neither 'fake' nor 'api'.")


def consumer(environ: Mapping[str, str], data: Path) -> tuple[list[str], dict]:
    command, extra = worker_command(environ)
    paths = prepare(data, git_init=True)
    env = dict(environ, **extra,
               COTHINKER_INSTANCE_DIR=str(INSTANCE),
               COTHINKER_ENTITIES=str(paths["entities"]),
               COTHINKER_PROJECT_DIR=str(paths["project"]),
               COTHINKER_SESSION_POINTER=str(paths["run"] / "session.path"),
               GIT_AUTHOR_NAME="CoThinker Demo", GIT_AUTHOR_EMAIL="demo@example.invalid",
               GIT_COMMITTER_NAME="CoThinker Demo", GIT_COMMITTER_EMAIL="demo@example.invalid")
    argv = [sys.executable, str(REPO / "gateway" / "consumer.py"), "--stt", STT_URL,
            "--project", PROJECT, "--title", TITLE, "--participants", "",
            "--worker-command", command, "--spool-dir", str(paths["spool"])]
    return argv, env


def stage(environ: Mapping[str, str], data: Path,
          token_factory: Callable[[], str] = lambda: secrets.token_urlsafe(16),
          ) -> tuple[list[str], dict, str]:
    paths = prepare(data, git_init=False)
    token = (environ.get("STAGE_TOKEN") or "").strip() or token_factory()
    env = dict(environ, COTHINKER_PROJECT_DIR=str(paths["project"]),
               COTHINKER_ENTITIES=str(paths["entities"]))
    argv = [sys.executable, str(REPO / "stage" / "stage.py"), "--project", PROJECT,
            "--host", "0.0.0.0", "--port", str(STAGE_PORT_IN), "--token", token,
            "--spool-dir", str(paths["spool"])]
    banner = (f"CoThinker is running. Open the stage: "
              f"http://localhost:{_value(environ, 'STAGE_PORT')}/?t={token}")
    return argv, env, banner


def contract(environ: Mapping[str, str], data: Path) -> tuple[list[str], dict, str]:
    paths = prepare(data, git_init=False)
    env = dict(environ, COTHINKER_SPOOL_DIR=str(paths["spool"]))
    argv = [sys.executable, "-m", "surfaces.contract", "--live-pointer",
            str(paths["run"] / "session.path"), "--host", "0.0.0.0",
            "--port", str(CONTRACT_PORT_IN)]
    banner = (f"Surface contract API docs: "
              f"http://localhost:{_value(environ, 'CONTRACT_PORT')}/docs")
    return argv, env, banner


def operator(environ: Mapping[str, str], token_dir: Path,
             token_factory: Callable[[], str] = lambda: secrets.token_urlsafe(16),
             ) -> tuple[list[str], dict, str]:
    token = (environ.get("OPERATOR_TOKEN") or "").strip() or token_factory()
    token_dir.mkdir(parents=True, exist_ok=True)
    token_file = token_dir / "operator.token"
    fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(token + "\n")
    argv = [sys.executable, "-m", "surfaces.operator", "--fixtures", "--config-from-env",
            "--console-dir", str(REPO / "surfaces" / "operator_console"),
            "--token-file", str(token_file), "--host", "0.0.0.0",
            "--port", str(OPERATOR_PORT_IN)]
    banner = (f"Operator console: http://localhost:{_value(environ, 'OPERATOR_PORT')}"
              f"/console/index.html?token={token}")
    return argv, dict(environ), banner


def startup_summary(environ: Mapping[str, str]) -> str:
    """One line on what this stack runs: STT engine, language and model,
    agent, template and its blocks, demo or not. Names and flags only --
    no key, token or URL is read into it. The template is the session
    host's default: compose.yaml passes no template setting to the stack."""
    from gateway.block_host_wiring import template_path_for
    from shared.templates import load_template
    engine = _value(environ, "STT_ENGINE")
    agent = _value(environ, "COTHINKER_AGENT")
    if engine == "replay":
        model = "recorded demo answers"
    elif engine == "whisper-local":
        model = _value(environ, "WHISPER_MODEL")
    else:
        model = "provider default"
    llm = "recorded demo answers" if agent == "fake" else (_value(environ, "LLM_MODEL") or "unset")
    path = template_path_for(None)
    name = path.parent.name
    try:
        tpl = load_template(path)
        blocks = ", ".join(b.id for b in tpl.blocks)
    except Exception:
        blocks = "unavailable"
    demo = "yes" if engine == "replay" or agent == "fake" else "no"
    return (f"STT: {engine} ({_value(environ, 'STT_LANGUAGE')}), model: {model}; "
            f"agent: {agent}, model: {llm}; template: {name}; blocks: {blocks}; demo: {demo}")


def _require(environ: Mapping[str, str], names: tuple[str, ...], what: str) -> None:
    missing = [n for n in names if not (environ.get(n) or "").strip()]
    if missing:
        raise Refused(f"{what} needs {', '.join(missing)} in .env.")


def meeting(environ: Mapping[str, str],
            token_factory: Callable[[], str] = lambda: secrets.token_urlsafe(16),
            ) -> tuple[list[str], dict, str]:
    """Profile jitsi: the call-only meeting page and its session endpoint
    (demo/session_server.py, ADR 0021). The page never links the stage, so
    without a configured STAGE_TOKEN the endpoint gets a throwaway one."""
    _require(environ, ("JITSI_JWT_SECRET", "MEETING_TOKEN"), "the jitsi profile")
    token = (environ.get("MEETING_TOKEN") or "").strip()
    env = dict(environ,
               DEMO_TOKEN=token,
               DEMO_DOMAIN=urlsplit(_value(environ, "JITSI_PUBLIC_URL")).netloc,
               DEMO_ROOM=_value(environ, "MEETING_ROOM"),
               STAGE_TOKEN=(environ.get("STAGE_TOKEN") or "").strip() or token_factory(),
               DEMO_SESSION_HOST="0.0.0.0", DEMO_SESSION_PORT=str(MEETING_PORT_IN),
               DEMO_PAGE_FILE=str(REPO / "demo" / "page" / "index.html"))
    argv = [sys.executable, str(REPO / "demo" / "session_server.py")]
    banner = (f"Meeting page: http://localhost:{_value(environ, 'MEETING_PORT')}"
              f"/meeting/?t={token}")
    return argv, env, banner


def tap(environ: Mapping[str, str], profile_dir: Path) -> tuple[list[str], list[str], dict]:
    """Profile jitsi: Chromium plus the listen-only tap (stt/fundusapps/bbb_tap),
    joining the room as "Robo" and feeding its audio to the STT server on
    loopback. `(chromium argv, tap argv, tap env)`; the join URL travels in
    the environment, never on a command line."""
    if _value(environ, "STT_ENGINE") == "replay":
        raise Refused("the listen-only tap needs STT_ENGINE=speechmatics-eu or whisper-local; "
                      "with replay nothing would transcribe the call.")
    _require(environ, ("JITSI_JWT_SECRET",), "the listen-only tap")
    from demo.session_server import robo_join_url
    join = robo_join_url({"DEMO_ROOM": _value(environ, "MEETING_ROOM"),
                          "JITSI_JWT_SECRET": (environ.get("JITSI_JWT_SECRET") or "").strip(),
                          "DEMO_PUBLIC_URL": _value(environ, "JITSI_PUBLIC_URL")})
    chromium = ["chromium", "--headless=new", "--no-sandbox", f"--remote-debugging-port={CDP_PORT}",
                f"--user-data-dir={profile_dir}", "--autoplay-policy=no-user-gesture-required",
                "--use-fake-ui-for-media-stream", "--no-first-run", "--no-default-browser-check",
                "--mute-audio"]
    argv = [sys.executable, "-m", "fundusapps.bbb_tap", "--pcm", "tcp:127.0.0.1:5053",
            "--cdp", f"http://127.0.0.1:{CDP_PORT}", "--name", "Robo", "--no-record",
            "--join-timeout", "120"]
    env = dict(environ, BBB_JOIN_URL=join,
               PYTHONPATH=os.pathsep.join([str(REPO / "stt"), str(REPO)]))
    return chromium, argv, env


def _exec(argv: list[str], env: dict) -> None:   # pragma: no cover - replaces the process
    os.chdir(REPO)
    os.execvpe(argv[0], argv, env)


def _start_chromium(argv: list[str]) -> None:    # pragma: no cover - needs Chromium
    subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{CDP_PORT}/json/version"
    for _ in range(60):
        try:
            urllib.request.urlopen(url, timeout=2).close()
            return
        except OSError:
            time.sleep(0.5)
    raise Refused("Chromium did not open its debugging port within 30 s.")


SERVICES = ("consumer", "stage", "contract", "operator", "meeting", "tap")


def main(argv: list[str] | None = None, environ: Mapping[str, str] | None = None, *,
         run: Callable[[list[str], dict], None] = _exec,
         start_browser: Callable[[list[str]], None] = _start_chromium) -> int:
    ap = argparse.ArgumentParser(prog="python -m deploy.launch")
    ap.add_argument("service", choices=SERVICES)
    ap.add_argument("--data", default="/data", help="the shared data volume")
    ap.add_argument("--token-dir", default=tempfile.gettempdir())
    a = ap.parse_args(argv)
    environ = os.environ if environ is None else environ
    data = Path(a.data)
    banner = ""
    try:
        if a.service == "consumer":
            child, env = consumer(environ, data)
        elif a.service == "stage":
            child, env, banner = stage(environ, data)
        elif a.service == "contract":
            child, env, banner = contract(environ, data)
        elif a.service == "operator":
            child, env, banner = operator(environ, Path(a.token_dir))
        elif a.service == "meeting":
            child, env, banner = meeting(environ)
        else:
            chromium, child, env = tap(environ, Path(a.token_dir) / "chromium-profile")
            start_browser(chromium)
    except Refused as e:
        print(f"{a.service}: {e}", file=sys.stderr, flush=True)
        return 2
    if banner:
        print(banner, flush=True)
    if a.service in ("consumer", "stage"):
        print(startup_summary(environ), flush=True)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO), env.get("PYTHONPATH", "")]))
    run(child, env)
    return 0


if __name__ == "__main__":
    sys.exit(main())
