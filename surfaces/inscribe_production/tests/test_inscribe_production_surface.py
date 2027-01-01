# CoThinker — tests for the InScribe production surface (issue #108)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The InScribe production surface: static pages taken over unchanged from
the previous long-format application, and the design states it declares.

python3 -m pytest -q surfaces/inscribe_production/tests/test_inscribe_production_surface.py
"""
from __future__ import annotations

import hashlib
import re
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.design_gate import reference_diff  # noqa: E402

SURFACE = REPO / "surfaces" / "inscribe_production"
STATIC = SURFACE / "static"
SOURCES = STATIC / "SOURCES.toml"
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"

# The one deviation hygiene may force on a source string: the named
# replacement of a real name, date, card id or developer-box path inside a
# comment. Each marker is counted in the manifest (see SOURCES.toml header).
SCRUB_MARKERS = {
    "scrubbed_name": "(scrubbed-name)",
    "scrubbed_date": "(scrubbed-date)",
    "scrubbed_card": "(scrubbed-card)",
    "scrubbed_path": "(scrubbed-path)",
}
PLACEHOLDER = re.compile(r"__[A-Z][A-Z_]*__")
FORMAT_FIELD = re.compile(r"(?<!\{)\{([a-z_]+)\}(?!\})")
TABS = ("chat", "workbench", "script", "cothinker", "listening")
VIEWPORTS = ("mobile", "laptop")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_extracted_static_equals_inline_source():
    """Every static file matches the recorded hash of the inline string it
    was extracted from; the only allowed difference is a named, counted
    comment scrub. Checked from the committed manifest alone."""
    manifest = tomllib.loads(SOURCES.read_text(encoding="utf-8"))
    entries = manifest["file"]
    assert entries, "manifest lists no static files"

    listed = [e["path"] for e in entries]
    assert len(listed) == len(set(listed)), "a static file is listed twice"
    on_disk = sorted(
        p.name for p in STATIC.iterdir() if p.is_file() and p.name != SOURCES.name
    )
    assert sorted(listed) == on_disk, "manifest and static/ directory differ"

    for entry in entries:
        path = STATIC / entry["path"]
        data = path.read_bytes()
        text = data.decode("utf-8")
        assert entry["source"].startswith("previous-implementation:"), entry["path"]
        assert re.fullmatch(r"[0-9a-f]{64}", entry["source_sha256"]), entry["path"]
        assert _sha256(data) == entry["sha256"], f"{entry['path']}: file changed"

        scrubbed = {k: entry.get(k, 0) for k in SCRUB_MARKERS}
        if entry.get("deviation") is None:
            assert entry["source_sha256"] == entry["sha256"], (
                f"{entry['path']}: differs from its source without a named deviation"
            )
            assert not any(scrubbed.values()), entry["path"]
        else:
            assert entry["deviation"] == "comment-scrub", entry["path"]
            assert entry["source_sha256"] != entry["sha256"], entry["path"]
            assert sum(scrubbed.values()) > 0, entry["path"]
        for key, marker in SCRUB_MARKERS.items():
            assert text.count(marker) == scrubbed[key], (
                f"{entry['path']}: {key} count does not match the manifest"
            )

        convention = entry["convention"]
        assert convention in ("none", "replace", "format"), entry["path"]
        found = set(PLACEHOLDER.findall(text))
        fields = set(FORMAT_FIELD.findall(text))
        if convention == "replace":
            assert found == set(entry["placeholders"]), entry["path"]
        else:
            assert not found, f"{entry['path']}: undeclared __X__ placeholder"
        if convention == "format":
            assert fields == set(entry["format_fields"]), entry["path"]


def _production_phase_ids() -> list[str]:
    template = tomllib.loads(TEMPLATE.read_text(encoding="utf-8"))
    return [p["id"] for p in template["phases"] if p["format"] == "production"]


def test_states_toml_declares_every_phase_state():
    """The design gate's state list holds five group states per production
    phase of the template (chat, workbench, script, co-thinker, listening),
    the paused interview state, the two script edit states, one monitor state per phase and the ticker
    (and nothing else), and both viewports are declared."""
    phases = _production_phase_ids()
    assert phases, "template declares no production phases"

    expected = {f"group-{phase}-{tab}" for phase in phases for tab in TABS}
    # the page hides the CoThinker tab in these phases (page.py COTHINKER_PHASES)
    expected -= {"group-interviews-cothinker", "group-script-cothinker"}
    expected |= {"group-interviews-paused"}
    expected |= {"script-edit-de", "script-edit-en"}
    expected |= {f"dashboard-{phase}" for phase in phases}
    expected |= {"dashboard-ticker"}
    # the chat after the phase-complete offer, for the phases that offer a stage
    expected |= {f"group-{phase}-chat-{step}" for phase in ("terms", "questions", "interviews", "frame")
                 for step in ("phase-complete", "after-continue",
                              "after-change-something-first", "renewed-after-a-change")}
    assert len(expected) == 60
    declared = reference_diff.load_states(SURFACE / "states.toml")
    assert declared == expected

    doc = tomllib.loads((SURFACE / "states.toml").read_text(encoding="utf-8"))
    assert len(doc["states"]) == len(expected), "a state is declared twice"
    assert set(doc["viewports"]) == set(VIEWPORTS)
    for name in VIEWPORTS:
        assert doc["viewports"][name]["width"] > 0
        assert doc["viewports"][name]["height"] > 0
    assert doc["viewports"]["mobile"]["width"] < doc["viewports"]["laptop"]["width"]


# --- session host and limits (step 2) ---------------------------------------

import json  # noqa: E402

import pytest  # noqa: E402
import yaml  # noqa: E402

from shared import instance as shared_instance  # noqa: E402
from surfaces.inscribe_production import limits  # noqa: E402
from surfaces.inscribe_production.session_host import SessionHost  # noqa: E402

EXAMPLE_INSTANCE = REPO / "instances" / "example"
TOOL_URL = "http://127.0.0.1:9"


class _Probe:
    """A block that records, at the moment an utterance reaches it, what the
    raw transcript file of its group already holds."""

    api_version = 1

    def __init__(self, block_id, transcript_path_of):
        self.id = block_id
        self._path_of = transcript_path_of
        self.seen = []

    def start(self, ctx, config):
        pass

    def on_event(self, ev):
        if ev.kind == "utterance":
            path = self._path_of()
            self.seen.append(path.read_text(encoding="utf-8") if path.exists() else None)
        return ()

    def stop(self):
        pass


def _host(tmp_path, probes=None, load=None):
    from shared.kernel import PluginError

    holder = {}

    def probe_path():
        return holder["group"].raw_transcript_path

    def default_load(block_id):
        if block_id != "capture-terms":
            raise PluginError(f"no block registered for {block_id!r}")
        probe = _Probe(block_id, probe_path)
        if probes is not None:
            probes.append(probe)
        return probe

    host = SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(EXAMPLE_INSTANCE),
                       tool_url=TOOL_URL, log=lambda m: None,
                       load=load or default_load)
    return host, holder


def test_final_reaches_raw_transcript_before_blocks(tmp_path):
    probes = []
    host, holder = _host(tmp_path, probes)
    group = host.start_group("group-a", "link-token-a")
    holder["group"] = group

    host.feed_final(group, {"text": "Ada proposes a lantern.", "speaker": "Ada", "turn_id": 1})
    host.feed_final(group, {"text": "Ben agrees.", "speaker": "Ben", "turn_id": 2})

    (probe,) = probes
    assert len(probe.seen) == 2
    first, second = probe.seen
    # when the block saw each utterance, that record was already on disk
    assert first is not None and "Ada proposes a lantern." in first
    assert second.count("\n") == 2 and "Ben agrees." in second
    stored = [json.loads(line) for line in
              group.raw_transcript_path.read_text(encoding="utf-8").splitlines()]
    assert [r["speaker"] for r in stored] == ["Ada", "Ben"]
    assert group.raw_transcript_path.is_relative_to(tmp_path / "data")
    assert not group.raw_transcript_path.is_relative_to(REPO)

    with pytest.raises(ValueError):
        host.feed_final(group, {"text": "  "})


def test_session_host_registers_scope_and_writes_agent_profile(tmp_path):
    host, _ = _host(tmp_path)
    group = host.start_group("group-a", "link-token-a", language="en")
    other = host.start_group("group-b", "link-token-b", language="en")

    # link-token lookup: valid -> the group, anything else -> None
    assert host.group_for_token("link-token-a") is group
    assert host.group_for_token("link-token-b") is other
    assert host.group_for_token("nope") is None
    assert host.group_for_token("") is None

    # the scope is registered with its own bearer token, distinct from the link
    assert group.scope_token != group.link_token
    assert host.registry.lookup("group-a", group.scope_token) is group.runtime
    with pytest.raises(PermissionError):
        host.registry.lookup("group-a", other.scope_token)

    # the profile lives in the group's private directory, outside the repo
    assert group.profile_dir == tmp_path / "data" / "groups" / "group-a" / "agent-profile"
    config = yaml.safe_load((group.profile_dir / "config.yaml").read_text(encoding="utf-8"))
    entry = config["mcp_servers"]["cothinker"]
    assert entry["args"][-2:] == ["--scope", "group-a"]
    assert TOOL_URL in entry["args"]
    assert "${COTHINKER_TOOL_TOKEN}" in entry["env"]["COTHINKER_TOOL_TOKEN"]
    assert group.scope_token not in (group.profile_dir / "config.yaml").read_text(encoding="utf-8")
    env = (group.profile_dir / ".env").read_text(encoding="utf-8")
    assert env == f"COTHINKER_TOOL_TOKEN={group.scope_token}\n"
    assert "## Grounding" in (group.profile_dir / "SOUL.md").read_text(encoding="utf-8")

    # the runtime runs the production format: first production phase, phase bar
    assert group.runtime.phases.current().id == _production_phase_ids()[0]
    assert host.router() is not None

    host.stop_group("group-b")
    assert host.group_for_token("link-token-b") is None
    with pytest.raises(KeyError):
        host.registry.lookup("group-b", other.scope_token)


# Limit values at the last state of the previous implementation.
MESSAGES_PER_MINUTE = 20
MESSAGES_WINDOW_S = 60
UPLOADS_PER_HOUR = 400
UPLOADS_WINDOW_S = 3600
START_PER_MINUTE = 60
SELECTION_PER_MINUTE = 180
INCIDENT_PER_WINDOW = 1
MAX_TEXT_CHARS = 4000
MAX_POST_BYTES = 64 * 1024
MAX_AUDIO_BYTES = 8 * 1024 * 1024


def test_rate_limit_matches_last_state():
    assert limits.LIMITS == {
        "message": (MESSAGES_PER_MINUTE, MESSAGES_WINDOW_S),
        "upload": (UPLOADS_PER_HOUR, UPLOADS_WINDOW_S),
        "incident": (INCIDENT_PER_WINDOW, MESSAGES_WINDOW_S),
        "start": (START_PER_MINUTE, MESSAGES_WINDOW_S),
        "selection": (SELECTION_PER_MINUTE, MESSAGES_WINDOW_S),
    }
    assert (limits.MAX_TEXT_CHARS, limits.MAX_POST_BYTES, limits.MAX_AUDIO_BYTES) == (
        MAX_TEXT_CHARS, MAX_POST_BYTES, MAX_AUDIO_BYTES)

    now = [1000.0]
    limiter = limits.RateLimiter(clock=lambda: now[0])
    for _ in range(MESSAGES_PER_MINUTE):
        assert limiter.check("message", "group-a") == 0
    # request N+1 is refused with the seconds until the oldest slot frees up
    assert limiter.check("message", "group-a") == MESSAGES_WINDOW_S
    # a refused request does not count and does not push the window
    now[0] += 30
    assert limiter.check("message", "group-a") == 30
    # the key is the group: another group has its own allowance
    assert limiter.check("message", "group-b") == 0
    # the buckets are separate
    assert limiter.check("selection", "group-a") == 0
    # after the window the group gets back in, the full allowance again
    now[0] += 31
    for _ in range(MESSAGES_PER_MINUTE):
        assert limiter.check("message", "group-a") == 0
    assert limiter.check("message", "group-a") > 0

    # the FastAPI helper turns a refusal into 429 with Retry-After
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        limits.enforce(limiter, "message", "group-a")
    assert exc.value.status_code == 429
    assert int(exc.value.headers["Retry-After"]) >= 1


# --- the app (step 3) --------------------------------------------------------

import shutil  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from shared.kernel import PluginError  # noqa: E402
from shared.surface import ViewIntent  # noqa: E402
from surfaces.inscribe_production import app as app_module  # noqa: E402
from surfaces.inscribe_production.extensions import (  # noqa: E402
    ExtensionError, load_extensions)

PERSON_CAUSE = "person"


class _ActionProbe:
    """A block that records the actions and phase events it is sent."""

    api_version = 1

    def __init__(self, block_id):
        self.id = block_id
        self.actions = []
        self.phases = []

    def start(self, ctx, config):
        pass

    def on_event(self, ev):
        if ev.kind == "action":
            self.actions.append(dict(ev.payload))
        elif ev.kind == "phase":
            self.phases.append(dict(ev.payload))
        return ()

    def stop(self):
        pass


def _client(tmp_path, **app_args):
    """An app over a one-group host; `probe` sees the actions of the first phase."""
    probe = _ActionProbe("capture-terms")

    def load(block_id):
        if block_id != "capture-terms":
            raise PluginError(f"no block registered for {block_id!r}")
        return probe

    host = SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(EXAMPLE_INSTANCE),
                       tool_url=TOOL_URL, log=lambda m: None, load=load)
    group = host.start_group("group-a", "link-token-a", language="en")
    app_args.setdefault("stream_idle_s", 0.1)
    app_args.setdefault("stream_tick_s", 0.01)
    client = TestClient(app_module.create_app(host, **app_args))
    return client, group, probe


def _put(group, intent_id, kind, payload, block="demo"):
    group.runtime.intents.put(ViewIntent(id=intent_id, block=block, kind=kind,
                                         audience="room", payload=payload))


def test_group_page_served_for_valid_token_only(tmp_path):
    client, group, _ = _client(tmp_path)
    _put(group, "coach:1", "prompt", {"text": "Ada, what is a lantern?"})

    page = client.get("/g/link-token-a/")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    body = page.text
    # the phase bar, both tabs, the chat history and the page scripts
    for needle in ('id="roadmap"', 'class="stepper"', 'data-tab="chat"',
                   'data-tab="buehne"', 'id="tab-chat"', 'id="tab-buehne"',
                   'id="verlauf"', "Ada, what is a lantern?"):
        assert needle in body, needle
    assert body.count('class="stepper-segment') == len(_production_phase_ids())
    chat_only = client.get("/g/link-token-a/chat")
    assert chat_only.status_code == 200 and 'id="verlauf"' in chat_only.text
    assert 'id="roadmap"' not in chat_only.text
    assert client.get("/health").status_code == 200

    # an unknown token is 404 on every group route, under both of its paths
    for method, canonical, static_path, _name in app_module.ROUTES:
        for path in filter(None, (canonical, static_path)):
            url = "/g/wrong-token/" + path.replace("{artefact}", "notes.md")
            sent = client.request(method, url, json={} if method == "POST" else None)
            assert sent.status_code == 404, (method, url)
    for url in ("/g/wrong-token/", "/g/wrong-token/chat", "/g/wrong-token/parts/roadmap"):
        assert client.get(url).status_code == 404, url

    # exports: the group's artefacts only, never outside the folder
    artefact_dir = Path(group.runtime.cfg.session_dir) / "artefacts"
    artefact_dir.mkdir(parents=True, exist_ok=True)
    (artefact_dir / "notes.md").write_text("# Notes\n", encoding="utf-8")
    served = client.get("/g/link-token-a/files/notes.md")
    assert served.status_code == 200 and served.text == "# Notes\n"
    assert client.get("/g/link-token-a/chat/datei/notes.md").text == "# Notes\n"
    assert client.get("/g/link-token-a/files/missing.md").status_code == 404
    for sneaky in ("%2e%2e", "%2e%2e%2fsecret", "..%2f..%2fsecret", ".hidden"):
        assert client.get(f"/g/link-token-a/files/{sneaky}").status_code == 404, sneaky


def test_send_becomes_message_action(tmp_path):
    from surfaces.inscribe_production.limits import RateLimiter

    limiter = RateLimiter(limits={"message": (2, 60)})
    client, group, probe = _client(tmp_path, limiter=limiter)

    sent = client.post("/g/link-token-a/chat/send", json={"text": "  Ben likes the lantern  "})
    assert sent.status_code == 202
    (action,) = probe.actions
    assert action["kind"] == "message"
    assert action["payload"] == {"text": "Ben likes the lantern"}
    assert action["person"] == PERSON_CAUSE

    # the same endpoint under the path the static page script calls
    alias = client.post("/g/link-token-a/chat/senden", json={"text": "Cleo agrees"})
    assert alias.status_code == 202 and len(probe.actions) == 2

    # the message is in the chat history of the poll answer
    messages = client.get("/g/link-token-a/chat/state").json()["nachrichten"]
    assert messages[0]["von"] == "bot"      # the intro of the first phase
    messages = messages[1:]
    assert [m["text"] for m in messages] == ["Ben likes the lantern", "Cleo agrees"]
    assert all(m["von"] == "gruppe" for m in messages)

    # the request limit applies: the third message within the window is refused
    refused = client.post("/g/link-token-a/chat/send", json={"text": "Ada again"})
    assert refused.status_code == 429
    assert int(refused.headers["Retry-After"]) >= 1
    assert len(probe.actions) == 2

    client2, _, probe2 = _client(tmp_path / "second")
    assert client2.post("/g/link-token-a/chat/send", json={"text": "   "}).status_code == 400
    too_long = "x" * (MAX_TEXT_CHARS + 1)
    assert client2.post("/g/link-token-a/chat/send", json={"text": too_long}).status_code == 400
    assert client2.post("/g/link-token-a/chat/send", content=b"not json").status_code == 400
    big = client2.post("/g/link-token-a/chat/send", json={"text": "y" * MAX_POST_BYTES})
    assert big.status_code == 413
    assert probe2.actions == []


def test_phase_tap_advances_with_person_cause(tmp_path):
    client, group, _ = _client(tmp_path)
    ids = _production_phase_ids()
    engine = group.runtime.phases
    assert engine.current().id == ids[0]

    # forward by number, as the phase bar sends it
    tapped = client.post("/g/link-token-a/chat/phase",
                         json={"nummer": 3, "bestaetigt": 1})
    assert tapped.status_code == 200 and tapped.json()["phase"] == ids[2]
    assert engine.current().id == ids[2]
    # forward by id, with a named person
    named = client.post("/g/link-token-a/chat/phase",
                        json={"phase": ids[3], "confirmed": True, "person": "Ada"})
    assert named.status_code == 200 and engine.current().id == ids[3]
    # undo the last move: `back` returns to the phase before it
    undone = client.post("/g/link-token-a/chat/phase",
                         json={"back": True, "confirmed": True, "person": "Ben"})
    assert undone.status_code == 200 and engine.current().id == ids[2]
    # back to an earlier phase: the same tap, in the other direction
    back = client.post("/g/link-token-a/chat/phase",
                       json={"nummer": 1, "bestaetigt": 1})
    assert back.status_code == 200 and engine.current().id == ids[0]

    history = [(c.from_id, c.to_id, c.cause) for c in engine.history()]
    assert history == [(ids[0], ids[2], PERSON_CAUSE), (ids[2], ids[3], "Ada"),
                       (ids[3], ids[2], "Ben"), (ids[2], ids[0], PERSON_CAUSE)]
    # the phase bar of the page follows
    assert 'data-aktive-phase="1"' in client.get("/g/link-token-a/").text

    # nothing happens without the confirmation, and unknown phases are refused
    assert client.post("/g/link-token-a/chat/phase", json={"nummer": 2}).status_code == 400
    for wrong in ({"nummer": 0}, {"nummer": 99}, {"nummer": True}, {"phase": "nope"}):
        assert client.post("/g/link-token-a/chat/phase",
                           json={**wrong, "bestaetigt": 1}).status_code == 400
    assert len(engine.history()) == 4


def _events(response) -> list[dict]:
    events = []
    for chunk in response.text.split("\n\n"):
        data = [line[len("data: "):] for line in chunk.splitlines() if line.startswith("data: ")]
        if data:
            events.append(json.loads(data[0]))
    return events


def test_stream_delivers_intent_updates(tmp_path):
    client, group, _ = _client(tmp_path)
    _put(group, "coach:1", "prompt", {"text": "First thought"})
    _put(group, "files:1", "artefact", {"name": "notes.md"})
    # an intent for the operator is never part of the group's page or stream
    group.runtime.intents.put(ViewIntent(id="op:1", block="demo", kind="prompt",
                                         audience="operator", payload={"text": "Facilitator note"}))
    group.runtime.intents.put(ViewIntent(id="own:1", block="demo", kind="prompt",
                                         audience="person:ada", payload={"text": "For Ada"}))
    assert "Facilitator note" not in client.get("/g/link-token-a/").text

    with client.stream("GET", "/g/link-token-a/chat/stream") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        response.read()
    events = _events(response)
    by_intent = {e["intent"]: e for e in events}
    assert {"phase:bar", "coach:1", "files:1", "own:1"} <= set(by_intent)
    assert "op:1" not in by_intent and "Facilitator note" not in response.text
    assert by_intent["coach:1"]["kind"] == "prompt"
    assert by_intent["coach:1"]["text"] == "First thought"
    assert by_intent["files:1"]["kind"] == "artefact"
    assert [e["id"] for e in events] == list(range(1, len(events) + 1))

    # an update of the same intent is one new event; a reconnect after the
    # last seen id (standard header, or the page script's `nach`) gets only that
    seen = events[-1]["id"]
    _put(group, "coach:1", "prompt", {"text": "Second thought"})
    with client.stream("GET", "/g/link-token-a/chat/stream",
                       headers={"Last-Event-ID": str(seen)}) as response:
        response.read()
    (update,) = _events(response)
    assert update["intent"] == "coach:1" and update["text"] == "Second thought"
    assert update["id"] == seen + 1
    with client.stream("GET", f"/g/link-token-a/chat/stream?nach={seen + 1}") as response:
        response.read()
    assert [e["id"] for e in _events(response)] == [seen + 1]

    # the chat history shows the bubble once, with the newest text
    messages = client.get("/g/link-token-a/chat/state").json()["nachrichten"]
    assert [m["text"] for m in messages[1:]] == ["Second thought", "For Ada"]   # [0] is the phase intro


def test_extension_point_claims_by_prefix_and_kind(tmp_path):
    template_dir = tmp_path / "template"
    board = template_dir / "extensions" / "board"
    board.mkdir(parents=True)
    (board / "extension.toml").write_text(
        'id = "term-board"\nintent_prefix = "board:"\nkind = "choice_list"\n', encoding="utf-8")
    (board / "fragment.html").write_text(
        '<div class="x-board" data-intent="${intent_id}">${text}</div>', encoding="utf-8")
    other = template_dir / "extensions" / "other"
    other.mkdir()
    (other / "extension.toml").write_text(
        'id = "other-board"\nintent_prefix = "board:special:"\nkind = "choice_list"\n'
        'fragment = "special.html"\n', encoding="utf-8")
    (other / "special.html").write_text('<div class="x-special">${intent_id}</div>',
                                        encoding="utf-8")
    extensions = load_extensions(template_dir)
    assert [e.id for e in extensions] == ["other-board", "term-board"]   # longest prefix first

    def intent(intent_id, kind):
        return ViewIntent(id=intent_id, block="demo", kind=kind, audience="room",
                          payload={"text": "Cleo"})

    assert extensions.claiming(intent("board:1", "choice_list")).id == "term-board"
    assert extensions.claiming(intent("board:special:2", "choice_list")).id == "other-board"
    assert extensions.claiming(intent("board:1", "prompt")) is None         # kind differs
    assert extensions.claiming(intent("table:1", "choice_list")) is None    # prefix differs
    assert extensions.claiming(intent("xboard:1", "choice_list")) is None   # a prefix, not a substring
    assert load_extensions(tmp_path / "no-template").claiming(intent("board:1", "choice_list")) is None
    rendered = extensions.claiming(intent("board:1", "choice_list")).render(
        ViewIntent(id="board:1", block="demo", kind="choice_list", audience="room",
                   payload={"text": "<b>Cleo</b>"}))
    assert rendered == '<div class="x-board" data-intent="board:1">&lt;b&gt;Cleo&lt;/b&gt;</div>'

    # a malformed manifest is an error, never silently ignored
    bad = template_dir / "extensions" / "bad"
    bad.mkdir()
    for manifest in ('id = "bad"\nintent_prefix = "x:"\nkind = ["prompt", "status"]\n',
                     'id = "bad"\nintent_prefix = "x:"\nkind = "poster"\n',
                     'id = "bad"\nintent_prefix = ""\nkind = "prompt"\n',
                     'id = "term-board"\nintent_prefix = "x:"\nkind = "prompt"\n'):
        (bad / "extension.toml").write_text(manifest, encoding="utf-8")
        (bad / "fragment.html").write_text("x", encoding="utf-8")
        with pytest.raises(ExtensionError):
            load_extensions(template_dir)
    shutil.rmtree(bad)

    # in the app: a claimed intent is drawn by the extension only; the others
    # by the built-in renderer; a kind without a renderer is dropped
    client, group, _ = _client(tmp_path / "app", extensions=extensions)
    _put(group, "board:1", "choice_list", {"text": "Ada's terms", "options": ["lamp"]})
    _put(group, "board:2", "prompt", {"text": "Plain bubble"})
    _put(group, "table:1", "choice_list", {"title": "Pick one", "options": ["red", "blue"]})
    _put(group, "clock:1", "timer", {"text": "timer text"})
    page = client.get("/g/link-token-a/").text
    assert '<div class="x-board" data-intent="board:1">Ada&#x27;s terms</div>' in page
    assert "Plain bubble" in page and "Pick one" in page
    assert "timer text" not in page
    texts = [m["text"] for m in client.get("/g/link-token-a/chat/state").json()["nachrichten"]]
    # texts[0] is the phase intro; the shortcut hint stands once before the first buttons
    assert texts[1:] == ["Plain bubble", app_module.page.page_text("en")["phase_complete"]["hint"], "Pick one"]


def test_page_references_only_the_assets_of_extensions_it_uses(tmp_path):
    """A page tags the js/css of the extensions that drew something on it,
    not of every loaded extension."""
    client, group, _ = _client(tmp_path / "piece-only")
    _put(group, "piece:workbench", "artefact", {"text": "A piece"})
    page = client.get("/g/link-token-a/").text
    assert "extensions/workbench/workbench.js" in page
    assert "term-board" not in page

    client, group, _ = _client(tmp_path / "terms-only")
    _put(group, "terms:board", "choice_list", {"terms": [], "selectable": False})
    page = client.get("/g/link-token-a/").text
    assert "extensions/term-board/term-board.js" in page
    assert "extensions/term-board/term-board.css" in page
    assert "workbench" not in page


def test_extension_js_and_css_are_referenced_and_served(tmp_path):
    """The workbench extension (`templates/inscribe/extensions/workbench/`)
    ships `workbench.js`/`workbench.css` next to its fragment; the group
    page must reference them and the referenced path must actually serve
    the file, not 404."""
    client, group, _ = _client(tmp_path)
    _put(group, "piece:workbench", "artefact", {"text": "A piece"})

    page = client.get("/g/link-token-a/").text
    script_match = re.search(r'<script [^>]*src="([^"]*workbench\.js)"', page)
    assert script_match, "no <script src=...workbench.js> reference in the group page"
    link_match = re.search(r'<link [^>]*href="([^"]*workbench\.css)"', page)
    assert link_match, "no <link href=...workbench.css> reference in the group page"

    for relative_url, media in ((script_match.group(1), "application/javascript"),
                                (link_match.group(1), "text/css")):
        asset = client.get("/g/link-token-a/" + relative_url)
        assert asset.status_code == 200, relative_url
        assert asset.headers["content-type"].startswith(media), relative_url
        assert asset.headers["cache-control"] == "no-store", relative_url

    js_source = REPO / "templates" / "inscribe" / "extensions" / "workbench" / "workbench.js"
    served = client.get("/g/link-token-a/" + script_match.group(1))
    assert served.text == js_source.read_text(encoding="utf-8")

    # an unrelated file name inside the same extension directory, or an
    # unknown extension id, is never served
    assert client.get("/g/link-token-a/extensions/workbench/extension.toml").status_code == 404
    assert client.get("/g/link-token-a/extensions/no-such-extension/x.js").status_code == 404


# --- extension stylesheets read tokens only (ADR 0023, AGENTS.md rule 11) -----------

EXTENSION_CSS = sorted((REPO / "templates" / "inscribe" / "extensions").glob("*/*.css"))
LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")


@pytest.mark.parametrize("path", EXTENSION_CSS, ids=lambda p: p.parent.name)
def test_extension_stylesheets_write_no_colour_literal(path):
    code = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    assert not LITERAL.findall(code), path.name


def test_authored_look_file_writes_no_colour_literal():
    code = re.sub(r"/\*.*?\*/", "", (SURFACE / "look-dark.css").read_text(encoding="utf-8"),
                  flags=re.S)
    assert not LITERAL.findall(code)
