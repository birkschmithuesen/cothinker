"""The variables of the Docker Compose stack: one registry, one `.env`.

Every variable a deployment sets lives in `VARS`, in one of the groups of
`GROUPS`. `.env.example` is generated from it (`python3 -m
shared.stack_config --write .env.example`, checked by `--check`), and
`tests/test_compose_file.py` checks `compose.yaml` and the `deploy/` entry
points against it: nothing reads a variable that is not listed here, and
nothing listed here is unused.

`config_groups(environ)` is what the operator console shows: per group a
state and the NAMES of the variables still missing -- never a value.
"""
from __future__ import annotations

import argparse
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True)
class Var:
    name: str
    group: str
    default: str
    secret: bool
    comment: str


GROUPS = {
    "agent": "Agent and language model",
    "stt": "Speech-to-text",
    "call": "Video call (profile jitsi)",
    "tokens": "Access tokens",
    "ports": "Ports on this machine (bound to 127.0.0.1)",
}
# The groups the operator console reports on (issue: agent / model, STT,
# video call, tokens). Ports have no "configured" state.
STATUS_GROUPS = ("agent", "stt", "call", "tokens")

# Which variables each STT engine needs (ADR 0028). deploy/stt_engine.py
# registers exactly these engines with exactly these requirements.
STT_ENGINE_REQUIRED: dict[str, tuple[str, ...]] = {
    "replay": (),
    "speechmatics-eu": ("SPEECHMATICS_API_KEY",),
    "whisper-local": (),
}
AGENT_MODES = ("fake", "api")
AGENT_API_REQUIRED = ("API_SERVER_KEY", "LLM_BASE_URL", "LLM_MODEL")
API_SERVER_KEY_MIN = 8
CALL_REQUIRED = ("JITSI_JWT_SECRET", "JICOFO_AUTH_PASSWORD", "JVB_AUTH_PASSWORD", "MEETING_TOKEN")
TOKEN_VARS = ("STAGE_TOKEN", "OPERATOR_TOKEN")

VARS: tuple[Var, ...] = (
    Var("COTHINKER_AGENT", "agent", "fake", False,
        "fake = recorded demo answers, no model, no key. api = every agent turn goes to the "
        "Hermes agent service (start it with `docker compose --profile hermes up`)."),
    Var("COTHINKER_AGENT_URL", "agent", "http://hermes:8642", False,
        "Agent API base URL. The default is the hermes service inside the compose network; "
        "its port is never published on the host."),
    Var("API_SERVER_KEY", "agent", "", True,
        "Shared key between CoThinker and the Hermes API server, at least 8 characters "
        "(e.g. the output of `openssl rand -hex 16`). Needed when COTHINKER_AGENT=api."),
    Var("LLM_BASE_URL", "agent", "", False,
        "Any OpenAI-compatible endpoint including its /v1 path: a hosted provider, or a local "
        "Ollama, vLLM or llama.cpp server. Needed when COTHINKER_AGENT=api."),
    Var("LLM_API_KEY", "agent", "", True,
        "Key for LLM_BASE_URL. Leave empty for a local server without authentication."),
    Var("LLM_MODEL", "agent", "", False,
        "Model name as LLM_BASE_URL knows it. Needed when COTHINKER_AGENT=api."),
    Var("STT_ENGINE", "stt", "replay", False,
        "replay = the invented demo meeting, no audio, no key. speechmatics-eu = Speechmatics "
        "realtime, EU endpoint (needs SPEECHMATICS_API_KEY). whisper-local = Whisper on this "
        "machine (`docker compose --profile whisper up` fetches the model first). The stt "
        "image is built per engine. docs/self-hosting.md says "
        "what each engine does with the audio. A wrong or incomplete choice stops the stt "
        "service; no other engine is ever tried."),
    Var("STT_LANGUAGE", "stt", "en", False,
        "Language of the meeting, for speechmatics-eu and whisper-local."),
    Var("SPEECHMATICS_API_KEY", "stt", "", True,
        "Speechmatics key, only for STT_ENGINE=speechmatics-eu."),
    Var("WHISPER_MODEL", "stt", "small", False,
        "faster-whisper model name for STT_ENGINE=whisper-local; downloaded once on first start."),
    Var("JITSI_PUBLIC_URL", "call", "https://meet.example.org", False,
        "Public HTTPS address of the video call. DNS and TLS for it are yours to set up "
        "(docs/self-hosting.md)."),
    Var("JITSI_HTTP_PORT", "call", "8000", False, "Host port of the Jitsi web service (HTTP)."),
    Var("JITSI_HTTPS_PORT", "call", "8443", False, "Host port of the Jitsi web service (HTTPS)."),
    Var("JVB_ADVERTISE_IPS", "call", "", False,
        "Public IP address of this machine for the media bridge (UDP port 10000), "
        "e.g. 203.0.113.10."),
    Var("JITSI_JWT_SECRET", "call", "", True,
        "Secret the meeting page signs participants' join tokens with."),
    Var("JICOFO_AUTH_PASSWORD", "call", "", True, "Internal Jitsi password (any long random string)."),
    Var("JVB_AUTH_PASSWORD", "call", "", True, "Internal Jitsi password (any long random string)."),
    Var("MEETING_ROOM", "call", "demo-room", False, "Room name of the meeting."),
    Var("MEETING_TOKEN", "call", "", False,
        "Token in the meeting page link (?t=...); printed in the start log as part of the link."),
    Var("STAGE_TOKEN", "tokens", "", False,
        "Token in the stage link. Empty = a new random token at every start. The link is "
        "printed in the start log."),
    Var("OPERATOR_TOKEN", "tokens", "", False,
        "Token of the operator console. Empty = a new random token at every start. The link "
        "is printed in the start log."),
    Var("STAGE_PORT", "ports", "8020", False, "Host port of the stage page."),
    Var("CONTRACT_PORT", "ports", "8092", False, "Host port of the surface contract API (with /docs)."),
    Var("OPERATOR_PORT", "ports", "8093", False, "Host port of the operator console."),
    Var("MEETING_PORT", "ports", "8094", False, "Host port of the meeting page (profile jitsi)."),
)

BY_NAME = {v.name: v for v in VARS}


def secret_names() -> tuple[str, ...]:
    return tuple(v.name for v in VARS if v.secret)


def _set(environ: Mapping[str, str], name: str) -> bool:
    return bool((environ.get(name) or "").strip())


def _value(environ: Mapping[str, str], name: str) -> str:
    return (environ.get(name) or "").strip() or BY_NAME[name].default


def _group(name: str, state: str, missing: list[str]) -> dict:
    return {"name": name, "title": GROUPS[name], "state": state, "missing": missing}


def config_groups(environ: Mapping[str, str]) -> list[dict]:
    """Per status group: `state` (demo | off | configured | incomplete |
    generated) and `missing` (variable names). Never a value."""
    out = []
    mode = _value(environ, "COTHINKER_AGENT")
    if mode == "fake":
        out.append(_group("agent", "demo", []))
    elif mode == "api":
        missing = [n for n in AGENT_API_REQUIRED if not _set(environ, n)]
        if "API_SERVER_KEY" not in missing and len(_value(environ, "API_SERVER_KEY")) < API_SERVER_KEY_MIN:
            missing.insert(0, "API_SERVER_KEY")
        out.append(_group("agent", "incomplete" if missing else "configured", missing))
    else:
        out.append(_group("agent", "incomplete", ["COTHINKER_AGENT"]))

    engine = _value(environ, "STT_ENGINE")
    if engine == "replay":
        out.append(_group("stt", "demo", []))
    elif engine in STT_ENGINE_REQUIRED:
        missing = [n for n in STT_ENGINE_REQUIRED[engine] if not _set(environ, n)]
        out.append(_group("stt", "incomplete" if missing else "configured", missing))
    else:
        out.append(_group("stt", "incomplete", ["STT_ENGINE"]))

    missing = [n for n in CALL_REQUIRED if not _set(environ, n)]
    state = ("off" if len(missing) == len(CALL_REQUIRED)
             else "incomplete" if missing else "configured")
    out.append(_group("call", state, missing))

    missing = [n for n in TOKEN_VARS if not _set(environ, n)]
    out.append(_group("tokens", "generated" if missing else "configured", missing))
    return out


HEADER = """\
# CoThinker -- configuration of the Docker Compose stack.
#
# Copy this file to .env (never commit .env) and fill in what you need.
# Without a .env, `docker compose up` runs the zero-key demo: an invented
# meeting, recorded agent answers, no accounts, no keys.
# Generated from shared/stack_config.py -- edit it there, then run
#   python3 -m shared.stack_config --write .env.example
"""


def render_env_example() -> str:
    parts = [HEADER]
    for group, title in GROUPS.items():
        parts.append(f"\n# ---- {title} ----\n")
        for var in (v for v in VARS if v.group == group):
            parts.append("\n" + textwrap.fill(var.comment, width=96, initial_indent="# ",
                                              subsequent_indent="# ",
                                              break_on_hyphens=False) + "\n")
            parts.append(f"{var.name}={var.default}\n")
    return "".join(parts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m shared.stack_config")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", metavar="PATH")
    mode.add_argument("--check", metavar="PATH")
    a = ap.parse_args(argv)
    text = render_env_example()
    if a.write:
        Path(a.write).write_text(text, encoding="utf-8")
        return 0
    if Path(a.check).read_text(encoding="utf-8") != text:
        print(f"{a.check} is out of date: python3 -m shared.stack_config --write {a.check}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
