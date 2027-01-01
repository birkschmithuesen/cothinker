# CoThinker — InScribe production surface: session host
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One `SessionRuntime` per group, the group's tool scope and its agent
profile (ADR 0018).

`SessionHost.start_group` builds the runtime from the inscribe template's
production format, registers the group's scope (own bearer token) in the
`ScopeRegistry`, and writes the group's agent profile, including the MCP
server entry, into the group's private directory under the configured data
root. The app mounts `host.router()` and looks groups up with
`host.group_for_token(link_token)`.

`feed_final` is the seam a later audio task connects to: the raw transcript
record first (the evidence), then the `utterance` event for the blocks.
Nothing here depends on speech recognition. Conversation text never goes
into an event trace.

`operator_token` (issue #110) is one token for the whole host, distinct
from a group's own `link_token`: it is what lets the operator dashboard
(`dashboard.py`) reach every group's data instead of one group's page.
`groups()` is the registry snapshot that read-only consumer needs.

`llm_for` gives a block its model by package id (`RuntimeConfig.llm_for`);
the deployment decides it, tests pass a fake; without it `condense` traces
`condense_no_llm` and the interview stays a raw transcript.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping

from shared.plugin_registry import load_plugin
from shared.kernel import Plugin
from shared.instance import InstanceConfig
from shared.profiles import materialize_session, mcp_server_entry
from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.surface import Surface, ViewIntent
from shared.templates import load_template
from shared.tool_api import ScopeRegistry, tool_router

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = REPO_ROOT / "templates" / "inscribe"
TEMPLATE_PATH = TEMPLATE_DIR / "template.toml"
PRODUCTION_FORMAT = "production"
AGENT_ROLE = "main"

GROUP_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
PROFILE_DIRNAME = "agent-profile"
SESSION_DIRNAME = "session"
RAW_TRANSCRIPT_NAME = "transcript.raw.jsonl"


@dataclass
class Group:
    group_id: str
    link_token: str
    scope_token: str
    language: str
    group_dir: Path
    runtime: SessionRuntime
    profile_dir: Path
    profile_files: list[Path] = field(default_factory=list)
    _raw_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    #: Set by whoever attaches per-group state outside this module (the
    #: audio session, today) that must end when the group does. Called once,
    #: before the runtime stops; a failure is logged, never raised.
    on_stop: Callable[[], None] | None = field(default=None, repr=False, compare=False)

    @property
    def raw_transcript_path(self) -> Path:
        return self.group_dir / RAW_TRANSCRIPT_NAME


class SessionHost:
    def __init__(self, *, data_root: Path, instance: InstanceConfig,
                 tool_url: str,
                 template_path: Path = TEMPLATE_PATH,
                 core_root: Path = REPO_ROOT,
                 surfaces_for: Callable[[str], list[Surface]] | None = None,
                 sink: Callable[[str, ViewIntent], None] | None = None,
                 trace: Callable[[str, Mapping], None] | None = None,
                 clock: Callable[[], float] = time.time,
                 log: Callable[[str], None] = print,
                 load: Callable[[str], Plugin] = load_plugin,
                 operator_token: str | None = None,
                 llm_for: Callable[[str], object] | None = None) -> None:
        self._llm_for = llm_for
        self.data_root = Path(data_root)
        self.instance = instance
        self.tool_url = tool_url
        self.template_path = Path(template_path)
        self.core_root = Path(core_root)
        self._surfaces_for = surfaces_for
        self._sink = sink
        self._trace = trace
        self._clock = clock
        self._log = log
        self._load = load
        self._operator_token = operator_token
        self.registry = ScopeRegistry()
        self._groups: dict[str, Group] = {}
        self._starting: set[str] = set()
        self._lock = threading.Lock()

    # -- lookup ------------------------------------------------------------
    def group_for_token(self, token: str) -> Group | None:
        """The group a link token belongs to, else None. Constant-time compare
        per group; never raises for odd input."""
        if not isinstance(token, str) or not token:
            return None
        found = None
        with self._lock:
            for group in self._groups.values():
                if hmac.compare_digest(token.encode("utf-8"), group.link_token.encode("utf-8")):
                    found = group
        return found

    def group(self, group_id: str) -> Group | None:
        with self._lock:
            return self._groups.get(group_id)

    def groups(self) -> list[Group]:
        """A snapshot of every started group, for the operator dashboard
        (issue #110), which looks across all of them rather than one."""
        with self._lock:
            return list(self._groups.values())

    def verify_operator_token(self, token: str) -> bool:
        """Constant-time compare against the configured operator token.
        False for any input when none is configured, the same as for a
        wrong one -- callers turn both into the same 404, never a
        different status for "wrong token" vs "no dashboard configured"."""
        if not isinstance(token, str) or not token or not self._operator_token:
            return False
        return hmac.compare_digest(token.encode("utf-8"), self._operator_token.encode("utf-8"))

    def router(self):
        """The tool router (ADR 0018) for the app to include."""
        return tool_router(self.registry)

    # -- session start -------------------------------------------------------
    def start_group(self, group_id: str, link_token: str, *, language: str = "en") -> Group:
        if not GROUP_ID.match(group_id):
            raise ValueError(f"invalid group id {group_id!r}")
        if not link_token:
            raise ValueError("empty link token")
        with self._lock:
            if group_id in self._groups or group_id in self._starting:
                raise ValueError(f"group {group_id!r} already started")
            if any(hmac.compare_digest(link_token.encode(), g.link_token.encode())
                   for g in self._groups.values()):
                raise ValueError("link token already in use")
            self._starting.add(group_id)        # reserved until it is in _groups
        try:
            return self._start_reserved(group_id, link_token, language)
        finally:
            with self._lock:
                self._starting.discard(group_id)

    def _start_reserved(self, group_id: str, link_token: str, language: str) -> Group:
        group_dir = self.data_root / "groups" / group_id
        profile_dir = group_dir / PROFILE_DIRNAME
        group_dir.mkdir(parents=True, exist_ok=True)
        try:
            group_dir.chmod(0o700)
        except OSError:
            pass

        sink = None
        if self._sink is not None:
            outer = self._sink
            sink = lambda intent: outer(group_id, intent)  # noqa: E731
        runtime = SessionRuntime(
            RuntimeConfig(
                template=load_template(self.template_path, format=PRODUCTION_FORMAT),
                session_dir=group_dir / SESSION_DIRNAME, instance=self.instance,
                group_dir=group_dir, language=language, sink=sink,
                trace=self._trace, clock=self._clock, log=self._log,
                llm_for=self._llm_for),
            surfaces=self._surfaces_for(group_id) if self._surfaces_for else (),
            load=self._load)
        runtime.start()

        scope_token = secrets.token_urlsafe(32)
        try:
            self.registry.register(group_id, scope_token, runtime)
            template = runtime.cfg.template
            files = materialize_session(
                AGENT_ROLE, self.instance, profile_dir, rules=template.rules,
                language=language, template_dir=self.template_path.parent,
                mcp=mcp_server_entry(self.tool_url, group_id, self.core_root),
                token=scope_token)
        except BaseException:
            # nothing may stay running or registered for a group that never started
            self.registry.unregister(group_id)
            runtime.stop()
            raise

        group = Group(group_id=group_id, link_token=link_token, scope_token=scope_token,
                      language=language, group_dir=group_dir, runtime=runtime,
                      profile_dir=profile_dir, profile_files=files)
        with self._lock:
            self._groups[group_id] = group
        return group

    def stop_group(self, group_id: str) -> None:
        with self._lock:
            group = self._groups.pop(group_id, None)
        self.registry.unregister(group_id)
        if group is not None:
            if group.on_stop is not None:
                try:
                    group.on_stop()
                except Exception as e:  # noqa: BLE001 -- the runtime stops either way
                    self._log(f"stop_group: on_stop failed: {type(e).__name__}")
            group.runtime.stop()

    # -- recognised speech ---------------------------------------------------
    def feed_final(self, group: Group, final: Mapping[str, object]) -> None:
        """One recognised final (a plain dict: `text`, optional `speaker`,
        `turn_id`, `t_start`, `t_end`, `at`). The raw transcript record is
        written and flushed first and a failure propagates (it is the
        evidence); only then the `utterance` event reaches the blocks. A
        block failing never costs a transcript line."""
        text = final.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("final without text")
        record = {
            "text": text,
            "speaker": final.get("speaker"),
            "turn_id": final.get("turn_id"),
            "t_start": final.get("t_start"),
            "t_end": final.get("t_end"),
            "at": final.get("at") if final.get("at") is not None else self._clock(),
        }
        line = json.dumps(record, ensure_ascii=False) + "\n"
        with group._raw_lock:
            fd = os.open(group.raw_transcript_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
            # dispatched under the same lock, so blocks see the finals of a
            # group in the order the transcript has them
            try:
                group.runtime.dispatch("utterance", record)
            except Exception as e:  # noqa: BLE001 -- dispatch already never raises
                self._log(f"feed_final: dispatch failed: {type(e).__name__}")
