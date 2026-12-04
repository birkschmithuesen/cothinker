# Zero-key Docker demo with optional Jitsi, LLM and STT of choice — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `git clone … && docker compose up` shows an invented meeting filling the CoThinker stage within 2 minutes, with no accounts and no keys; a language model, a speech-to-text engine and a self-hosted video call are each one `.env` group plus an optional compose profile away (public issue #267).

**Architecture:** One locally built image runs five default services (`stt`, `consumer`, `stage`, `contract`, `operator`) through small launchers in a new `deploy/` package. A `replay` STT engine serves the invented meeting on the existing STT API wire, the real consumer answers it with recorded replies from `tests/fake_worker.py`, and the real stage shows it. Profiles add the stock Hermes image (reached through the existing `AgentPort` by a new stdio worker, `gateway/api_worker.py`), a local Whisper model download, and the official Jitsi images. One registry (`shared/stack_config.py`) generates `.env.example`, and tests hold compose and code to it.

**Tech Stack:** Python 3.11 (stdlib, FastAPI/uvicorn already in use), Docker Compose v2 (profiles, healthchecks, `depends_on.required`), GitHub Actions, pytest, Playwright (already in the suite).

**Spec:** `docs/superpowers/specs/2026-12-02-zero-key-docker-demo-design.md`. **Base:** public `origin/main` `2cebae01`.

## Global Constraints

- The task description is public issue #267 only; its Acceptance list is this build's acceptance.
- Two PRs, in order: **Part A** (ADR 0028, branch `267-adr-0028-open-stt-engine-seam`), then **Part B** (feature, branch `267-zero-key-docker-demo-with-optional-jitsi`, PR body ends `Closes #267`). Both branch from the then-current public `origin/main` and are rebased onto the newest `main` before review and merge.
- **Merge gate (not a build gate):** neither PR is merged without the maintainer's explicit go (public `AGENTS.md` rule 4: any ADR change needs it; Part B is built and reviewed while Part A is still `proposed`).
- Commit identity from public `FACTORY.yaml` `commit_identity`: `Robo` / `8000653+birkschmithuesen@users.noreply.github.com`, given **explicitly on every commit**: `env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s …`, as every commit block below does. No `Co-Authored-By:` trailer. No internal card ids, no host paths, no internal workflow terms in commits, PR text or repo files. English only. Invented example data only.
- Every image pinned `repo:tag@sha256:<64 hex>`; every `FROM` line likewise.
- `.env` is gitignored; compose reads only `.env`; every `${VAR}` in `compose.yaml` is `${VAR:-<registry default>}`.
- Accepted ADRs change only their status line (`scripts/check_adr_immutable.py`).
- Surfaces take their look from design tokens only (public `AGENTS.md` rule 11): the console change reuses the existing `ok`/`warn`/`danger` classes.
- `python3 -m pytest -q` green, `python3 tools/publish_check.py --repo .` clean before every push.
- Known red at base `2cebae01` in a scratch clone nested inside another repository: `tests/test_acceptance_seg_run.py::test_runtime_error_message_printed` and `::test_other_errors_type_only` ("--clip/--ref must be inside the repo unless --private"). They are green in a normal clone and in CI; do not touch them.

## Conventions of this plan

- **Block header.** Every code block that becomes a file starts with one line `# <repo path> (<mode>)`. That line is **not** part of the file. Modes:
  - `(new)` — create the file (or overwrite it) with the block's content.
  - `(append)` — append the content to the end of the file.
  - `(replace lines a-b)` — replace lines `a` to `b` (1-based, inclusive) with the content. Line numbers count the file as it stands right before that block. Blocks for one file are listed **from the bottom of the file upwards**, so the lines a later block names have not moved.
  - A block whose content contains three backticks is fenced with four.
- **Run every command from the root of your clone of the public repo.**
- **Never stage `__pycache__/` or `*.pyc`.** The public repo still tracks them (open PR #209 removes them), and every test run changes them. Stage exactly the paths a task lists.
- RED = the test fails for the reason stated; GREEN = the exact summary line shown (counts as measured in a trial run on 2cebae01).

## File structure

| Path | Task | Responsibility |
|---|---|---|
| `docs/adr/0028-open-stt-engine-seam.md` | A1 | the decision: open STT seam, chosen by config, never by fallback |
| `deploy/demo/meeting.jsonl` | B1 | the invented meeting: transcript lines plus recorded agent answers |
| `tests/fake_worker.py` (changed) | B1 | `FAKE_WORKER_SCRIPT`: recorded answers keyed on spoken text |
| `deploy/__init__.py`, `deploy/replay_stt.py` | B2 | the `replay` engine on the STT API wire |
| `shared/stack_config.py`, `.env.example` | B3 | the variable registry, per-group "configured" report, generated `.env.example` |
| `deploy/stt_engine.py` | B4 | `STT_ENGINE` selection, refusal, engine commands, model prefetch |
| `tests/fake_openai.py` | B5 | fake OpenAI-compatible server for CI |
| `gateway/api_worker.py` | B6 | worker line protocol over `AgentPort` (ADR 0005's main-turn transport) |
| `deploy/launch.py`, `demo/session_server.py` (changed) | B7 | service launchers: consumer, stage, contract, operator, meeting, tap |
| `surfaces/operator/{models,config_backend,__main__}.py`, `surfaces/operator_console/*` | B8 | the console's Configuration panel |
| `compose.yaml`, `deploy/Dockerfile`, `deploy/requirements-*.txt`, `.dockerignore`, `deploy/hermes/config.yaml`, `deploy/compose_check.py` | B9 | the stack and the rules it keeps |
| `deploy/ci/*`, `.github/workflows/compose.yml` | B10 | compose-level acceptance in CI |
| `README.md` (changed), `docs/self-hosting.md` | B11 | Quickstart and the profiles step by step |

---

## Part A — ADR PR

### Task A1: ADR 0028 supersedes ADR 0003

**Files:**
- Create: `docs/adr/0028-open-stt-engine-seam.md`
- Modify: `docs/adr/0003-stt-engines-speechmatics-eu-and-local-whisper.md:3` (status line only)
- Modify: `docs/adr/README.md:16,40` (index table)

**Interfaces:** Produces the decision every STT task of Part B cites ("ADR 0028"). No code.

- [ ] **Step 1: Branch**

```bash
git fetch origin
git switch -c 267-adr-0028-open-stt-engine-seam origin/main
git config user.name "Robo"
git config user.email "8000653+birkschmithuesen@users.noreply.github.com"
```

- [ ] **Step 2: Write the ADR, change only ADR 0003's status line, update the index**

```markdown
# docs/adr/0028-open-stt-engine-seam.md (new)
# ADR 0028: Open STT engine seam, chosen by configuration, never by fallback

- **Status:** proposed
- **Date:** 2026-12-02

## Context

Source: issue #267, scope 4 (the product owner's decision to open the speech-to-text seam). Supersedes ADR 0003.

ADR 0003 limited speech recognition to two engines, Speechmatics EU and local Whisper, and rejected an open
registry because "every engine is a data-protection review and a test surface". Issue #267 asks for a
self-hostable stack in which a new contributor runs `docker compose up` without any key, and in which an operator
picks the speech-to-text engine that fits their data-protection situation: a cloud engine with a contract, an
engine on their own machine, or none at all for a demo. With two fixed engines the zero-key demo cannot exist
(both need audio, one needs a key), and every further engine would need a new ADR before anyone could try it.

What ADR 0003 protected still holds: speech recognition must never switch to another service silently, and the
operator must be able to see what each engine does with the audio.

## Decision

Any engine that serves the STT API (`GET /events` with the transcript event wire of `shared/stt.py`,
`GET /status`; the level-2 contract in `tests/contract/stt/`) can be CoThinker's speech recognition. The
deployment chooses exactly one with `STT_ENGINE`; an engine registers with its name, the variables it needs and
the command that serves the API. An unknown name, a missing variable or a missing package stops the speech
recognition with a message naming what is missing; no other engine is ever started in its place. Every
shipped engine has a data-protection note in the operator documentation (`docs/self-hosting.md`).

Shipped engines: `replay` (an invented meeting, no audio, no key, the default), `speechmatics-eu` (Speechmatics
realtime, EU endpoint) and `whisper-local` (Whisper on the deployment's own machine).

## Consequences

- The zero-key demo becomes possible: `replay` is the default engine, and the whole pipeline after the STT API
  runs exactly as with a real engine.
- Adding an engine is a registration, its variables in `.env.example`, a data-protection section in
  `docs/self-hosting.md` and a run of the STT contract test against it; the tests refuse an engine without its
  documentation section.
- "No automatic fallback" moves from a rule about two engines to a property of the selection itself: there is
  exactly one configured engine, and a failure to start it is a visible stop, never a switch.
- The wire stays additive-only (ADR 0003's consequence): an engine may add fields, never rename or remove one.
- ADR 0004 (transcript processing inside the STT module) is unchanged; engines produce the same events the
  pipeline already processes.

## Rejected options

- Keep ADR 0003's two engines: no zero-key demo, and every new engine blocked on an architecture decision
  instead of a review of its data-protection note.
- An automatic fallback to the next configured engine when one fails: violates the "no silent switch" rule for
  speech; a deployment that chose a local engine for data-protection reasons would silently send audio to a
  cloud service.
- Choosing the engine in the operator console at runtime: keys and engine choice live in `.env` only (issue
  #267 keeps key entry out of scope), and a switch during a meeting is exactly the silent change this ADR
  forbids.
```


```markdown
# docs/adr/0003-stt-engines-speechmatics-eu-and-local-whisper.md (replace lines 3-3)
- **Status:** superseded by ADR 0028
```


```markdown
# docs/adr/README.md (replace lines 40-40)
| [0027](0027-meeting-chat.md) | Meeting chat — typed tasks for the agent through the surface contract | accepted |
| [0028](0028-open-stt-engine-seam.md) | Open STT engine seam, chosen by configuration, never by fallback | proposed |
```

```markdown
# docs/adr/README.md (replace lines 16-16)
| [0003](0003-stt-engines-speechmatics-eu-and-local-whisper.md) | STT module with Speechmatics EU and optional local Whisper only | superseded by ADR 0028 |
```


- [ ] **Step 3: Prove the accepted ADR was not rewritten**

Run: `python3 scripts/check_adr_immutable.py --base origin/main`
Expected: no output, exit code 0.

Run: `python3 -m pytest -q tests/test_adr_immutable.py`
Expected: `11 passed`

- [ ] **Step 4: Commit and hand over for push**

```bash
git add docs/adr/0028-open-stt-engine-seam.md docs/adr/0003-stt-engines-speechmatics-eu-and-local-whisper.md docs/adr/README.md
git diff --cached --stat
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "docs(adr): 0028 open STT engine seam, chosen by configuration, never by fallback" -m "Supersedes ADR 0003 (status line only). Status proposed; needs the maintainer's go before merge."
```

`git diff --cached --stat` must list exactly the three files, `0003-…md` with `2 +-` (one line changed). Tracked `*.pyc` files changed by the test run stay unstaged.

Run: `git log origin/main..HEAD --format="%an <%ae> | %cn <%ce>"`
Expected: one line, `Robo <8000653+birkschmithuesen@users.noreply.github.com> | Robo <8000653+birkschmithuesen@users.noreply.github.com>`.

Run: `python3 tools/publish_check.py --repo .`
Expected: last line `CLEAN: 0 hits, <n> lists`.

Finish Part A by pushing the branch `267-adr-0028-open-stt-engine-seam` and opening a **draft** PR "ADR 0028: open STT engine seam (issue #267)" whose body says what changed and why in plain words, names the ADR 0003 conflict it resolves, and states that it needs the maintainer's explicit go (rule 4). It does not say `Closes #267`.

---

## Part B — Feature PR

Before Task B1:

```bash
git fetch origin
git switch -c 267-zero-key-docker-demo-with-optional-jitsi origin/main
git config user.name "Robo"
git config user.email "8000653+birkschmithuesen@users.noreply.github.com"
```

Tasks that implement ADR 0028 say so; they are built now and merge only with Part A.

### Task B1: Recorded agent answers for the invented meeting

**Files:**
- Create: `deploy/demo/meeting.jsonl`
- Modify: `tests/fake_worker.py` (docstring, `load_script`, `script_reply`, `main`)
- Test: `tests/test_fake_worker_script.py`

**Interfaces:**
- Produces: env `FAKE_WORKER_SCRIPT=<path to JSONL>` for `tests/fake_worker.py`; meeting line shape `{"t_start": float, "t_end": float, "speaker": str, "text": str, "agent"?: {"verlauf"?, "entscheidungen"?, "aufgaben"?, "offene_fragen"?, "buehne"?: [ {"action": "headline"|"mirror"|"decision"|"question", "text": str} ]}}`; `load_script(path) -> list[tuple[str, dict]]`, `script_reply(prompt, entries, used: set) -> str`.
- Reuse: `tests/fake_worker.py` (D10). Stage actions are the ones `gateway/stage_state.py:690-704` accepts.

- [ ] **Step 1: Write the failing test**

````python
# tests/test_fake_worker_script.py (new)
"""`FAKE_WORKER_SCRIPT`: the recorded answers of the zero-key demo
(tests/fake_worker.py), driven over the real worker line protocol."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

FAKE_WORKER = Path(__file__).resolve().parent / "fake_worker.py"


def _run(script: Path, prompts: list[str]) -> list[dict]:
    env = dict(os.environ, FAKE_WORKER_SCRIPT=str(script))
    turns = "".join(json.dumps({"type": "turn", "id": f"t{i}", "prompt": p}) + "\n"
                    for i, p in enumerate(prompts, start=1))
    out = subprocess.run([sys.executable, str(FAKE_WORKER), "--session-id", "s"],
                         input=turns, capture_output=True, text=True, env=env, timeout=30)
    return [json.loads(line) for line in out.stdout.splitlines() if line.strip()]


def _reply(msg: dict) -> dict:
    final = msg["final"]
    assert final.startswith("```json\n") and final.endswith("\n```"), final
    return json.loads(final[len("```json\n"):-len("\n```")])


def test_a_matching_turn_gets_the_recorded_reply_once(tmp_path):
    script = tmp_path / "meeting.jsonl"
    script.write_text(
        json.dumps({"text": "the budget", "agent": {"buehne": [{"action": "mirror", "text": "M"}]}})
        + "\n" + json.dumps({"text": "no answer here"}) + "\n", encoding="utf-8")
    ready, first, second = _run(script, ["we talk about the budget", "the budget again"])
    assert ready["type"] == "ready"
    assert _reply(first)["buehne"] == [{"action": "mirror", "text": "M"}]
    assert second["final"] == "" and second["ok"] is True


def test_one_turn_matching_two_lines_merges_them_in_file_order(tmp_path):
    script = tmp_path / "meeting.jsonl"
    script.write_text(
        json.dumps({"text": "alpha", "agent": {"verlauf": ["A"], "buehne": [{"action": "headline", "text": "H"}]}})
        + "\n" + json.dumps({"text": "beta", "agent": {"verlauf": ["B"]}}) + "\n", encoding="utf-8")
    _ready, msg = _run(script, ["alpha then beta"])
    reply = _reply(msg)
    assert reply["verlauf"] == ["A", "B"]
    assert reply["buehne"] == [{"action": "headline", "text": "H"}]


def test_the_shipped_demo_meeting_has_recorded_stage_proposals():
    meeting = Path(__file__).resolve().parents[1] / "deploy" / "demo" / "meeting.jsonl"
    actions = [a["action"] for line in meeting.read_text(encoding="utf-8").splitlines()
               for a in (json.loads(line).get("agent") or {}).get("buehne", [])]
    assert {"headline", "mirror", "decision", "question"} <= set(actions)
````


- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_fake_worker_script.py`
Expected: `3 failed` (the fake worker ignores FAKE_WORKER_SCRIPT and answers ''; the meeting file does not exist yet)

- [ ] **Step 3: Write the meeting and the script mode**

```json
# deploy/demo/meeting.jsonl (new)
{"t_start": 1.0, "t_end": 5.0, "speaker": "Ada", "text": "Welcome everyone, today we plan the reading weekend at the riverside library.", "agent": {"verlauf": ["The group starts planning the reading weekend."], "buehne": [{"action": "headline", "text": "Reading weekend at the riverside library"}]}}
{"t_start": 6.0, "t_end": 11.0, "speaker": "Ben", "text": "I suggest we hold it on the first weekend of June, when the school term is over."}
{"t_start": 12.0, "t_end": 16.0, "speaker": "Chloe", "text": "June works for me, but the main hall is booked on that Saturday morning.", "agent": {"buehne": [{"action": "mirror", "text": "June is the favourite, but the main hall is taken on Saturday morning."}]}}
{"t_start": 20.0, "t_end": 25.0, "speaker": "Ada", "text": "Then we start on Saturday afternoon and use the garden room in the morning."}
{"t_start": 26.0, "t_end": 30.0, "speaker": "Ben", "text": "Agreed, Saturday afternoon in the main hall, the morning in the garden room.", "agent": {"verlauf": ["Start on Saturday afternoon in the main hall, mornings in the garden room."], "buehne": [{"action": "decision", "text": "Reading weekend: first weekend of June, Saturday afternoon in the main hall."}]}}
{"t_start": 35.0, "t_end": 40.0, "speaker": "Chloe", "text": "Who reads to the children on Sunday? Last year we had nobody for the second slot.", "agent": {"buehne": [{"action": "question", "text": "Who reads to the children in the second Sunday slot?"}]}}
{"t_start": 41.0, "t_end": 45.0, "speaker": "Ada", "text": "I can ask the theatre group, two of them offered to help this year."}
{"t_start": 50.0, "t_end": 55.0, "speaker": "Ben", "text": "Next point is the budget, we have three hundred euros for snacks and printing.", "agent": {"buehne": [{"action": "headline", "text": "Budget for snacks and printing"}, {"action": "mirror", "text": "Three hundred euros are available for snacks and printing."}]}}
{"t_start": 56.0, "t_end": 61.0, "speaker": "Chloe", "text": "Printing the posters costs about eighty euros if we order fifty copies."}
{"t_start": 62.0, "t_end": 66.0, "speaker": "Ada", "text": "Then two hundred and twenty euros remain for snacks and drinks.", "agent": {"verlauf": ["Posters cost about eighty euros; the rest goes to snacks and drinks."]}}
{"t_start": 71.0, "t_end": 76.0, "speaker": "Ben", "text": "Chloe orders the posters by the end of next week, I collect the price offers for snacks.", "agent": {"aufgaben": ["Chloe orders the posters by the end of next week.", "Ben collects price offers for snacks."]}}
{"t_start": 81.0, "t_end": 86.0, "speaker": "Chloe", "text": "Last point, we need a sign-up sheet for volunteers at the entrance.", "agent": {"buehne": [{"action": "headline", "text": "Volunteers at the entrance"}]}}
{"t_start": 87.0, "t_end": 91.0, "speaker": "Ada", "text": "I will put a sign-up sheet online and print one copy for the entrance.", "agent": {"buehne": [{"action": "mirror", "text": "Ada puts the sign-up sheet online and prints one copy for the entrance."}]}}
{"t_start": 96.0, "t_end": 100.0, "speaker": "Ben", "text": "Then we meet again in two weeks to check the bookings.", "agent": {"buehne": [{"action": "decision", "text": "Next meeting in two weeks to check the bookings."}]}}
{"t_start": 101.0, "t_end": 104.0, "speaker": "Chloe", "text": "Thanks everyone, see you in two weeks."}
```


```python
# tests/fake_worker.py (replace lines 80-82)
        prompt = str(msg.get("prompt") or "")
        if script is not None:
            reply = script_reply(prompt, script, used)
        elif isinstance(order_actions, dict):
            reply = order_reply(prompt, order_actions, order_verlauf)
        else:
            reply = final
```

```python
# tests/fake_worker.py (replace lines 55-55)
    log_path = os.environ.get("FAKE_WORKER_LOG", "")
    script_path = os.environ.get("FAKE_WORKER_SCRIPT", "")
    script = load_script(script_path) if script_path else None
    used: set = set()
```

````python
# tests/fake_worker.py (replace lines 53-53)

REPLY_KEYS = ("verlauf", "entscheidungen", "aufgaben", "offene_fragen", "buehne")


def load_script(path: str) -> list:
    """`[(text, agent_reply), ...]` from a FAKE_WORKER_SCRIPT file, in file
    order; lines without an `agent` object are skipped."""
    entries = []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            raw = raw.strip()
            if not raw:
                continue
            line = json.loads(raw)
            if isinstance(line.get("agent"), dict) and line.get("text"):
                entries.append((str(line["text"]), line["agent"]))
    return entries


def script_reply(prompt: str, entries: list, used: set) -> str:
    """The merged recorded reply for one turn; marks the entries it used."""
    merged = {key: [] for key in REPLY_KEYS}
    hit = False
    for i, (text, agent) in enumerate(entries):
        if i in used or text not in prompt:
            continue
        used.add(i)
        hit = True
        for key in REPLY_KEYS:
            merged[key].extend(agent.get(key) or [])
    if not hit:
        return ""
    return "```json\n" + json.dumps(merged, ensure_ascii=False) + "\n```"


````

```python
# tests/fake_worker.py (replace lines 15-15)
a fixed reply could not name them.

FAKE_WORKER_SCRIPT (a path to a JSONL file) answers with recorded replies:
every line that carries an `agent` object answers the first turn whose
prompt contains that line's `text`, once. A turn that matches several lines
gets their replies merged in file order; a turn that matches none gets an
empty answer (a run without a change). The zero-key demo's invented meeting
(`deploy/demo/meeting.jsonl`) is such a file.
```


- [ ] **Step 4: Run it to see it pass**

Run: `python3 -m pytest -q tests/test_fake_worker_script.py tests/test_consumer.py -k "script or buehne or reply"`
Expected: `25 passed, 483 deselected`

- [ ] **Step 5: Commit**

```bash
git add deploy/demo/meeting.jsonl tests/fake_worker.py tests/test_fake_worker_script.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "demo: invented meeting with recorded agent answers (FAKE_WORKER_SCRIPT)"
```

### Task B2: The `replay` STT engine on the STT API wire (implements ADR 0028)

**Files:**
- Create: `deploy/__init__.py`, `deploy/replay_stt.py`
- Modify: `tests/contract/stt/test_stt_contract.py` (third built-in subject `replay`)
- Test: `tests/test_deploy_replay_stt.py`

**Interfaces:**
- Produces: `deploy.replay_stt.serve_lines(lines, *, host, port, speed=1.0, hold_open=True) -> ThreadingHTTPServer` (`.timeline`, `.shutdown()`), `load_meeting(path) -> list[dict]`, `check_lines(list) -> list[dict]` (ValueError `meeting line <n>: …`), `DEFAULT_MEETING`, CLI `python -m deploy.replay_stt --host --port --speed --meeting`. Routes `GET /events` (SSE `final`s, `recognizer_id="replay"`, `turn_id="r<n>"`) and `GET /status` → `{"engine": "replay", "finals_total": n, "finals_delivered": k}`.
- No existing piece because `demo/acceptance/replay.py` `_server` binds loopback only and replays per connection, and importing that module pulls jiwer and PyYAML into the runtime image.

- [ ] **Step 1: Write the failing tests (unit + STT contract subject)**

```python
# tests/test_deploy_replay_stt.py (new)
"""The `replay` STT engine (deploy/replay_stt.py, ADR 0028)."""
from __future__ import annotations

import json
import time
import urllib.request

import pytest

from deploy.replay_stt import DEFAULT_MEETING, check_lines, load_meeting, serve_lines
from shared.stt import SttConfig, open_stt

LINES = [
    {"t_start": 0.0, "t_end": 0.2, "speaker": "Ada", "text": "first line"},
    {"t_start": 0.3, "t_end": 0.4, "speaker": "Ben", "text": "second line"},
]


def _finals(url: str, n: int, timeout_s: float = 5.0) -> list:
    source = open_stt(SttConfig(transport="sse", url=url, read_timeout_s=timeout_s))
    out = []
    for ev in source.events():
        out.append(ev)
        if len(out) >= n:
            break
    source.close()
    return out


@pytest.fixture
def server():
    srv = serve_lines(LINES, host="127.0.0.1", port=0, speed=10.0)
    yield srv
    srv.shutdown()
    srv.server_close()


def _url(srv) -> str:
    return f"http://127.0.0.1:{srv.server_address[1]}"


def test_the_shipped_meeting_loads_and_has_two_or_more_speakers():
    lines = load_meeting(DEFAULT_MEETING)
    assert len(lines) >= 10
    assert len({line["speaker"] for line in lines}) >= 2
    assert lines[0]["t_end"] <= 10.0, "the first stage update must come early"


def test_every_line_arrives_as_a_final_with_speaker_and_audio_clock(server):
    events = _finals(_url(server), 2)
    assert [e.type for e in events] == ["final", "final"]
    assert [e.text for e in events] == ["first line", "second line"]
    assert [e.speaker for e in events] == ["Ada", "Ben"]
    assert events[0].t_start == 0.0 and events[0].t_end == 0.2
    assert events[0].recognizer_id == "replay"


def test_a_second_connection_gets_no_line_twice(server):
    _finals(_url(server), 2)
    with urllib.request.urlopen(_url(server) + "/status", timeout=5) as r:
        assert json.loads(r.read()) == {"engine": "replay", "finals_total": 2,
                                        "finals_delivered": 2}
    source = open_stt(SttConfig(transport="sse", url=_url(server), read_timeout_s=1.0))
    got = []
    with pytest.raises(OSError):        # read timeout: only keep-alives, no final
        for ev in source.events():
            got.append(ev)
    assert got == []


def test_lines_are_paced_by_t_end_over_speed():
    srv = serve_lines([{"t_start": 0.0, "t_end": 1.0, "speaker": "Ada", "text": "late"}],
                      host="127.0.0.1", port=0, speed=2.0)
    try:
        t0 = time.monotonic()
        _finals(_url(srv), 1)
        assert time.monotonic() - t0 >= 0.45
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.mark.parametrize("bad, message", [
    ({"t_start": 1.0, "t_end": 0.5, "speaker": "A", "text": "x"}, "t_start after t_end"),
    ({"t_start": 0.0, "t_end": 1.0, "speaker": "", "text": "x"}, "empty speaker"),
    ({"t_start": 0.0, "t_end": 1.0, "speaker": "A", "text": " "}, "empty text"),
    ({"t_start": "0", "t_end": 1.0, "speaker": "A", "text": "x"}, "t_start/t_end must be numbers"),
])
def test_a_bad_line_is_refused_with_its_number(bad, message):
    with pytest.raises(ValueError, match=rf"^meeting line 1: {message}"):
        check_lines([bad])


def test_a_line_going_back_in_time_is_refused():
    with pytest.raises(ValueError, match=r"^meeting line 2: t_start goes back"):
        check_lines([LINES[1], LINES[0]])
```


```python
# tests/contract/stt/test_stt_contract.py (replace lines 253-253)
# ----------------------------------------------- built-in subjects: replay engine
REPLAY_LINES = {
    "utterance": [{"t_start": 0.0, "t_end": 0.8, "speaker": "S1", "text": "Hello everyone"}],
    "two_speakers": [
        {"t_start": 0.0, "t_end": 1.0, "speaker": "S1", "text": "one"},
        {"t_start": 1.2, "t_end": 2.0, "speaker": "S2", "text": "two"},
    ],
    "end": [],
}


@contextlib.contextmanager
def replay_subject(scenario):
    """The `replay` engine (deploy/replay_stt.py, ADR 0028) over `SseSource`."""
    from deploy.replay_stt import serve_lines
    server = serve_lines(REPLAY_LINES[scenario], host="127.0.0.1", port=0,
                         speed=20.0, hold_open=False)
    try:
        cfg = SttConfig(transport="sse", url=f"http://127.0.0.1:{server.server_address[1]}",
                        read_timeout_s=5.0)
        yield open_stt(cfg)
    finally:
        server.shutdown()
        server.server_close()


BUILTIN_SUBJECTS = {"sse": sse_subject, "inprocess": inprocess_subject,
                    "replay": replay_subject}
```


- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q tests/test_deploy_replay_stt.py tests/contract/stt/test_stt_contract.py`
Expected: `1 error` (ModuleNotFoundError: No module named 'deploy.replay_stt')

- [ ] **Step 3: Write the engine**

```python
# deploy/__init__.py (new)
"""Deployment entry points of the Docker Compose stack (`compose.yaml`).

Every service of the stack starts through one of these modules, so the
variables a deployment reads are read here and nowhere else in the stack
(`tests/test_compose_file.py` checks that against `.env.example`).
"""
```


```python
# deploy/replay_stt.py (new)
"""The `replay` STT engine (ADR 0028): an invented meeting on the STT API wire.

Serves the same two routes the consumer and the operator read from a real
STT server (`stt/fundusapps/stt_server/app.py`):

    GET /events   SSE, one `final` per meeting line, at the line's `t_end`
                  (divided by `--speed`) counted from the first connection
    GET /status   {"engine": "replay", "finals_total": n, "finals_delivered": k}

No audio, no key, no outbound connection. A line already delivered to one
connection is never sent again to a later one: a consumer that reconnects
must not file the same utterance twice (a real STT server does not replay
either).

The meeting file is JSON lines of `{"t_start", "t_end", "speaker", "text"}`
(the shape of `tests/fixtures/reflect_meeting.jsonl`); other keys are
ignored here (`agent` is read by `tests/fake_worker.py`).

No existing piece serves this: `demo/acceptance/replay.py`'s `_server` binds
loopback only and replays from the start on every connection, and importing
that module pulls the acceptance tooling (jiwer, PyYAML) into the runtime.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RECOGNIZER_ID = "replay"
DEFAULT_MEETING = Path(__file__).resolve().parent / "demo" / "meeting.jsonl"
KEEPALIVE_S = 15.0


def check_lines(lines: list) -> list[dict]:
    """The meeting lines, validated: numbers for `t_start`/`t_end`,
    `t_start <= t_end`, `t_start` never going back, a non-empty `speaker`
    and `text`. Raises ValueError naming the first bad line (1-based)."""
    last_start = 0.0
    out = []
    for n, line in enumerate(lines, start=1):
        if not isinstance(line, dict):
            raise ValueError(f"meeting line {n}: not an object")
        t_start, t_end = line.get("t_start"), line.get("t_end")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                   for v in (t_start, t_end)):
            raise ValueError(f"meeting line {n}: t_start/t_end must be numbers")
        if t_start > t_end:
            raise ValueError(f"meeting line {n}: t_start after t_end")
        if t_start < last_start:
            raise ValueError(f"meeting line {n}: t_start goes back")
        for key in ("speaker", "text"):
            if not isinstance(line.get(key), str) or not line[key].strip():
                raise ValueError(f"meeting line {n}: empty {key}")
        last_start = float(t_start)
        out.append(line)
    return out


def load_meeting(path: str | Path) -> list[dict]:
    lines = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if raw.strip():
            lines.append(json.loads(raw))
    return check_lines(lines)


def wire_final(line: dict, index: int, timestamp: float) -> dict:
    """One meeting line as a `final` on the STT wire (`shared/stt.py`)."""
    return {"type": "final", "recognizer_id": RECOGNIZER_ID,
            "timestamp": timestamp, "text": line["text"],
            "turn_id": f"r{index + 1}", "t_start": float(line["t_start"]),
            "t_end": float(line["t_end"]), "speaker": line["speaker"],
            "backend": "replay"}


class Timeline:
    """The shared clock of one replay: starts at the first connection and
    remembers how many lines any connection has delivered."""

    def __init__(self, lines: list[dict], speed: float = 1.0,
                 clock=time.monotonic) -> None:
        if speed <= 0:
            raise ValueError("speed must be positive")
        self.lines = lines
        self.speed = speed
        self._clock = clock
        self._t0: float | None = None
        self._delivered = 0
        self._lock = threading.Lock()

    def start(self) -> tuple[float, int]:
        """`(t0, first index this connection sends)`."""
        with self._lock:
            if self._t0 is None:
                self._t0 = self._clock()
            return self._t0, self._delivered

    def delivered(self, index: int) -> None:
        with self._lock:
            self._delivered = max(self._delivered, index + 1)

    def due_at(self, t0: float, index: int) -> float:
        return t0 + float(self.lines[index]["t_end"]) / self.speed

    def status(self) -> dict:
        with self._lock:
            return {"engine": "replay", "finals_total": len(self.lines),
                    "finals_delivered": self._delivered}


def make_handler(timeline: Timeline, stop: threading.Event, hold_open: bool):
    class Handler(BaseHTTPRequestHandler):
        def _json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            if self.path == "/status":
                return self._json(200, timeline.status())
            if self.path != "/events":
                return self._json(404, {"detail": "not found"})
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            t0, first = timeline.start()
            try:
                for i in range(first, len(timeline.lines)):
                    wait = timeline.due_at(t0, i) - timeline._clock()
                    if stop.wait(max(0.0, wait)):
                        return
                    ev = wire_final(timeline.lines[i], i, time.time())
                    self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    timeline.delivered(i)
                while hold_open and not stop.wait(KEEPALIVE_S):
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
            except OSError:
                pass

        def log_message(self, *args):
            pass

    return Handler


def serve_lines(lines: list, *, host: str, port: int, speed: float = 1.0,
                hold_open: bool = True) -> ThreadingHTTPServer:
    """Starts the replay server on a daemon thread and returns it;
    `server.shutdown()` stops it, `server.timeline` is its clock."""
    timeline = Timeline(check_lines(list(lines)), speed=speed)
    stop = threading.Event()
    server = ThreadingHTTPServer((host, port), make_handler(timeline, stop, hold_open))
    server.daemon_threads = True
    server.timeline = timeline
    original_shutdown = server.shutdown

    def shutdown() -> None:
        stop.set()
        original_shutdown()

    server.shutdown = shutdown
    threading.Thread(target=server.serve_forever, daemon=True, name="replay-stt").start()
    return server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m deploy.replay_stt")
    ap.add_argument("--meeting", default=str(DEFAULT_MEETING))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5051)
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args(argv)
    lines = load_meeting(a.meeting)
    server = serve_lines(lines, host=a.host, port=a.port, speed=a.speed)
    print(f"replay engine: {len(lines)} lines, listening on {a.host}:{a.port}", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
```


- [ ] **Step 4: Run them to see them pass**

Run: `python3 -m pytest -q tests/test_deploy_replay_stt.py tests/contract/stt/test_stt_contract.py`
Expected: `21 passed`

- [ ] **Step 5: Commit**

```bash
git add deploy/__init__.py deploy/replay_stt.py tests/test_deploy_replay_stt.py tests/contract/stt/test_stt_contract.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "stt: replay engine serving an invented meeting on the STT API wire (ADR 0028)"
```

### Task B3: One registry for every variable, `.env.example` generated from it

**Files:**
- Create: `shared/stack_config.py`, `.env.example` (generated, content shown)
- Modify: `.gitignore` (add `.env`), `docs/architecture/blocks-inventory.md` (one row: `shared/stack_config.py` → `core:instance`)
- Test: `tests/test_stack_config.py`; `tests/test_architecture_inventory.py` (existing: every tracked module under `shared/` must be mapped)

**Interfaces:**
- Produces: `Var(name, group, default, secret, comment)`, `VARS`, `BY_NAME`, `GROUPS`, `STATUS_GROUPS = ("agent", "stt", "call", "tokens")`, `STT_ENGINE_REQUIRED: dict[str, tuple[str, ...]]`, `AGENT_API_REQUIRED`, `API_SERVER_KEY_MIN = 8`, `CALL_REQUIRED`, `TOKEN_VARS`, `secret_names()`, `config_groups(environ) -> list[{"name","title","state","missing"}]` (state ∈ demo|off|configured|incomplete|generated; never a value), `render_env_example() -> str`, CLI `python3 -m shared.stack_config --write PATH | --check PATH`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_stack_config.py (new)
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
```


- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_stack_config.py`
Expected: `1 error` (ImportError: cannot import name 'stack_config' from 'shared')

- [ ] **Step 3: Write the registry, generate `.env.example`, ignore `.env`**

```python
# shared/stack_config.py (new)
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
```


Run: `python3 -m shared.stack_config --write .env.example`
Expected: no output; the file equals this block:

```text
# .env.example (new)
# CoThinker -- configuration of the Docker Compose stack.
#
# Copy this file to .env (never commit .env) and fill in what you need.
# Without a .env, `docker compose up` runs the zero-key demo: an invented
# meeting, recorded agent answers, no accounts, no keys.
# Generated from shared/stack_config.py -- edit it there, then run
#   python3 -m shared.stack_config --write .env.example

# ---- Agent and language model ----

# fake = recorded demo answers, no model, no key. api = every agent turn goes to the Hermes
# agent service (start it with `docker compose --profile hermes up`).
COTHINKER_AGENT=fake

# Agent API base URL. The default is the hermes service inside the compose network; its port is
# never published on the host.
COTHINKER_AGENT_URL=http://hermes:8642

# Shared key between CoThinker and the Hermes API server, at least 8 characters (e.g. the output
# of `openssl rand -hex 16`). Needed when COTHINKER_AGENT=api.
API_SERVER_KEY=

# Any OpenAI-compatible endpoint including its /v1 path: a hosted provider, or a local Ollama,
# vLLM or llama.cpp server. Needed when COTHINKER_AGENT=api.
LLM_BASE_URL=

# Key for LLM_BASE_URL. Leave empty for a local server without authentication.
LLM_API_KEY=

# Model name as LLM_BASE_URL knows it. Needed when COTHINKER_AGENT=api.
LLM_MODEL=

# ---- Speech-to-text ----

# replay = the invented demo meeting, no audio, no key. speechmatics-eu = Speechmatics realtime,
# EU endpoint (needs SPEECHMATICS_API_KEY). whisper-local = Whisper on this machine (`docker
# compose --profile whisper up` fetches the model first). The stt image is built per engine.
# docs/self-hosting.md says what each engine does with the audio. A wrong or incomplete choice
# stops the stt service; no other engine is ever tried.
STT_ENGINE=replay

# Language of the meeting, for speechmatics-eu and whisper-local.
STT_LANGUAGE=en

# Speechmatics key, only for STT_ENGINE=speechmatics-eu.
SPEECHMATICS_API_KEY=

# faster-whisper model name for STT_ENGINE=whisper-local; downloaded once on first start.
WHISPER_MODEL=small

# ---- Video call (profile jitsi) ----

# Public HTTPS address of the video call. DNS and TLS for it are yours to set up
# (docs/self-hosting.md).
JITSI_PUBLIC_URL=https://meet.example.org

# Host port of the Jitsi web service (HTTP).
JITSI_HTTP_PORT=8000

# Host port of the Jitsi web service (HTTPS).
JITSI_HTTPS_PORT=8443

# Public IP address of this machine for the media bridge (UDP port 10000), e.g. 203.0.113.10.
JVB_ADVERTISE_IPS=

# Secret the meeting page signs participants' join tokens with.
JITSI_JWT_SECRET=

# Internal Jitsi password (any long random string).
JICOFO_AUTH_PASSWORD=

# Internal Jitsi password (any long random string).
JVB_AUTH_PASSWORD=

# Room name of the meeting.
MEETING_ROOM=demo-room

# Token in the meeting page link (?t=...); printed in the start log as part of the link.
MEETING_TOKEN=

# ---- Access tokens ----

# Token in the stage link. Empty = a new random token at every start. The link is printed in the
# start log.
STAGE_TOKEN=

# Token of the operator console. Empty = a new random token at every start. The link is printed
# in the start log.
OPERATOR_TOKEN=

# ---- Ports on this machine (bound to 127.0.0.1) ----

# Host port of the stage page.
STAGE_PORT=8020

# Host port of the surface contract API (with /docs).
CONTRACT_PORT=8092

# Host port of the operator console.
OPERATOR_PORT=8093

# Host port of the meeting page (profile jitsi).
MEETING_PORT=8094
```


```text
# .gitignore (replace lines 3-3)
*.pyc
.env
```


```markdown
# docs/architecture/blocks-inventory.md (replace lines 339-339)
shared/templates.py                                                               core:instance
shared/stack_config.py                                                            core:instance
```


- [ ] **Step 4: Run it to see it pass**

Run: `python3 -m pytest -q tests/test_stack_config.py`
Expected: `19 passed`

- [ ] **Step 5: Commit** (the inventory check reads the index, so it runs after `git add`; it must print `OK`)

```bash
git add shared/stack_config.py .env.example .gitignore tests/test_stack_config.py docs/architecture/blocks-inventory.md
python3 docs/architecture/inventory_check.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "config: one registry for the stack's variables; .env.example generated from it"
```

### Task B4: `STT_ENGINE` selects the engine; refusal, never fallback (implements ADR 0028)

**Files:**
- Create: `deploy/stt_engine.py`
- Test: `tests/test_deploy_stt_engine.py`

**Interfaces:**
- Consumes: `shared.stack_config.BY_NAME`, `STT_ENGINE_REQUIRED` (B3); `deploy.replay_stt` (B2) as the replay command.
- Produces: `Engine(name, required, command, cwd, note, needs_modules=())`, `ENGINES`, `register(engine)`, `select(environ, *, has_module) -> Engine` (raises `EngineRefused`), `process_env(environ, host, port) -> dict`, `prefetch(environ, *, download, has_module) -> str`, `main(argv, environ, *, run, has_module, download) -> int` (exit 2 on refusal), CLI `python -m deploy.stt_engine [--check | --prefetch] [--host] [--port]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_deploy_stt_engine.py (new)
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
```


- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_deploy_stt_engine.py`
Expected: `1 error` (ImportError: cannot import name 'stt_engine' from 'deploy')

- [ ] **Step 3: Write the seam**

```python
# deploy/stt_engine.py (new)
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
STT_SERVER_MODULES = ("flask", "numpy", "samplerate", "vosk", "websockets")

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
```


- [ ] **Step 4: Run it to see it pass**

Run: `python3 -m pytest -q tests/test_deploy_stt_engine.py`
Expected: `16 passed`

- [ ] **Step 5: Commit**

```bash
git add deploy/stt_engine.py tests/test_deploy_stt_engine.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "stt: STT_ENGINE picks one engine; unknown or incomplete stops, no fallback (ADR 0028)"
```

### Task B5: Fake OpenAI-compatible server for CI

**Files:**
- Create: `tests/fake_openai.py`
- Test: `tests/test_fake_openai.py`

**Interfaces:**
- Produces: `MARKER = "Proposal through the agent API"`, `MODEL`, `REPLY`, `serve(host, port) -> ThreadingHTTPServer`, CLI `python3 tests/fake_openai.py --host --port`. Routes `GET [/v1]/models`, `POST [/v1]/chat/completions` (plain or `stream: true` with `data: [DONE]`), `GET /requests` → `{"chat_completions": n}`.
- No existing piece because the repo's fakes speak the Hermes API (`tests/test_agent_port.py`) or Speechmatics (`tests/fake_speechmatics.py`), not the OpenAI chat-completions wire Hermes calls.

- [ ] **Step 1: Write the failing test**

````python
# tests/test_fake_openai.py (new)
"""tests/fake_openai.py, the CI job `agent-fake-llm`'s model double."""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fake_openai import MARKER, MODEL, REPLY, serve  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def url():
    server = serve("127.0.0.1", 0)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def _post(url: str, body: dict) -> bytes:
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.read()


def _get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read())


def test_a_plain_completion_answers_the_reply(url):
    out = json.loads(_post(url + "/v1/chat/completions",
                           {"model": "m", "messages": [{"role": "user", "content": "hi"}]}))
    assert out["choices"][0]["message"]["content"] == REPLY
    assert out["choices"][0]["finish_reason"] == "stop"


def test_a_streamed_completion_reassembles_to_the_reply_and_ends_done(url):
    raw = _post(url + "/chat/completions", {"model": "m", "stream": True, "messages": []}).decode()
    datas = [line[len("data: "):] for line in raw.splitlines() if line.startswith("data: ")]
    assert datas[-1] == "[DONE]"
    text = "".join(json.loads(d)["choices"][0]["delta"].get("content", "") for d in datas[:-1])
    assert text == REPLY


def test_models_and_the_request_counter(url):
    assert _get(url + "/v1/models")["data"][0]["id"] == MODEL
    assert _get(url + "/requests") == {"chat_completions": 0}
    _post(url + "/v1/chat/completions", {"messages": []})
    assert _get(url + "/requests") == {"chat_completions": 1}


def test_the_reply_is_a_stage_proposal_the_demo_never_makes():
    body = json.loads(REPLY[len("```json\n"):-len("\n```")])
    assert body["buehne"] == [{"action": "mirror", "text": MARKER}]
    meeting = (REPO / "deploy" / "demo" / "meeting.jsonl").read_text(encoding="utf-8")
    assert MARKER not in meeting
````


- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_fake_openai.py`
Expected: `1 error` (ModuleNotFoundError: No module named 'fake_openai')

- [ ] **Step 3: Write the fake**

````python
# tests/fake_openai.py (new)
"""Fake OpenAI-compatible chat completions server, for the CI job
`agent-fake-llm` (no real key, no network).

Every chat completion answers with `REPLY`: the fenced JSON reply the
consumer files, carrying one stage proposal whose text is `MARKER`. The
recorded demo answers (`deploy/demo/meeting.jsonl`) never contain
`MARKER`, so `MARKER` on the stage proves the proposal came through the
Hermes agent and this server, not from the fake worker.

    GET  /v1/models                -> one model, `fake-model`
    POST /v1/chat/completions      -> `REPLY`, streamed when `"stream": true`
    GET  /requests                 -> {"chat_completions": n}

The `/v1` prefix is optional on every route.

    python3 tests/fake_openai.py --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MARKER = "Proposal through the agent API"
MODEL = "fake-model"
REPLY = "```json\n" + json.dumps({
    "verlauf": ["The agent API answered."],
    "buehne": [{"action": "mirror", "text": MARKER}],
}) + "\n```"


class Counter:
    def __init__(self) -> None:
        self.n = 0
        self.lock = threading.Lock()

    def add(self) -> None:
        with self.lock:
            self.n += 1


def _completion(model: str) -> dict:
    return {"id": "chatcmpl-fake", "object": "chat.completion", "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": REPLY}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


def _chunks(model: str) -> list[dict]:
    base = {"id": "chatcmpl-fake", "object": "chat.completion.chunk",
            "created": int(time.time()), "model": model}
    return [
        {**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": REPLY},
                              "finish_reason": None}]},
        {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}},
    ]


def make_handler(counter: Counter):
    class Handler(BaseHTTPRequestHandler):
        def _route(self) -> str:
            path = self.path.split("?", 1)[0]
            return path[len("/v1"):] if path.startswith("/v1/") else path

        def _json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            route = self._route()
            if route == "/models":
                return self._json(200, {"object": "list",
                                        "data": [{"id": MODEL, "object": "model", "owned_by": "fake"}]})
            if route == "/requests":
                return self._json(200, {"chat_completions": counter.n})
            return self._json(404, {"error": {"message": "not found"}})

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                body = {}
            if self._route() != "/chat/completions":
                return self._json(404, {"error": {"message": "not found"}})
            counter.add()
            model = str(body.get("model") or MODEL)
            if not body.get("stream"):
                return self._json(200, _completion(model))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for chunk in _chunks(model):
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode("utf-8"))
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

        def log_message(self, *args):
            pass

    return Handler


def serve(host: str, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(Counter()))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True, name="fake-openai").start()
    return server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tests/fake_openai.py")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args(argv)
    serve(a.host, a.port)
    print(f"fake OpenAI-compatible server on {a.host}:{a.port}", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
````


- [ ] **Step 4: Run it to see it pass**

Run: `python3 -m pytest -q tests/test_fake_openai.py`
Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add tests/fake_openai.py tests/test_fake_openai.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "tests: fake OpenAI-compatible server whose answer is a marked stage proposal"
```

### Task B6: The meeting's main turn over the Agent API (`gateway/api_worker.py`)

ADR 0005 decides every agent call goes through `AgentPort` and names the open step: the main turn's transport switch (`docs/adr/0005-agent-api-hermes-api-server.md:18`). Today the main turn always runs a worker subprocess (`gateway/consumer.py:3641-3649`); the seam covers only the lanes (`:2207-2231`). This task adds the switch without touching the consumer: a `--worker-command` that speaks the worker line protocol and runs each turn through the existing `SeamRunner` over `HermesApiAgentPort`. No new `AgentPort` adapter; ADR 0005 unchanged.

**Files:**
- Create: `gateway/api_worker.py`
- Modify: `docs/architecture/blocks-inventory.md` (one row: `gateway/api_worker.py` → `core:agent`)
- Test: `tests/test_api_worker.py`

**Interfaces:**
- Consumes: `gateway/agent_lane.py` `SeamRunner(port, *, context_id, briefing, turns_per_session, log).run(Job) -> {"ok","final","usage","error"}`; `gateway/lanes.py` `Job(id, prompt, timeout)`; `shared.agent.HermesApiAgentPort(base, key, timeout_s)`; `tests/consumer_harness.py` `run_consumer(..., extra_args, env_extra, until)`; `tests/fake_openai.MARKER` (B5).
- Produces: `python3 gateway/api_worker.py --session-id S` reading `COTHINKER_AGENT_URL`, `COTHINKER_AGENT_KEY_ENV` (default `API_SERVER_KEY`); `main(argv, *, environ, stdin, stdout, port_factory) -> int`; `MAIN_TURNS_PER_SESSION`, `TURN_TIMEOUT_S`.
- Keeps `tests/test_agent_port.py`'s no-leak grep green: no `/api/sessions` or `Authorization: Bearer` under `gateway/*.py`.

- [ ] **Step 1: Write the failing test**

````python
# tests/test_api_worker.py (new)
"""gateway/api_worker.py: the meeting's main turn over the Agent API
(ADR 0005), unit-level and through the real consumer."""
from __future__ import annotations

import http.server
import io
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import api_worker  # noqa: E402
from fake_openai import MARKER  # noqa: E402

from shared.agent import FakeAgentPort  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
API_WORKER = REPO / "gateway" / "api_worker.py"


def _run(lines: list[dict], environ: dict, port=None) -> tuple[int, list[dict]]:
    stdin = io.StringIO("".join(json.dumps(m) + "\n" for m in lines))
    stdout = io.StringIO()
    code = api_worker.main(["--session-id", "s1", "--model", "ignored"], environ=environ,
                           stdin=stdin, stdout=stdout,
                           port_factory=lambda url, key: port or FakeAgentPort())
    return code, [json.loads(z) for z in stdout.getvalue().splitlines()]


ENV = {"COTHINKER_AGENT_URL": "http://agent:8642", "API_SERVER_KEY": "k" * 16}


def test_ready_then_one_result_per_turn_with_the_agents_reply():
    code, out = _run([{"type": "turn", "id": "t1", "prompt": "hello"},
                      {"type": "other"},
                      {"type": "turn", "id": "t2", "prompt": "again"}], ENV)
    assert code == 0
    assert out[0] == {"type": "ready", "session_id": "s1"}
    results = [m for m in out if m["type"] == "result"]
    assert [(r["id"], r["ok"], r["failed"], r["final"]) for r in results] == [
        ("t1", True, False, "hello"), ("t2", True, False, "again")]


def test_the_main_turn_keeps_one_agent_session():
    port = FakeAgentPort()
    _run([{"type": "turn", "id": f"t{i}", "prompt": "x"} for i in range(3)], ENV, port)
    assert len(port.opened) == 1


@pytest.mark.parametrize("environ", [
    {"API_SERVER_KEY": "k" * 16},
    {"COTHINKER_AGENT_URL": "http://agent:8642"},
    {"COTHINKER_AGENT_URL": "http://agent:8642", "COTHINKER_AGENT_KEY_ENV": "OTHER_KEY",
     "API_SERVER_KEY": "k" * 16},
])
def test_without_url_or_key_it_refuses_naming_variables_only(environ):
    code, out = _run([], environ)
    assert code == 2
    assert out[0]["type"] == "log" and out[0]["level"] == "error"
    assert "COTHINKER_AGENT_URL" in out[0]["text"]
    assert "k" * 16 not in out[0]["text"]


def test_a_failed_turn_is_a_failed_result_not_a_crash():
    port = FakeAgentPort()
    from shared.agent import Event
    port.script("x", [Event(kind="failed", reason="run.failed")])
    _code, out = _run([{"type": "turn", "id": "t1", "prompt": "x"}], ENV, port)
    [result] = [m for m in out if m["type"] == "result"]
    assert result["ok"] is False and result["failed"] is True
    assert "agent turn failed" in result["error"]


# ---------------------------------------------------- through the real consumer
def _fake_hermes(reply: str):
    """A Hermes API server double: `/api/sessions` + `/chat/stream` SSE."""
    seen = {"auth": [], "turns": 0}
    sse = ("event: assistant.delta\n"
           f"data: {json.dumps({'delta': reply})}\n\n"
           "event: run.completed\n"
           'data: {"usage": {"input_tokens": 1}}\n\n').encode("utf-8")

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            self.rfile.read(length)
            seen["auth"].append(self.headers.get("Authorization"))
            if self.path.endswith("/chat/stream"):
                seen["turns"] += 1
                body, ctype = sse, "text/event-stream"
            else:
                body, ctype = json.dumps({"session": {"id": "sess-1"}}).encode(), "application/json"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, seen


def test_a_stage_proposal_comes_through_the_agent_api_into_the_stage_file(tmp_path):
    from consumer_harness import run_consumer
    reply = "```json\n" + json.dumps({"buehne": [{"action": "mirror", "text": MARKER}]}) + "\n```"
    server, seen = _fake_hermes(reply)
    try:
        run = run_consumer(
            tmp_path, finals=["We plan the reading weekend."],
            extra_args=["--worker-command", f"{sys.executable} {API_WORKER}"],
            env_extra={"COTHINKER_AGENT_URL": f"http://127.0.0.1:{server.server_address[1]}",
                       "API_SERVER_KEY": "ci-key-0123456789"},
            until=lambda sd: MARKER in (sd / "buehne.json").read_text(encoding="utf-8"))
    finally:
        server.shutdown()
        server.server_close()
    assert run.returncode == 0 and not run.timed_out, run.log
    assert (run.stage_json or {}).get("mirror") == MARKER
    assert seen["turns"] >= 1
    assert set(seen["auth"]) == {"Bearer ci-key-0123456789"}
````


- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_api_worker.py`
Expected: `1 error` (ModuleNotFoundError: No module named 'api_worker')

- [ ] **Step 3: Write the worker**

```python
# gateway/api_worker.py (new)
#!/usr/bin/env python3
# CoThinker — the meeting's main turn over the Agent API
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software under the GNU Affero General Public
# License, version 3. It comes WITHOUT ANY WARRANTY. See LICENSE.
"""`--worker-command` for `COTHINKER_AGENT=api`: the worker line protocol
of `gateway/worker.py` (`WorkerClient`) on stdin/stdout, every turn sent
through the Agent API (`AgentPort`, ADR 0005) instead of an in-process
agent import.

    in    {"type":"turn","id":"t17","prompt":"..."}
    out   {"type":"ready","session_id":"..."}
    out   {"type":"result","id":"t17","ok":true,"failed":false,
           "partial":false,"final":"...","usage":{...},"error":null}
    out   {"type":"log","level":"error","text":"..."}

The turn itself is `gateway/agent_lane.py`'s `SeamRunner` over
`shared.agent.HermesApiAgentPort` -- the same path the coach lane already
uses with `COTHINKER_AGENT=api`, so the timeout wording, the failure
handling and the session reuse are not a second copy. Unlike a lane, the
main turn keeps ONE agent session for the whole meeting (the serial worker
does not run with `--no-history` either); a failed or timed-out turn drops
it and the next turn opens a fresh one.

Configuration is the agent seam's own (`gateway/consumer.py`
`agent_seam()`): `COTHINKER_AGENT_URL`, and the key in the variable named
by `COTHINKER_AGENT_KEY_ENV` (default `API_SERVER_KEY`). Missing either is
one `log` line naming the variables -- never a value -- and exit code 2.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Callable, Mapping, TextIO

_HERE = Path(__file__).resolve().parent
for _p in (str(_HERE), str(_HERE.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from agent_lane import SeamRunner  # noqa: E402
from lanes import Job  # noqa: E402

# One session for the whole meeting; SeamRunner still drops it after a
# failure or a timeout.
MAIN_TURNS_PER_SESSION = 1_000_000
TURN_TIMEOUT_S = 900.0


def _port(url: str, key: str):
    from shared.agent import HermesApiAgentPort
    return HermesApiAgentPort(url, key, timeout_s=TURN_TIMEOUT_S)


def main(argv: list[str] | None = None, *, environ: Mapping[str, str] | None = None,
         stdin: TextIO | None = None, stdout: TextIO | None = None,
         port_factory: Callable[[str, str], object] = _port) -> int:
    environ = os.environ if environ is None else environ
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    ap = argparse.ArgumentParser(prog="gateway/api_worker.py")
    ap.add_argument("--session-id", required=True)
    a, _ignored = ap.parse_known_args(argv)

    def send(obj: dict) -> None:
        stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        stdout.flush()

    url = (environ.get("COTHINKER_AGENT_URL") or "").strip()
    key_env = (environ.get("COTHINKER_AGENT_KEY_ENV") or "").strip() or "API_SERVER_KEY"
    key = (environ.get(key_env) or "").strip()
    if not url or not key:
        send({"type": "log", "level": "error",
              "text": f"COTHINKER_AGENT=api needs COTHINKER_AGENT_URL and the key in ${key_env}"})
        return 2

    runner = SeamRunner(port_factory(url, key), context_id=a.session_id,
                        turns_per_session=MAIN_TURNS_PER_SESSION,
                        log=lambda *parts: send({"type": "log", "level": "info",
                                                 "text": " ".join(map(str, parts))}))
    send({"type": "ready", "session_id": a.session_id})
    for raw in stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(msg, dict) or msg.get("type") != "turn":
            continue
        result = runner.run(Job(id=str(msg.get("id")), prompt=str(msg.get("prompt") or ""),
                                timeout=TURN_TIMEOUT_S))
        send({"type": "result", "id": msg.get("id"), "ok": bool(result["ok"]),
              "failed": not result["ok"], "partial": False, "final": result["final"],
              "usage": result.get("usage") or {}, "error": result.get("error") or None})
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdin, sys.stdout):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    sys.exit(main())
```


```markdown
# docs/architecture/blocks-inventory.md (replace lines 278-278)
gateway/agent_lane.py                                                             core:agent
gateway/api_worker.py                                                             core:agent
```


- [ ] **Step 4: Run it (and the seam's own tests) to see it pass**

Run: `python3 -m pytest -q tests/test_api_worker.py tests/test_agent_port.py tests/contract/agent/test_agent_contract.py`
Expected: `64 passed`

- [ ] **Step 5: Commit** (inventory check after `git add`, must print `OK`)

```bash
git add gateway/api_worker.py tests/test_api_worker.py docs/architecture/blocks-inventory.md
python3 docs/architecture/inventory_check.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "gateway: main turn over the Agent API for COTHINKER_AGENT=api (ADR 0005)"
```

### Task B7: Service launchers (and the meeting page's two compose options)

**Files:**
- Create: `deploy/launch.py`
- Modify: `demo/session_server.py` (optional `DEMO_SESSION_HOST`, `DEMO_PAGE_FILE`; additive)
- Test: `tests/test_deploy_launch.py`, `tests/test_deploy_jitsi.py`, `tests/test_deploy_demo_pipeline.py`

**Interfaces:**
- Consumes: B1 (`FAKE_WORKER_SCRIPT`, meeting), B2 (`serve_lines`, `load_meeting`), B3 (`BY_NAME`, `API_SERVER_KEY_MIN`), B6 (`gateway/api_worker.py`); existing `gateway/consumer.py`, `stage/stage.py`, `surfaces.contract`, `surfaces.operator`, `demo/session_server.py` `robo_join_url`, `stt/fundusapps/bbb_tap`.
- Produces: `python -m deploy.launch consumer|stage|contract|operator|meeting|tap [--data /data] [--token-dir]`; `worker_command(environ) -> (str, dict)`; `consumer(environ, data) -> (argv, env)`; `stage(environ, data, token_factory) -> (argv, env, banner)`; `contract(...)`; `operator(environ, token_dir, token_factory)`; `meeting(environ, token_factory)`; `tap(environ, profile_dir) -> (chromium_argv, tap_argv, env)`; `Refused`; constants `STT_URL="http://stt:5051"`, ports 8020/8092/8093/8094, `CDP_PORT=9223`. Stage banner: `CoThinker is running. Open the stage: http://localhost:<STAGE_PORT>/?t=<token>` (B10's smoke reads it).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_deploy_launch.py (new)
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
```


```python
# tests/test_deploy_jitsi.py (new)
"""Profile jitsi, the Python half: the meeting page launcher and session
endpoint, and the listen-only tap launcher (deploy/launch.py). The
compose half (images, `docker compose --profile jitsi config`) is the CI
job `profiles`."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from deploy import launch
from deploy.launch import Refused, main

REPO = Path(__file__).resolve().parents[1]
SENTINEL = "sentinel-secret-4711"
CALL = {"JITSI_JWT_SECRET": SENTINEL, "MEETING_TOKEN": "meet-tok",
        "JITSI_PUBLIC_URL": "https://meet.example.org", "MEETING_ROOM": "riverside"}


def test_the_meeting_page_needs_its_secret_and_token():
    with pytest.raises(Refused, match="needs JITSI_JWT_SECRET, MEETING_TOKEN"):
        launch.meeting({})


def test_the_meeting_launcher_maps_env_onto_the_session_endpoint():
    argv, env, banner = launch.meeting(CALL, token_factory=lambda: "throwaway")
    assert argv[1].endswith("demo/session_server.py")
    assert (env["DEMO_TOKEN"], env["DEMO_DOMAIN"], env["DEMO_ROOM"]) == (
        "meet-tok", "meet.example.org", "riverside")
    assert env["STAGE_TOKEN"] == "throwaway"
    assert env["DEMO_SESSION_HOST"] == "0.0.0.0" and env["DEMO_SESSION_PORT"] == "8094"
    assert banner == "Meeting page: http://localhost:8094/meeting/?t=meet-tok"
    assert SENTINEL not in banner


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _session_server(extra: dict):
    port = _free_port()
    _argv, meeting_env, _banner = launch.meeting(CALL, token_factory=lambda: "s")
    env = dict(os.environ)
    env.update(meeting_env)
    env.update(extra, DEMO_SESSION_HOST="127.0.0.1", DEMO_SESSION_PORT=str(port))
    proc = subprocess.Popen([sys.executable, str(REPO / "demo" / "session_server.py")],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(base + "/api/session", timeout=2)
        except urllib.error.HTTPError:
            break                                   # up: 404 for a missing token
        except OSError:
            time.sleep(0.1)
    return proc, base


def _status(url: str) -> int:
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def test_the_session_endpoint_serves_the_page_and_answers_beside_it():
    proc, base = _session_server({})
    try:
        with urllib.request.urlopen(base + "/meeting/", timeout=5) as r:
            assert "api/session" in r.read().decode()
        with urllib.request.urlopen(base + "/meeting/api/session?t=meet-tok&name=Ada", timeout=5) as r:
            body = json.loads(r.read())
        assert body["domain"] == "meet.example.org" and body["room"] == "riverside"
        assert _status(base + "/meeting/api/session?t=wrong&name=Ada") == 404
    finally:
        proc.terminate()
        _out, err = proc.communicate(timeout=10)
    assert "meet-tok" not in err and SENTINEL not in err


def test_without_a_page_file_the_meeting_path_is_not_served():
    proc, base = _session_server({"DEMO_PAGE_FILE": ""})
    try:
        assert _status(base + "/meeting/") == 404
        assert _status(base + "/api/session?t=meet-tok&name=Ada") == 200
    finally:
        proc.terminate()
        proc.communicate(timeout=10)


def test_the_tap_refuses_the_replay_engine():
    with pytest.raises(Refused, match="needs STT_ENGINE=speechmatics-eu or whisper-local"):
        launch.tap(dict(CALL, STT_ENGINE="replay"), Path("/tmp/p"))
    with pytest.raises(Refused, match="needs STT_ENGINE"):
        launch.tap(CALL, Path("/tmp/p"))


def test_the_tap_joins_as_robo_with_the_url_in_the_environment_only(tmp_path):
    chromium, argv, env = launch.tap(dict(CALL, STT_ENGINE="speechmatics-eu"), tmp_path)
    assert chromium[0] == "chromium" and "--no-sandbox" in chromium
    assert "--remote-debugging-port=9223" in chromium
    assert argv[1:3] == ["-m", "fundusapps.bbb_tap"]
    assert argv[argv.index("--pcm") + 1] == "tcp:127.0.0.1:5053"
    assert env["BBB_JOIN_URL"].startswith("https://meet.example.org/riverside?jwt=")
    assert not any("jwt=" in a for a in chromium + argv)


def test_main_starts_the_browser_before_the_tap(tmp_path):
    order = []
    code = main(["tap", "--token-dir", str(tmp_path)], dict(CALL, STT_ENGINE="whisper-local"),
                run=lambda a, e: order.append(("tap", a[2])),
                start_browser=lambda a: order.append(("browser", a[0])))
    assert code == 0
    assert order == [("browser", "chromium"), ("tap", "fundusapps.bbb_tap")]
```


```python
# tests/test_deploy_demo_pipeline.py (new)
"""The zero-key demo end to end, without Docker: the replay engine, the real
consumer with the recorded answers and the real stage, started with the
same command lines `deploy/launch.py` builds for the compose services.
The compose-level run of the same thing is the CI job `demo`."""
from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

from deploy import launch
from deploy.replay_stt import DEFAULT_MEETING, load_meeting, serve_lines

TOKEN = "pipeline-test-token"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _swap(argv: list[str], flag: str, value: str) -> list[str]:
    argv = list(argv)
    argv[argv.index(flag) + 1] = value
    return argv


def _parts(port: int) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/parts?t={TOKEN}", timeout=5) as r:
        return json.loads(r.read())


def _scripted(action: str) -> set:
    out = set()
    for line in load_meeting(DEFAULT_MEETING):
        for item in (line.get("agent") or {}).get("buehne", []):
            if item["action"] == action:
                out.add(item["text"])
    return out


def test_the_invented_meeting_fills_the_stage_through_the_real_pipeline(tmp_path):
    stt = serve_lines(load_meeting(DEFAULT_MEETING), host="127.0.0.1", port=0, speed=8.0)
    procs = []
    base = {k: v for k, v in os.environ.items() if not k.startswith(("COTHINKER_", "FAKE_WORKER"))}
    try:
        argv, env = launch.consumer(base, tmp_path / "data")
        argv = _swap(argv, "--stt", f"http://127.0.0.1:{stt.server_address[1]}")
        procs.append(subprocess.Popen(argv + ["--pause", "0.5"], env=env, cwd=launch.REPO,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        port = _free_port()
        argv, env, _banner = launch.stage(dict(base, STAGE_TOKEN=TOKEN), tmp_path / "data")
        procs.append(subprocess.Popen(_swap(_swap(argv, "--port", str(port)), "--host", "127.0.0.1"),
                                      env=env, cwd=launch.REPO,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        first, last = None, {}
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                last = _parts(port)
            except OSError:
                time.sleep(0.5)
                continue
            first = first or last["mark"]
            if last.get("decisions") and last.get("mirror") and last.get("headline"):
                break
            time.sleep(0.5)
    finally:
        for p in procs:
            p.send_signal(signal.SIGTERM)
        for p in procs:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()
        stt.shutdown()
        stt.server_close()
    assert last.get("headline") in _scripted("headline"), last
    assert last.get("mirror") in _scripted("mirror"), last
    assert last["mark"] != first
    pointer = Path(tmp_path / "data" / "run" / "session.path")
    assert pointer.is_file(), "the contract service follows this pointer"
```


- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q tests/test_deploy_launch.py tests/test_deploy_jitsi.py tests/test_deploy_demo_pipeline.py`
Expected: `3 errors` (ImportError: cannot import name 'launch' from 'deploy')

- [ ] **Step 3: Write the launchers and the session endpoint's two options**

```python
# deploy/launch.py (new)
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
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO), env.get("PYTHONPATH", "")]))
    run(child, env)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```


```python
# demo/session_server.py (replace lines 157-157)
    host = env.get("DEMO_SESSION_HOST", "127.0.0.1")
    srv = ThreadingHTTPServer((host, port), make_handler(env))
```

```python
# demo/session_server.py (replace lines 125-125)
            page = env.get("DEMO_PAGE_FILE")
            if page and parts.path == "/meeting/":
                with open(page, "rb") as fh:
                    return self._send(200, fh.read(), "text/html; charset=utf-8")
            if parts.path not in ("/api/session", "/meeting/api/session"):
```

```python
# demo/session_server.py (replace lines 10-10)
DEMO_ROOM, JWT_ISS (default "cothinker"), DEMO_SESSION_PORT.
Optional, for the compose profile jitsi (deploy/launch.py `meeting`):
DEMO_SESSION_HOST (default 127.0.0.1) and DEMO_PAGE_FILE -- when set, that
page is served at /meeting/ and the endpoint also answers at
/meeting/api/session, the path the page asks relative to itself.
```


- [ ] **Step 4: Run them (and the endpoint's existing tests) to see them pass**

Run: `python3 -m pytest -q tests/test_deploy_launch.py tests/test_deploy_jitsi.py tests/test_deploy_demo_pipeline.py tests/test_demo_session_server.py`
Expected: `25 passed`

`test_deploy_demo_pipeline.py` is the Docker-free run of the default stack: the replay engine, the real consumer with the recorded answers and the real `stage/stage.py`, started with the launchers' own command lines; it asserts a scripted headline and mirror on `/parts` and a changed `mark`.

- [ ] **Step 5: Commit**

```bash
git add deploy/launch.py demo/session_server.py tests/test_deploy_launch.py tests/test_deploy_jitsi.py tests/test_deploy_demo_pipeline.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "deploy: launchers for the compose services; meeting page served at /meeting/"
```

### Task B8: Operator console shows per group whether it is configured, never a value

**Files:**
- Modify: `surfaces/operator/models.py` (`ConfigGroup`, `OperatorStatus.config`), `surfaces/operator/__main__.py` (`--config-from-env`, `--console-dir`, `mount_console`), `surfaces/operator_console/index.html`, `texts.js`, `views.js`, `surfaces/operator_console/tests/test_operator_console_empty.py`
- Create: `surfaces/operator/config_backend.py`
- Modify: `docs/architecture/blocks-inventory.md` (one row: `surfaces/operator/config_backend.py` → `core:surface-api`)
- Regenerate: `surfaces/operator/openapi.json`, `surfaces/operator/asyncapi.yaml`
- Test: `tests/test_operator_config.py`, `surfaces/operator_console/tests/test_operator_console_config.py`

**Interfaces:**
- Consumes: `shared.stack_config.config_groups`, `VARS` (B3).
- Produces: `ConfigGroup{name: agent|stt|call|tokens, title, state: demo|off|configured|incomplete|generated, missing: list[str]}`; `OperatorStatus.config: list[ConfigGroup] = []` (last field, defaulted, so `empty_status()` and every existing backend stay valid); `ConfigReportingBackend(inner, environ)`; `build_fixture_app(token, cors_origins=None, environ=None)`; `mount_console(app, dir)` → `/console/`. The console opens as `/console/index.html?token=<t>` (its `?api=` default is `/operator/`, same origin).
- Design gate: the console change is a front-end change; it reuses the existing `ok`/`danger` classes and adds no colour, font or size literal (rule 11; `test_operator_console_tokens.py` stays green).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_operator_config.py (new)
"""The operator's configuration report (`--config-from-env`): per group
whether it is configured, never a value -- checked with a sentinel secret in
every variable of the stack, across the status, the push channel, the
served console files and the process's own log output."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from fastapi.testclient import TestClient

from shared.stack_config import VARS
from surfaces.operator.__main__ import build_fixture_app, mount_console

REPO = Path(__file__).resolve().parents[1]
CONSOLE = REPO / "surfaces" / "operator_console"
TOKEN = "operator-config-test-token"
SENTINEL = "sentinel-secret-4711"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def _environ() -> dict:
    env = {v.name: SENTINEL for v in VARS}
    env.update(COTHINKER_AGENT="api", STT_ENGINE="speechmatics-eu")
    return env


def _client() -> TestClient:
    return TestClient(mount_console(build_fixture_app(TOKEN, environ=_environ()), CONSOLE))


def test_status_reports_every_group_and_no_value():
    with _client() as client:
        r = client.get("/operator/status", headers=AUTH)
    assert r.status_code == 200
    config = {g["name"]: g["state"] for g in r.json()["config"]}
    assert config == {"agent": "configured", "stt": "configured", "call": "configured",
                      "tokens": "configured"}
    assert SENTINEL not in r.text


def test_without_the_flag_the_status_has_no_config_report():
    with TestClient(build_fixture_app(TOKEN)) as client:
        assert client.get("/operator/status", headers=AUTH).json()["config"] == []


def test_the_console_is_served_same_origin_and_carries_no_value():
    with _client() as client:
        page = client.get("/console/index.html")
        views = client.get("/console/views.js")
    assert page.status_code == 200 and 'data-panel="config"' in page.text
    assert views.status_code == 200
    assert SENTINEL not in page.text + views.text


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_the_running_process_never_prints_or_pushes_a_value(tmp_path):
    token_file = tmp_path / "token"
    token_file.write_text(TOKEN)
    port = _free_port()
    env = dict(os.environ, **_environ(), PYTHONPATH=str(REPO))
    proc = subprocess.Popen(
        [sys.executable, "-m", "surfaces.operator", "--fixtures", "--config-from-env",
         "--console-dir", str(CONSOLE), "--token-file", str(token_file),
         "--host", "127.0.0.1", "--port", str(port)],
        cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        body, event = "", ""
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not body:
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{port}/operator/status", headers=AUTH)
                with urllib.request.urlopen(req, timeout=5) as r:
                    body = r.read().decode()
            except OSError:
                time.sleep(0.3)
        req = urllib.request.Request(f"http://127.0.0.1:{port}/operator/events", headers=AUTH)
        with urllib.request.urlopen(req, timeout=10) as r:
            while "data:" not in event:
                event += r.readline().decode()
    finally:
        proc.terminate()
        log, _ = proc.communicate(timeout=20)
    assert json.loads(body)["config"], body
    assert '"config"' in event
    assert SENTINEL not in body + event + log
```


```python
# surfaces/operator_console/tests/test_operator_console_config.py (new)
"""The console's Configuration panel: one row per group with its state
word and the names of missing variables, never a value (sentinel)."""
from __future__ import annotations

from shared.stack_config import VARS
from surfaces.operator.app import create_app
from surfaces.operator.check import _ServerThread
from surfaces.operator.config_backend import ConfigReportingBackend
from surfaces.operator.fixtures import FixtureOperatorBackend, OperatorFrame
from surfaces.operator_console.tests.helpers import TOKEN, empty_status

SENTINEL = "sentinel-secret-4711"


def test_the_panel_shows_every_group_and_never_a_value(surface_url, page, shot_dir):
    environ = {v.name: SENTINEL for v in VARS if v.secret}
    environ.update(COTHINKER_AGENT="api", STT_ENGINE="speechmatics-eu", LLM_BASE_URL="",
                   SPEECHMATICS_API_KEY="")
    backend = ConfigReportingBackend(
        FixtureOperatorBackend(frames=[OperatorFrame(delay_s=0.0, status=empty_status())]), environ)
    server = _ServerThread(create_app(backend, TOKEN, cors_origins=["*"], push_interval_s=0.2))
    api = f"{server.start()}/operator/"
    try:
        page.goto(f"{surface_url}?api={api}&token={TOKEN}")
        page.wait_for_selector('[data-panel="config"] [data-row]')
        rows = page.locator('[data-panel="config"] [data-row]')
        states = {rows.nth(i).get_attribute("data-group"): rows.nth(i).get_attribute("data-state")
                  for i in range(rows.count())}
        assert states == {"agent": "incomplete", "stt": "incomplete", "call": "incomplete",
                          "tokens": "generated"}
        stt = page.locator('[data-panel="config"] [data-group="stt"]').inner_text()
        assert stt == "Speech-to-text: incomplete · missing: SPEECHMATICS_API_KEY"
        assert SENTINEL not in page.content()
        page.screenshot(path=str(shot_dir / "config.png"), full_page=True)
        assert page.console_errors == []
    finally:
        server.stop()
```


```python
# surfaces/operator_console/tests/test_operator_console_empty.py (replace lines 12-12)
    "call": "No call yet.", "errors": "No errors.", "config": "No configuration reported.",
```


- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q tests/test_operator_config.py surfaces/operator_console/tests/test_operator_console_config.py surfaces/operator_console/tests/test_operator_console_empty.py`
Expected: `2 errors` (ImportError: cannot import name 'mount_console' from 'surfaces.operator.__main__')

- [ ] **Step 3: Model, backend wrapper, flags, console panel**

```python
# surfaces/operator/models.py (replace lines 115-115)
    can_switch_project: bool = Field(description="Whether `POST /operator/project` would be accepted right now.", examples=[False])
    config: list[ConfigGroup] = Field(
        default_factory=list,
        description="Per configuration group whether it is configured; empty when the backend does not report it.")
```

```python
# surfaces/operator/models.py (replace lines 101-101)

ConfigGroupName = Literal["agent", "stt", "call", "tokens"]
ConfigState = Literal["demo", "off", "configured", "incomplete", "generated"]


class ConfigGroup(BaseModel):
    """One group of the deployment's `.env` (shared/stack_config.py): whether
    it is configured, and the NAMES of what is missing -- never a value."""

    name: ConfigGroupName = Field(description="Which configuration group this entry reports on.", examples=["stt"])
    title: str = Field(description="Display title of the group.", examples=["Speech-to-text"])
    state: ConfigState = Field(
        description="`demo`: the zero-key demo default; `off`: not used; `configured`: complete;"
        " `incomplete`: a required variable is missing; `generated`: tokens are generated per start.",
        examples=["configured"])
    missing: list[str] = Field(default_factory=list, description="Names of the variables still missing; never a value.",
                               examples=[["SPEECHMATICS_API_KEY"]])


```


```python
# surfaces/operator/config_backend.py (new)
"""`--config-from-env`: an `OperatorBackend` that adds the deployment's
configuration report (`OperatorStatus.config`) to another backend's status.

The report is computed once, at start, from the process environment by
`shared.stack_config.config_groups` -- per group a state and the NAMES of
missing variables. No value of any variable is kept on this object or ever
reaches a response.
"""
from __future__ import annotations

from typing import Mapping

from shared.stack_config import config_groups
from surfaces.operator.backend import OperatorBackend
from surfaces.operator.models import ConfigGroup, OperatorStatus, Project


class ConfigReportingBackend:
    def __init__(self, inner: OperatorBackend, environ: Mapping[str, str]) -> None:
        self._inner = inner
        self._config = [ConfigGroup.model_validate(g) for g in config_groups(environ)]

    def _with_config(self, status: OperatorStatus) -> OperatorStatus:
        return status.model_copy(update={"config": list(self._config)})

    def status(self) -> OperatorStatus:
        return self._with_config(self._inner.status())

    def projects(self) -> list[Project]:
        return self._inner.projects()

    def start(self, project_id: str, title: str) -> OperatorStatus:
        return self._with_config(self._inner.start(project_id, title))

    def stop(self, confirm: bool, force: bool = False) -> OperatorStatus:
        return self._with_config(self._inner.stop(confirm, force))

    def set_project(self, project_id: str) -> OperatorStatus:
        return self._with_config(self._inner.set_project(project_id))

    async def run(self) -> None:
        await self._inner.run()
```


```python
# surfaces/operator/__main__.py (replace lines 84-84)
        app = build_fixture_app(token, cors_origins=args.cors_origins)
    if args.console_dir:
        mount_console(app, args.console_dir)
```

```python
# surfaces/operator/__main__.py (replace lines 82-82)
        app = build_demo_kit_app(args.demo_kit, args.projects_file, token, cors_origins=args.cors_origins)
    elif args.config_from_env:
        app = build_fixture_app(token, cors_origins=args.cors_origins, environ=os.environ)
```

```python
# surfaces/operator/__main__.py (replace lines 69-69)
                         help="allow this origin via CORS (repeatable); default: same-origin only")
    parser.add_argument("--config-from-env", action="store_true",
                         help="with --fixtures: report the deployment's configuration groups"
                              " (shared/stack_config.py) from this process's environment")
    parser.add_argument("--console-dir", metavar="DIR",
                         help="serve the operator console's static files under /console/")
```

```python
# surfaces/operator/__main__.py (replace lines 33-35)
def build_fixture_app(token: str, cors_origins: list[str] | None = None,
                      environ: Mapping[str, str] | None = None) -> FastAPI:
    """`environ` given: the status also reports the deployment's
    configuration groups (`--config-from-env`)."""
    backend = FixtureOperatorBackend()
    if environ is not None:
        backend = ConfigReportingBackend(backend, environ)
    return create_app(backend, token, cors_origins=cors_origins)


def mount_console(app: FastAPI, console_dir: str | Path) -> FastAPI:
    """Serve the operator console's static files under `/console/`, same
    origin as `/operator/` (the console's default `?api=`)."""
    app.mount("/console", StaticFiles(directory=str(console_dir), html=True), name="console")
    return app
```

```python
# surfaces/operator/__main__.py (replace lines 25-25)
from surfaces.operator.auth import load_token
from surfaces.operator.config_backend import ConfigReportingBackend
```

```python
# surfaces/operator/__main__.py (replace lines 22-22)
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
```

```python
# surfaces/operator/__main__.py (replace lines 19-19)
from pathlib import Path
from typing import Mapping
```


```html
# surfaces/operator_console/index.html (replace lines 45-45)
    <section data-panel="call"><h2></h2><dl class="content"></dl><p class="empty" data-empty="call"></p></section>
    <section data-panel="config"><h2></h2><ul class="content"></ul><p class="empty" data-empty="config"></p></section>
```


```javascript
# surfaces/operator_console/texts.js (replace lines 15-16)
    updates: "No update yet.", config: "No configuration reported.",
  },
  config: { demo: "demo, no key needed", off: "off", configured: "configured", incomplete: "incomplete",
            generated: "generated at every start", missing: "missing" },
```

```javascript
# surfaces/operator_console/texts.js (replace lines 8-8)
    chat: "Chat", config: "Configuration",
```


```javascript
# surfaces/operator_console/views.js (replace lines 97-97)

  // Configuration groups (shared/stack_config.py): the state word and the
  // names of missing variables -- the status never carries a value.
  fill(panel("config").querySelector(".content"), "config", (status.config || []).map((g) => {
    const missing = g.missing.length ? ` · ${TEXT.config.missing}: ${g.missing.join(", ")}` : "";
    return el("li", `${g.title}: ${TEXT.config[g.state]}${missing}`,
      { class: CONFIG_CLASS[g.state], "data-group": g.name, "data-state": g.state });
  }));

```

```javascript
# surfaces/operator_console/views.js (replace lines 39-39)
const LEVEL_CLASS = { info: "", warning: "warn", error: "danger" };
// Configuration state: always the word, the colour only in addition.
const CONFIG_CLASS = { demo: "ok", configured: "ok", off: "", generated: "", incomplete: "danger" };
```


```markdown
# docs/architecture/blocks-inventory.md (replace lines 370-370)
surfaces/operator/check.py                                                       core:surface-api
surfaces/operator/config_backend.py                                               core:surface-api
```


- [ ] **Step 4: Regenerate the pinned contract documents**

Run: `python3 -m surfaces.operator.generate_spec`
Expected: no output; `git diff --stat surfaces/operator/openapi.json surfaces/operator/asyncapi.yaml` shows both changed (the new `ConfigGroup` schema and `config` property).

Run: `python3 -m surfaces.operator.generate_spec --check`
Expected: exit code 0, no output.

- [ ] **Step 5: Run the new tests and every operator test to see them pass**

Run: `python3 -m pytest -q tests/test_operator_config.py surfaces/operator_console/tests tests/test_operator_spec.py tests/test_operator_main.py tests/test_operator_models.py tests/test_operator_conformance.py tests/test_operator_app.py`
Expected: `79 passed`

- [ ] **Step 6: Commit**

```bash
git add surfaces/operator/models.py surfaces/operator/config_backend.py surfaces/operator/__main__.py surfaces/operator/openapi.json surfaces/operator/asyncapi.yaml surfaces/operator_console/index.html surfaces/operator_console/texts.js surfaces/operator_console/views.js surfaces/operator_console/tests/test_operator_console_empty.py surfaces/operator_console/tests/test_operator_console_config.py tests/test_operator_config.py docs/architecture/blocks-inventory.md
python3 docs/architecture/inventory_check.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "operator: Configuration panel, per group configured or missing names, never a value"
```

### Task B9: `compose.yaml`, the image, and the rules they keep

**Files:**
- Create: `compose.yaml`, `deploy/Dockerfile`, `deploy/requirements-runtime.txt`, `deploy/requirements-whisper.txt`, `deploy/requirements-tap.txt`, `.dockerignore`, `deploy/hermes/config.yaml`, `deploy/compose_check.py`
- Test: `tests/test_compose_file.py`

**Interfaces:**
- Consumes: every launcher (B4, B7), `.env.example` (B3).
- Produces: services `stt`, `consumer`, `stage`, `contract`, `operator` (default); `hermes` (profile `hermes`); `whisper-models` (profile `whisper`); `jitsi-web`, `jitsi-prosody`, `jitsi-jicofo`, `jitsi-jvb`, `meeting`, `tap` (profile `jitsi`); volumes `cothinker-data`, `stt-models`, `hermes-data`, `jitsi-*`. Local images `cothinker:local`, `cothinker-stt:<STT_ENGINE>`, `cothinker-tap:local`. `deploy.compose_check`: `PINNED`, `INTERPOLATION`, `FROM_LINE`, `load`, `interpolations(text)`, `unpinned_images(compose, dockerfiles)`, `pinned_refs(...)`, `published(compose)`, `environment_keys(compose)`, `env_reads(paths)`, `stack_code(repo)`, `env_example_names(text)`.
- The four `ghcr.io/jitsi/*:stable-11509-1` digests are **placeholders** (`sha256:` + 64 zeros): they could not be read from the planning environment (no route to ghcr.io). CI job `digests` (B10) fails on them and prints the real digest per tag; Task B12 replaces them. `python:3.11-slim` and `nousresearch/hermes-agent:v0.23.6` digests are the measured ones.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_compose_file.py (new)
"""compose.yaml, deploy/Dockerfile and .env.example keep their rules
(deploy/compose_check.py): images pinned by digest, the agent's API port
never published, and .env.example listing exactly the variables the stack
reads. Every rule also has a case that must fail."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from deploy import compose_check as cc
from shared.stack_config import BY_NAME

REPO = Path(__file__).resolve().parents[1]
COMPOSE_TEXT = (REPO / "compose.yaml").read_text(encoding="utf-8")
COMPOSE = yaml.safe_load(COMPOSE_TEXT)
DOCKERFILE = (REPO / "deploy" / "Dockerfile").read_text(encoding="utf-8")
ENV_EXAMPLE = cc.env_example_names((REPO / ".env.example").read_text(encoding="utf-8"))
HERMES_CONFIG = (REPO / "deploy" / "hermes" / "config.yaml").read_text(encoding="utf-8")
DIGEST = "sha256:" + "a" * 64

# Services that may publish a host port, and the address CoThinker's own
# services bind to. The jitsi web and media ports face participants.
MAY_PUBLISH = {"stage", "contract", "operator", "meeting", "jitsi-web", "jitsi-jvb"}
LOOPBACK_ONLY = {"stage", "contract", "operator", "meeting"}


# ------------------------------------------------------------------ pins
def test_every_pulled_image_and_base_image_is_pinned_by_digest():
    assert cc.unpinned_images(COMPOSE, [DOCKERFILE]) == []
    assert len(cc.pinned_refs(COMPOSE, [DOCKERFILE])) >= 6


@pytest.mark.parametrize("image", [
    "nousresearch/hermes-agent:v0.23.6",
    "nousresearch/hermes-agent@sha256:" + "a" * 64,
    "nousresearch/hermes-agent:v0.23.6@sha256:" + "a" * 63,
    "nousresearch/hermes-agent:v0.23.6@sha256:" + "A" * 64,
])
def test_an_image_line_without_a_full_digest_fails(image):
    compose = {"services": {"x": {"image": image}}}
    assert cc.unpinned_images(compose, []) == [f"service x: {image}"]


def test_a_from_line_without_a_digest_fails():
    assert cc.unpinned_images({}, ["FROM python:3.11-slim\n"]) == ["FROM python:3.11-slim"]
    assert cc.unpinned_images({}, [f"FROM python:3.11-slim@{DIGEST}\n"]) == []


def test_a_built_service_carries_a_local_tag_not_a_pull():
    compose = {"services": {"x": {"image": "cothinker:local", "build": {"context": "."}}}}
    assert cc.unpinned_images(compose, []) == []


# ----------------------------------------------------------------- ports
def test_the_hermes_api_port_is_never_published():
    hermes = COMPOSE["services"]["hermes"]
    assert "ports" not in hermes
    assert hermes["expose"] == ["8642"]


def test_only_the_listed_services_publish_ports_and_ours_on_loopback_only():
    ports = cc.published(COMPOSE)
    assert set(ports) <= MAY_PUBLISH, ports
    for name in LOOPBACK_ONLY:
        assert ports[name] and all(p.startswith("127.0.0.1:") for p in ports[name]), name


def test_publishing_the_hermes_port_fails_the_rule():
    mutated = yaml.safe_load(COMPOSE_TEXT)
    mutated["services"]["hermes"]["ports"] = ["8642:8642"]
    assert "hermes" in set(cc.published(mutated)) - MAY_PUBLISH


# -------------------------------------------------- .env.example completeness
def test_compose_reads_exactly_the_variables_of_env_example():
    names = set(cc.interpolations(COMPOSE_TEXT))
    assert len(names) >= 20 and {"STT_ENGINE", "LLM_BASE_URL", "API_SERVER_KEY"} <= names
    assert names == set(ENV_EXAMPLE)


def test_every_interpolation_has_the_registry_default_so_no_env_file_is_needed():
    for name, uses in cc.interpolations(COMPOSE_TEXT).items():
        for operator, default in uses:
            assert operator == ":-", f"${{{name}}} must read ${{{name}:-default}}"
            assert default == BY_NAME[name].default, name


def test_the_stack_code_reads_only_variables_compose_passes():
    reads = cc.env_reads(cc.stack_code(REPO))
    assert {"STT_ENGINE", "COTHINKER_AGENT", "STAGE_TOKEN", "OPERATOR_TOKEN"} <= reads
    assert reads <= cc.environment_keys(COMPOSE), reads - cc.environment_keys(COMPOSE)
    assert reads <= set(ENV_EXAMPLE), reads - set(ENV_EXAMPLE)


def test_the_hermes_config_template_reads_only_what_the_hermes_service_gets():
    names = set(cc.interpolations(HERMES_CONFIG))
    assert names == {"LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"}
    assert names <= set(COMPOSE["services"]["hermes"]["environment"])


def test_a_variable_missing_from_env_example_fails(tmp_path):
    names = set(cc.interpolations(COMPOSE_TEXT + "\n# ${NEW_SETTING:-x}\n"))
    assert names != set(ENV_EXAMPLE)
    assert names - set(ENV_EXAMPLE) == {"NEW_SETTING"}


def test_a_new_read_in_the_stack_code_is_found(tmp_path):
    (tmp_path / "deploy").mkdir()
    (tmp_path / "deploy" / "x.py").write_text(
        "import os\n"
        "a = os.environ.get('NEW_A')\n"
        "b = os.environ['NEW_B']\n"
        "c = os.getenv('NEW_C')\n"
        "def f(environ):\n"
        "    return helper(environ, 'NEW_D', 'x'), environ.get('NEW_E')\n")
    assert cc.env_reads(cc.stack_code(tmp_path)) == {"NEW_A", "NEW_B", "NEW_C", "NEW_D", "NEW_E"}


def test_a_variable_read_only_by_a_test_fake_or_a_ci_file_does_not_count(tmp_path):
    for rel in ("tests/fake_x.py", "deploy/ci/smoke_x.py"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("import os\nv = os.environ.get('FAKE_ONLY')\n")
    (tmp_path / "deploy" / "real.py").write_text("import os\nv = os.environ.get('REAL_ONE')\n")
    assert cc.env_reads(cc.stack_code(tmp_path)) == {"REAL_ONE"}
```


- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_compose_file.py`
Expected: `1 error` (ImportError: cannot import name 'compose_check' from 'deploy')

- [ ] **Step 3: Write the rule checker, the image and the stack**

```python
# deploy/compose_check.py (new)
"""The rules `compose.yaml` keeps, as functions over parsed files, so the
same checks run in pytest (`tests/test_compose_file.py`) and in CI
(`deploy/ci/digests.py`).

"The variables the stack reads" is defined mechanically:
  - every `${NAME...}` interpolated in compose.yaml (what compose reads
    from .env), and
  - every environment read in `deploy/*.py` -- the entry points every
    service starts through (`environ.get("NAME")`, `environ["NAME"]`,
    `os.getenv("NAME")`, or a helper called as `f(environ, "NAME", ...)`).
Test fakes (`tests/`) and CI-only files (`deploy/ci/`) are not the stack
and are never scanned. Containers see only what compose.yaml passes them.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import yaml

INTERPOLATION = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:?-)([^}]*))?\}")
PINNED = re.compile(r"^(?P<repo>[a-z0-9][a-z0-9._/-]*):(?P<tag>[A-Za-z0-9._-]+)"
                    r"@sha256:(?P<digest>[0-9a-f]{64})$")
FROM_LINE = re.compile(r"^FROM\s+(\S+)", re.MULTILINE)
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]+$")


def load(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def interpolations(text: str) -> dict[str, list[tuple[str, str | None]]]:
    """name -> [(operator, default)] for every `${...}` in `text`."""
    out: dict[str, list] = {}
    for m in INTERPOLATION.finditer(text):
        out.setdefault(m.group(1), []).append((m.group(2) or "", m.group(3)))
    return out


def unpinned_images(compose: dict, dockerfiles: list[str]) -> list[str]:
    """Every pulled image that is not `<repo>:<tag>@sha256:<64 hex>`: a
    service's `image:` when it has no `build:` (a built service's image is
    a local tag), and every Dockerfile `FROM`."""
    bad = []
    for name, svc in (compose.get("services") or {}).items():
        if "build" in svc:
            continue
        ref = str(svc.get("image", ""))
        if not PINNED.match(ref):
            bad.append(f"service {name}: {ref}")
    for text in dockerfiles:
        for ref in FROM_LINE.findall(text):
            if not PINNED.match(ref):
                bad.append(f"FROM {ref}")
    return bad


def pinned_refs(compose: dict, dockerfiles: list[str]) -> list[str]:
    refs = [str(s["image"]) for s in (compose.get("services") or {}).values()
            if "build" not in s and "image" in s]
    for text in dockerfiles:
        refs.extend(FROM_LINE.findall(text))
    return sorted(set(refs))


def published(compose: dict) -> dict[str, list[str]]:
    return {name: [str(p) for p in svc.get("ports") or []]
            for name, svc in (compose.get("services") or {}).items() if svc.get("ports")}


def environment_keys(compose: dict) -> set[str]:
    keys: set[str] = set()
    for svc in (compose.get("services") or {}).values():
        env = svc.get("environment") or {}
        if isinstance(env, list):
            keys.update(str(e).split("=", 1)[0] for e in env)
        else:
            keys.update(env)
    return keys


def _is_environ(node: ast.AST) -> bool:
    return ((isinstance(node, ast.Name) and node.id == "environ")
            or (isinstance(node, ast.Attribute) and node.attr == "environ"))


def _literal(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and ENV_NAME.match(node.value):
        return node.value
    return None


def env_reads(paths: list[Path]) -> set[str]:
    names: set[str] = set()
    for path in paths:
        tree = ast.parse(Path(path).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            found = None
            if isinstance(node, ast.Call):
                f = node.func
                if isinstance(f, ast.Attribute) and f.attr == "get" and _is_environ(f.value):
                    found = _literal(node.args[0] if node.args else None)
                elif isinstance(f, ast.Attribute) and f.attr == "getenv":
                    found = _literal(node.args[0] if node.args else None)
                elif len(node.args) >= 2 and _is_environ(node.args[0]):
                    found = _literal(node.args[1])
            elif isinstance(node, ast.Subscript) and _is_environ(node.value):
                found = _literal(node.slice)
            if found:
                names.add(found)
    return names


def stack_code(repo: Path) -> list[Path]:
    """The scanned code: `deploy/*.py`, never `deploy/ci/` or `tests/`."""
    return sorted((repo / "deploy").glob("*.py"))


def env_example_names(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        if line and not line.startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            out[name.strip()] = value
    return out
```


```dockerfile
# deploy/Dockerfile (new)
# The CoThinker image for compose.yaml: one Dockerfile for every CoThinker
# service. Build arguments, set by compose.yaml:
#   STT_ENGINE  replay (default) | speechmatics-eu | whisper-local: which
#               speech recognition packages the stt image carries
#               (deploy/stt_engine.py refuses an engine whose packages are absent)
#   TAP         1 = Chromium and the listen-only tap's packages (profile jitsi)
# The base image is pinned by digest; tests/test_compose_file.py refuses a
# FROM line without one.
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends git \
 && rm -rf /var/lib/apt/lists/*
COPY deploy/requirements-runtime.txt deploy/
RUN pip install -r deploy/requirements-runtime.txt

ARG STT_ENGINE=replay
ARG TAP=0
COPY deploy/requirements-whisper.txt deploy/requirements-tap.txt deploy/
COPY stt/requirements-vserver.txt stt/
RUN set -eu; \
    pkgs=""; \
    if [ "$STT_ENGINE" != "replay" ]; then pkgs="$pkgs libsamplerate0 libportaudio2"; fi; \
    if [ "$TAP" = "1" ]; then pkgs="$pkgs chromium"; fi; \
    if [ -n "$pkgs" ]; then \
      apt-get update; apt-get install -y --no-install-recommends $pkgs; rm -rf /var/lib/apt/lists/*; \
    fi; \
    if [ "$STT_ENGINE" != "replay" ]; then pip install --prefer-binary -r stt/requirements-vserver.txt; fi; \
    if [ "$STT_ENGINE" = "whisper-local" ]; then pip install -r deploy/requirements-whisper.txt; fi; \
    if [ "$TAP" = "1" ]; then pip install -r deploy/requirements-tap.txt; fi

COPY . .
RUN useradd --create-home --uid 10001 cothinker \
 && mkdir -p /data /models \
 && chown cothinker /data /models
USER cothinker
```


```text
# deploy/requirements-runtime.txt (new)
# What every CoThinker service of compose.yaml imports (the contract and
# operator apps, the stage, the consumer, the launchers). The browser-based
# checks of surfaces/contract/requirements.txt (playwright) are not needed
# at runtime.
fastapi>=0.110
uvicorn>=0.29
httpx>=0.27
pydantic
PyYAML
```


```text
# deploy/requirements-whisper.txt (new)
# STT_ENGINE=whisper-local: the stt image's local Whisper (CPU, int8).
faster-whisper==1.2.1
```


```text
# deploy/requirements-tap.txt (new)
# Profile jitsi: the listen-only tap (stt/fundusapps/bbb_tap) next to Chromium.
numpy
websocket-client
```


```text
# .dockerignore (new)
.git
.env
.env.*
!.env.example
**/__pycache__
**/*.pyc
**/.venv
**/.pytest_cache
```


```yaml
# deploy/hermes/config.yaml (new)
# Hermes agent configuration for the compose profile `hermes`, mounted
# read-only as /opt/data/config.yaml. Hermes expands the dollar-brace
# references below from the container's environment when it loads this
# file; compose.yaml passes the three values from .env. Any
# OpenAI-compatible endpoint works (provider "custom").
model:
  provider: custom
  base_url: ${LLM_BASE_URL}
  api_key: ${LLM_API_KEY}
  default: ${LLM_MODEL}
```


```yaml
# compose.yaml (new)
# CoThinker -- `docker compose up` runs the zero-key demo: an invented
# meeting replayed through the real pipeline onto the stage. No accounts,
# no keys. The start log prints the link to open.
#
# Optional parts, each one profile plus a few lines in .env
# (copy .env.example; docs/self-hosting.md walks through each):
#   --profile hermes    the Hermes agent with a language model of your choice
#   --profile whisper   download the local Whisper model before the stt service starts
#   --profile jitsi     a self-hosted video call, the meeting page and the listen-only tap
#
# Every image is pinned by digest (tests/test_compose_file.py, CI job `digests`).
# Every variable comes from .env and is listed in .env.example.

name: cothinker

x-cothinker: &cothinker
  image: cothinker:local
  build:
    context: .
    dockerfile: deploy/Dockerfile
  volumes:
    - cothinker-data:/data

x-stt-build: &stt-build
  context: .
  dockerfile: deploy/Dockerfile
  args:
    STT_ENGINE: ${STT_ENGINE:-replay}

services:
  stt:
    image: cothinker-stt:${STT_ENGINE:-replay}
    build: *stt-build
    command: ["python", "-m", "deploy.stt_engine"]
    environment:
      STT_ENGINE: ${STT_ENGINE:-replay}
      STT_LANGUAGE: ${STT_LANGUAGE:-en}
      SPEECHMATICS_API_KEY: ${SPEECHMATICS_API_KEY:-}
      WHISPER_MODEL: ${WHISPER_MODEL:-small}
      HF_HOME: /models
    volumes:
      - stt-models:/models
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5051/status', timeout=3)"]
      interval: 3s
      timeout: 5s
      retries: 40
    depends_on:
      whisper-models:
        condition: service_completed_successfully
        required: false

  consumer:
    <<: *cothinker
    command: ["python", "-m", "deploy.launch", "consumer"]
    environment:
      COTHINKER_AGENT: ${COTHINKER_AGENT:-fake}
      COTHINKER_AGENT_URL: ${COTHINKER_AGENT_URL:-http://hermes:8642}
      API_SERVER_KEY: ${API_SERVER_KEY:-}
    depends_on:
      stt:
        condition: service_healthy
      hermes:
        condition: service_healthy
        required: false

  stage:
    <<: *cothinker
    command: ["python", "-m", "deploy.launch", "stage"]
    environment:
      STAGE_TOKEN: ${STAGE_TOKEN:-}
      STAGE_PORT: ${STAGE_PORT:-8020}
    ports:
      - "127.0.0.1:${STAGE_PORT:-8020}:8020"

  contract:
    <<: *cothinker
    command: ["python", "-m", "deploy.launch", "contract"]
    environment:
      CONTRACT_PORT: ${CONTRACT_PORT:-8092}
    ports:
      - "127.0.0.1:${CONTRACT_PORT:-8092}:8092"

  operator:
    <<: *cothinker
    command: ["python", "-m", "deploy.launch", "operator"]
    # Every variable of .env, so the console can report per group whether it
    # is configured. The console shows states and variable names, never a value.
    environment:
      COTHINKER_AGENT: ${COTHINKER_AGENT:-fake}
      COTHINKER_AGENT_URL: ${COTHINKER_AGENT_URL:-http://hermes:8642}
      API_SERVER_KEY: ${API_SERVER_KEY:-}
      LLM_BASE_URL: ${LLM_BASE_URL:-}
      LLM_API_KEY: ${LLM_API_KEY:-}
      LLM_MODEL: ${LLM_MODEL:-}
      STT_ENGINE: ${STT_ENGINE:-replay}
      STT_LANGUAGE: ${STT_LANGUAGE:-en}
      SPEECHMATICS_API_KEY: ${SPEECHMATICS_API_KEY:-}
      WHISPER_MODEL: ${WHISPER_MODEL:-small}
      JITSI_PUBLIC_URL: ${JITSI_PUBLIC_URL:-https://meet.example.org}
      JITSI_HTTP_PORT: ${JITSI_HTTP_PORT:-8000}
      JITSI_HTTPS_PORT: ${JITSI_HTTPS_PORT:-8443}
      JVB_ADVERTISE_IPS: ${JVB_ADVERTISE_IPS:-}
      JITSI_JWT_SECRET: ${JITSI_JWT_SECRET:-}
      JICOFO_AUTH_PASSWORD: ${JICOFO_AUTH_PASSWORD:-}
      JVB_AUTH_PASSWORD: ${JVB_AUTH_PASSWORD:-}
      MEETING_ROOM: ${MEETING_ROOM:-demo-room}
      MEETING_TOKEN: ${MEETING_TOKEN:-}
      STAGE_TOKEN: ${STAGE_TOKEN:-}
      OPERATOR_TOKEN: ${OPERATOR_TOKEN:-}
      STAGE_PORT: ${STAGE_PORT:-8020}
      CONTRACT_PORT: ${CONTRACT_PORT:-8092}
      OPERATOR_PORT: ${OPERATOR_PORT:-8093}
      MEETING_PORT: ${MEETING_PORT:-8094}
    ports:
      - "127.0.0.1:${OPERATOR_PORT:-8093}:8093"

  # ---- profile hermes: the agent with a model of your choice (ADR 0005) ----
  # Its API port is reachable inside the compose network only; never add `ports:`.
  hermes:
    profiles: ["hermes"]
    image: nousresearch/hermes-agent:v0.23.6@sha256:0baca7f8fc79c3cac0b06d3537e8d2e98b5ee1283f2d7d73a763d42cabfa579b
    command: ["gateway", "run"]
    environment:
      API_SERVER_ENABLED: "true"
      API_SERVER_HOST: 0.0.0.0
      API_SERVER_PORT: "8642"
      API_SERVER_KEY: ${API_SERVER_KEY:-}
      LLM_BASE_URL: ${LLM_BASE_URL:-}
      LLM_API_KEY: ${LLM_API_KEY:-}
      LLM_MODEL: ${LLM_MODEL:-}
    volumes:
      - hermes-data:/opt/data
      - ./deploy/hermes/config.yaml:/opt/data/config.yaml:ro
    expose:
      - "8642"
    healthcheck:
      test: ["CMD", "python3", "-c", "import socket; socket.create_connection(('127.0.0.1', 8642), 3)"]
      interval: 5s
      timeout: 5s
      retries: 60

  # ---- profile whisper: fetch the local model once, before stt starts ----
  whisper-models:
    profiles: ["whisper"]
    image: cothinker-stt:${STT_ENGINE:-replay}
    build: *stt-build
    command: ["python", "-m", "deploy.stt_engine", "--prefetch"]
    environment:
      STT_ENGINE: ${STT_ENGINE:-replay}
      WHISPER_MODEL: ${WHISPER_MODEL:-small}
      HF_HOME: /models
    volumes:
      - stt-models:/models

  # ---- profile jitsi: self-hosted video call (images of jitsi/docker-jitsi-meet) ----
  jitsi-web:
    profiles: ["jitsi"]
    image: ghcr.io/jitsi/web:stable-11509-1@sha256:0000000000000000000000000000000000000000000000000000000000000000
    ports:
      - "${JITSI_HTTP_PORT:-8000}:8000"
      - "${JITSI_HTTPS_PORT:-8443}:8443"
    environment:
      PUBLIC_URL: ${JITSI_PUBLIC_URL:-https://meet.example.org}
      ENABLE_AUTH: "1"
      ENABLE_GUESTS: "0"
      TZ: UTC
    volumes:
      - jitsi-web:/config
    depends_on:
      - jitsi-jvb

  jitsi-prosody:
    profiles: ["jitsi"]
    image: ghcr.io/jitsi/prosody:stable-11509-1@sha256:0000000000000000000000000000000000000000000000000000000000000000
    expose:
      - "5222"
      - "5347"
      - "5280"
    environment:
      PUBLIC_URL: ${JITSI_PUBLIC_URL:-https://meet.example.org}
      ENABLE_AUTH: "1"
      ENABLE_GUESTS: "0"
      AUTH_TYPE: jwt
      JWT_APP_ID: cothinker
      JWT_APP_SECRET: ${JITSI_JWT_SECRET:-}
      JWT_ACCEPTED_ISSUERS: cothinker
      JWT_ACCEPTED_AUDIENCES: jitsi
      JICOFO_AUTH_PASSWORD: ${JICOFO_AUTH_PASSWORD:-}
      JVB_AUTH_PASSWORD: ${JVB_AUTH_PASSWORD:-}
      TZ: UTC
    volumes:
      - jitsi-prosody:/config
    networks:
      default:
        aliases:
          - xmpp.meet.jitsi

  jitsi-jicofo:
    profiles: ["jitsi"]
    image: ghcr.io/jitsi/jicofo:stable-11509-1@sha256:0000000000000000000000000000000000000000000000000000000000000000
    environment:
      ENABLE_AUTH: "1"
      AUTH_TYPE: jwt
      JICOFO_AUTH_PASSWORD: ${JICOFO_AUTH_PASSWORD:-}
      TZ: UTC
    volumes:
      - jitsi-jicofo:/config
    depends_on:
      - jitsi-prosody

  jitsi-jvb:
    profiles: ["jitsi"]
    image: ghcr.io/jitsi/jvb:stable-11509-1@sha256:0000000000000000000000000000000000000000000000000000000000000000
    ports:
      - "10000:10000/udp"
    environment:
      JVB_ADVERTISE_IPS: ${JVB_ADVERTISE_IPS:-}
      JVB_AUTH_PASSWORD: ${JVB_AUTH_PASSWORD:-}
      TZ: UTC
    volumes:
      - jitsi-jvb:/config
    depends_on:
      - jitsi-prosody

  meeting:
    <<: *cothinker
    profiles: ["jitsi"]
    command: ["python", "-m", "deploy.launch", "meeting"]
    environment:
      JITSI_PUBLIC_URL: ${JITSI_PUBLIC_URL:-https://meet.example.org}
      JITSI_JWT_SECRET: ${JITSI_JWT_SECRET:-}
      MEETING_ROOM: ${MEETING_ROOM:-demo-room}
      MEETING_TOKEN: ${MEETING_TOKEN:-}
      MEETING_PORT: ${MEETING_PORT:-8094}
      STAGE_TOKEN: ${STAGE_TOKEN:-}
    ports:
      - "127.0.0.1:${MEETING_PORT:-8094}:8094"

  # The listen-only tap shares the stt service's network namespace: the
  # STT server takes PCM on loopback only (stt/fundusapps/stt_server/pcm_source.py).
  tap:
    profiles: ["jitsi"]
    image: cothinker-tap:local
    build:
      context: .
      dockerfile: deploy/Dockerfile
      args:
        TAP: "1"
    command: ["python", "-m", "deploy.launch", "tap"]
    network_mode: "service:stt"
    shm_size: "512m"
    environment:
      STT_ENGINE: ${STT_ENGINE:-replay}
      JITSI_PUBLIC_URL: ${JITSI_PUBLIC_URL:-https://meet.example.org}
      JITSI_JWT_SECRET: ${JITSI_JWT_SECRET:-}
      MEETING_ROOM: ${MEETING_ROOM:-demo-room}
    depends_on:
      stt:
        condition: service_healthy

volumes:
  cothinker-data:
  stt-models:
  hermes-data:
  jitsi-web:
  jitsi-prosody:
  jitsi-jicofo:
  jitsi-jvb:
```


- [ ] **Step 4: Run it to see it pass**

Run: `python3 -m pytest -q tests/test_compose_file.py tests/test_stack_config.py`
Expected: `36 passed`

- [ ] **Step 5: Commit**

```bash
git add compose.yaml deploy/Dockerfile deploy/requirements-runtime.txt deploy/requirements-whisper.txt deploy/requirements-tap.txt .dockerignore deploy/hermes/config.yaml deploy/compose_check.py tests/test_compose_file.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "compose: zero-key default stack plus hermes, whisper and jitsi profiles, images pinned by digest"
```

### Task B10: Compose-level acceptance in CI

**Files:**
- Create: `deploy/ci/__init__.py`, `deploy/ci/smoke.py`, `deploy/ci/digests.py`, `deploy/ci/compose.fake-llm.yml`, `.github/workflows/compose.yml`
- Test: `tests/test_deploy_ci.py`

**Interfaces:**
- Consumes: B7's stage banner, B5's `MARKER`, B9's `compose_check`.
- Produces: `python3 deploy/ci/smoke.py demo --stage URL --docs URL --started-at EPOCH --budget 120 [--token T] [--logs-command C]` and `… agent --stage URL --token T --fake-llm URL --budget 600` (exit 0 PASS / 1 FAIL, one line); `smoke.token_from_logs`, `stage_updated`, `agent_proposal`, `wait_for`, `AGENT_MARKER`; `python3 deploy/ci/digests.py` (`check(refs, resolve) -> list[str]`). No maintained tool because the checks read the stage's own poll endpoint and fingerprint rule; a curl/jq loop in YAML cannot be unit-tested. `docker buildx imagetools inspect` is the standard tool underneath `digests.py`.
- CI jobs and their exact assertions:
  - `demo` — no `.env` (`test ! -e .env`); time taken before `docker compose up -d`; `smoke.py demo --budget 120`: `/parts` `mark` changes after the first answer and carries a headline, mirror or decision within 120 s of that time (image build included); `/docs` 200 containing "swagger".
  - `agent-fake-llm` — `.env` with `COTHINKER_AGENT=api`, `LLM_BASE_URL=http://fake-llm:8000/v1`; `smoke.py agent`: `/parts` `mirror == "Proposal through the agent API"` and the fake counted ≥ 1 chat completion; `docker compose … port hermes 8642` prints nothing.
  - `digests` — `digests.py`: every `repo:tag@sha256:d` equals what the tag resolves to.
  - `profiles` — `docker compose config --quiet` with and without `--profile hermes --profile whisper --profile jitsi`; `docker compose --profile jitsi build meeting tap`.
  - `stt-engines` — the `speechmatics-eu` and `whisper-local` stt images build; `--check` without the key exits **2**; their packages import; `--check` with a dummy key exits 0; the speechmatics STT server started by `deploy.stt_engine` answers `/status` within 120 s.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_deploy_ci.py (new)
"""The CI checks of the compose stack (deploy/ci/smoke.py, deploy/ci/digests.py),
proved here against fakes; the real runs are the jobs of
.github/workflows/compose.yml."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import yaml

from deploy.ci import digests, smoke

REPO = Path(__file__).resolve().parents[1]
GOOD = "sha256:" + "b" * 64


def test_the_token_is_read_from_the_last_stage_banner():
    logs = ("stage-1  | CoThinker is running. Open the stage: http://localhost:8020/?t=old\n"
            "stage-1  | CoThinker is running. Open the stage: http://localhost:8020/?t=Ab-9_x\n")
    assert smoke.token_from_logs(logs) == "Ab-9_x"
    assert smoke.token_from_logs("nothing here") is None


def test_a_stage_update_needs_a_new_mark_and_content():
    first = {"mark": "a", "headline": ""}
    assert not smoke.stage_updated(None, {"mark": "b", "headline": "H"})
    assert not smoke.stage_updated(first, {"mark": "a", "headline": "H"})
    assert not smoke.stage_updated(first, {"mark": "b", "headline": "", "mirror": "", "decisions": []})
    assert smoke.stage_updated(first, {"mark": "b", "headline": "H"})


class _Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        self.t += 1.0
        return self.t


def _demo_args(**kw):
    base = dict(stage="http://s", docs="http://d/docs", started_at=1000.0, budget=120.0,
                token="", logs_command="docker compose logs --no-color stage")
    base.update(kw)
    return argparse.Namespace(**base)


def test_demo_passes_on_an_update_within_budget(capsys, monkeypatch):
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    marks = iter([{"mark": "a"}, {"mark": "a"}, {"mark": "b", "headline": "Reading weekend"}])
    code = smoke.run_demo(_demo_args(), clock=_Clock(),
                          logs=lambda cmd: "Open the stage: http://localhost:8020/?t=tok",
                          get_json=lambda url: next(marks),
                          get_text=lambda url: (200, "<title>Swagger UI</title>"))
    assert code == 0
    assert "PASS demo" in capsys.readouterr().out


def test_demo_fails_when_nothing_changes_before_the_budget(capsys, monkeypatch):
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    code = smoke.run_demo(_demo_args(token="tok", budget=5.0), clock=_Clock(),
                          get_json=lambda url: {"mark": "a", "headline": "H"},
                          get_text=lambda url: (200, "swagger"))
    assert code == 1
    assert "no stage update within 5s" in capsys.readouterr().out


def test_demo_fails_without_the_docs_page(capsys):
    marks = iter([{"mark": "a"}, {"mark": "b", "mirror": "M"}])
    code = smoke.run_demo(_demo_args(token="tok"), clock=_Clock(),
                          get_json=lambda url: next(marks),
                          get_text=lambda url: (404, "not found"))
    assert code == 1


def test_agent_needs_the_marker_on_stage_and_a_counted_completion(capsys, monkeypatch):
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    args = argparse.Namespace(stage="http://s", token="t", fake_llm="http://f", budget=10.0)

    def get(url):
        return {"chat_completions": 2} if url.endswith("/requests") else {"mirror": smoke.AGENT_MARKER}

    assert smoke.run_agent(args, clock=_Clock(), get_json=get) == 0

    def never_asked(url):
        return {"chat_completions": 0} if url.endswith("/requests") else {"mirror": smoke.AGENT_MARKER}

    assert smoke.run_agent(args, clock=_Clock(), get_json=never_asked) == 1


def test_the_smoke_check_looks_for_the_fake_models_marker():
    import sys
    sys.path.insert(0, str(REPO / "tests"))
    import fake_openai
    assert smoke.AGENT_MARKER == fake_openai.MARKER


def test_digests_pass_when_every_pin_matches_its_tag():
    assert digests.check([f"repo/x:1@{GOOD}"], lambda ref: GOOD) == []


def test_a_wrong_or_placeholder_digest_fails_with_the_real_one():
    placeholder = "sha256:" + "0" * 64
    [problem] = digests.check([f"ghcr.io/jitsi/web:stable-11509-1@{placeholder}"], lambda ref: GOOD)
    assert problem == (f"ghcr.io/jitsi/web:stable-11509-1: pinned {placeholder}, "
                       f"the tag resolves to {GOOD}")


def test_a_tag_that_cannot_be_inspected_fails():
    def broken(ref):
        raise subprocess.CalledProcessError(1, ["docker"])
    assert digests.check([f"repo/x:1@{GOOD}"], broken) == ["repo/x:1: cannot be inspected (CalledProcessError)"]


def test_digests_main_checks_every_pin_of_compose_and_dockerfile():
    seen = []
    digests.main(resolve=lambda ref: seen.append(ref) or GOOD)
    assert "python:3.11-slim" in seen and "nousresearch/hermes-agent:v0.23.6" in seen
    assert {"ghcr.io/jitsi/web:stable-11509-1", "ghcr.io/jitsi/jvb:stable-11509-1"} <= set(seen)


def test_the_workflow_runs_every_check_this_plan_relies_on():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "compose.yml").read_text(encoding="utf-8"))
    jobs = wf["jobs"]
    assert {"demo", "agent-fake-llm", "digests", "profiles", "stt-engines"} <= set(jobs)
    text = (REPO / ".github" / "workflows" / "compose.yml").read_text(encoding="utf-8")
    assert "deploy/ci/smoke.py demo" in text and "--budget 120" in text
    assert "deploy/ci/smoke.py agent" in text and "deploy/ci/compose.fake-llm.yml" in text
    assert "deploy/ci/digests.py" in text
    for job in jobs.values():
        for step in job["steps"]:
            uses = step.get("uses", "")
            assert not uses or "@" in uses and len(uses.split("@")[1].split()[0]) == 40, uses
```


- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_deploy_ci.py`
Expected: `1 error` (ModuleNotFoundError: No module named 'deploy.ci')

- [ ] **Step 3: Write the checks and the workflow**

```python
# deploy/ci/__init__.py (new)
"""CI-only checks of the running compose stack (.github/workflows/compose.yml).
Not part of the stack: never started by compose.yaml, never scanned for
the variables the stack reads."""
```


```python
# deploy/ci/smoke.py (new)
"""CI checks of the running compose stack, run on the CI runner, outside
the containers (.github/workflows/compose.yml). Stdlib only.

    python3 deploy/ci/smoke.py demo  --stage URL --docs URL --started-at EPOCH --budget 120
    python3 deploy/ci/smoke.py agent --stage URL --token T --fake-llm URL --budget 600

`demo`: the stage shows the invented meeting progressing -- its content
fingerprint (`/parts` `mark`) changes at least once after the first answer
and it carries a headline, a mirror line or a decision -- no later than
`--budget` seconds after `--started-at` (the moment `docker compose up`
began, image build included), and `--docs` answers 200 with the Swagger
page. Without `--token` the stage token is read from the stage's start
banner in `docker compose logs stage` (a clean checkout has no `.env`).

`agent`: the stage's mirror line is `AGENT_MARKER`, which only the fake
OpenAI-compatible server answers (tests/fake_openai.py) and the recorded
demo answers never contain, and that server counted at least one chat
completion -- so the proposal came through the Hermes agent.

No existing tool because: the check reads the stage's own poll endpoint
and its fingerprint rule; a curl/jq loop in YAML cannot be unit-tested.
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
import time
import urllib.request
from typing import Callable

AGENT_MARKER = "Proposal through the agent API"
BANNER = re.compile(r"Open the stage: \S+?\?t=(\S+)")
CONTENT_KEYS = ("headline", "mirror", "decisions")


def token_from_logs(text: str) -> str | None:
    found = BANNER.findall(text)
    return found[-1] if found else None


def stage_updated(first: dict | None, now: dict) -> bool:
    return (first is not None and now.get("mark") != first.get("mark")
            and any(now.get(k) for k in CONTENT_KEYS))


def agent_proposal(parts: dict) -> bool:
    return parts.get("mirror") == AGENT_MARKER


def _get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read())


def _get_text(url: str) -> tuple[int, str]:
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.status, r.read().decode("utf-8", "replace")


def wait_for(probe: Callable[[], object], deadline: float, *,
             clock: Callable[[], float] = time.time, every: float = 1.0):
    """Calls `probe()` until it returns something truthy or `deadline`
    (an epoch second) passes; exceptions count as "not yet"."""
    while clock() <= deadline:
        try:
            result = probe()
        except (OSError, ValueError):
            result = None
        if result:
            return result
        time.sleep(every)
    return None


def _logs(command: str) -> str:
    out = subprocess.run(shlex.split(command), capture_output=True, text=True, check=False)
    return out.stdout + out.stderr


def run_demo(a, *, clock=time.time, logs=_logs, get_json=_get_json, get_text=_get_text) -> int:
    deadline = a.started_at + a.budget
    token = a.token or wait_for(lambda: token_from_logs(logs(a.logs_command)), deadline, clock=clock)
    if not token:
        print(f"FAIL demo: no stage banner in `{a.logs_command}` within {a.budget:.0f}s")
        return 1
    parts_url = f"{a.stage.rstrip('/')}/parts?t={token}"
    first: dict = {}

    def probe():
        now = get_json(parts_url)
        if not first:
            first.update(now)
            return None
        return now if stage_updated(first, now) else None

    if not wait_for(probe, deadline, clock=clock):
        print(f"FAIL demo: no stage update within {a.budget:.0f}s of `docker compose up`")
        return 1
    elapsed = clock() - a.started_at
    status, body = get_text(a.docs)
    if status != 200 or "swagger" not in body.lower():
        print(f"FAIL demo: {a.docs} answered {status} without the Swagger page")
        return 1
    print(f"PASS demo: stage update {elapsed:.0f}s after `docker compose up` "
          f"(budget {a.budget:.0f}s); {a.docs} 200")
    return 0


def run_agent(a, *, clock=time.time, get_json=_get_json) -> int:
    deadline = clock() + a.budget
    parts_url = f"{a.stage.rstrip('/')}/parts?t={a.token}"
    if not wait_for(lambda: agent_proposal(get_json(parts_url)), deadline, clock=clock):
        print(f"FAIL agent: the stage never showed {AGENT_MARKER!r} within {a.budget:.0f}s")
        return 1
    count = get_json(f"{a.fake_llm.rstrip('/')}/requests").get("chat_completions", 0)
    if count < 1:
        print("FAIL agent: the fake OpenAI-compatible server was never asked")
        return 1
    print(f"PASS agent: stage proposal through the Hermes agent ({count} chat completions)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="deploy/ci/smoke.py")
    sub = ap.add_subparsers(dest="check", required=True)
    demo = sub.add_parser("demo")
    demo.add_argument("--stage", required=True)
    demo.add_argument("--docs", required=True)
    demo.add_argument("--started-at", type=float, required=True)
    demo.add_argument("--budget", type=float, default=120.0)
    demo.add_argument("--token", default="")
    demo.add_argument("--logs-command", default="docker compose logs --no-color stage")
    agent = sub.add_parser("agent")
    agent.add_argument("--stage", required=True)
    agent.add_argument("--token", required=True)
    agent.add_argument("--fake-llm", required=True)
    agent.add_argument("--budget", type=float, default=600.0)
    a = ap.parse_args(argv)
    return run_demo(a) if a.check == "demo" else run_agent(a)


if __name__ == "__main__":
    sys.exit(main())
```


```python
# deploy/ci/digests.py (new)
"""CI job `digests`: every pinned image is what its tag resolves to.

    python3 deploy/ci/digests.py

For every `<repo>:<tag>@sha256:<digest>` in compose.yaml and
deploy/Dockerfile (deploy/compose_check.py `pinned_refs`), asks the
registry what `<repo>:<tag>` resolves to (`docker buildx imagetools
inspect`) and fails when the pinned digest differs or the tag cannot be
inspected -- printing the digest the tag resolves to, so a wrong or
placeholder pin is replaced from the CI log, never pulled silently.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from deploy.compose_check import PINNED, load, pinned_refs  # noqa: E402


def inspect(ref: str) -> str:
    out = subprocess.run(
        ["docker", "buildx", "imagetools", "inspect", ref, "--format", "{{json .Manifest}}"],
        capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["digest"]


def check(refs: list[str], resolve: Callable[[str], str]) -> list[str]:
    problems = []
    for ref in refs:
        m = PINNED.match(ref)
        if m is None:
            problems.append(f"{ref}: not <repo>:<tag>@sha256:<digest>")
            continue
        tagged = f"{m['repo']}:{m['tag']}"
        try:
            actual = resolve(tagged)
        except (subprocess.CalledProcessError, KeyError, ValueError) as e:
            problems.append(f"{tagged}: cannot be inspected ({type(e).__name__})")
            continue
        if actual != f"sha256:{m['digest']}":
            problems.append(f"{tagged}: pinned sha256:{m['digest']}, the tag resolves to {actual}")
    return problems


def main(resolve: Callable[[str], str] = inspect) -> int:
    refs = pinned_refs(load(REPO / "compose.yaml"),
                       [(REPO / "deploy" / "Dockerfile").read_text(encoding="utf-8")])
    problems = check(refs, resolve)
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        print(f"PASS {len(refs)} pinned images match their tags")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
```


```yaml
# deploy/ci/compose.fake-llm.yml (new)
# CI only (job agent-fake-llm): a fake OpenAI-compatible server the hermes
# service talks to instead of a real model. Used as
#   docker compose -f compose.yaml -f deploy/ci/compose.fake-llm.yml --profile hermes up -d
services:
  fake-llm:
    image: cothinker:local
    build:
      context: .
      dockerfile: deploy/Dockerfile
    command: ["python", "tests/fake_openai.py", "--host", "0.0.0.0", "--port", "8000"]
    ports:
      - "127.0.0.1:8999:8000"
  hermes:
    depends_on:
      - fake-llm
```


```yaml
# .github/workflows/compose.yml (new)
name: compose
# The Docker Compose stack, run for real: what the Python tests cannot
# prove without a Docker engine (docs/self-hosting.md).
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  # A clean checkout, no .env: `docker compose up` must show the invented
  # meeting progressing on the stage within 2 minutes (image build
  # included), with /docs reachable.
  demo:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - name: docker compose up, zero-key
        run: |
          test ! -e .env
          date +%s > "$RUNNER_TEMP/started_at"
          docker compose up -d
      - name: stage update within 2 minutes, /docs reachable
        run: >-
          python3 deploy/ci/smoke.py demo
          --stage http://127.0.0.1:8020 --docs http://127.0.0.1:8092/docs
          --started-at "$(cat "$RUNNER_TEMP/started_at")" --budget 120
      - name: compose logs
        if: always()
        run: docker compose logs --no-color
      - run: docker compose down -v
        if: always()

  # The agent path with a fake OpenAI-compatible server (no real key): the
  # stock Hermes image, configured from LLM_*, must put a stage proposal on
  # the stage through gateway/api_worker.py.
  agent-fake-llm:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - name: .env for the agent path
        env:
          CI_AGENT_KEY: ci-only-not-a-secret-0123  # pragma: allowlist secret
          CI_LLM_KEY: ci-not-a-real-key  # pragma: allowlist secret
        run: |
          printf '%s\n' \
            COTHINKER_AGENT=api \
            "API_SERVER_KEY=$CI_AGENT_KEY" \
            LLM_BASE_URL=http://fake-llm:8000/v1 \
            "LLM_API_KEY=$CI_LLM_KEY" \
            LLM_MODEL=fake-model \
            STAGE_TOKEN=ci-stage-token > .env
      - name: docker compose up with the hermes profile and the fake model
        run: docker compose -f compose.yaml -f deploy/ci/compose.fake-llm.yml --profile hermes up -d
      - name: a stage proposal through the agent
        run: >-
          python3 deploy/ci/smoke.py agent
          --stage http://127.0.0.1:8020 --token ci-stage-token
          --fake-llm http://127.0.0.1:8999 --budget 600
      - name: the agent API port is not published on the host
        run: |
          test -z "$(docker compose -f compose.yaml -f deploy/ci/compose.fake-llm.yml --profile hermes port hermes 8642 2>/dev/null)"
      - name: compose logs
        if: always()
        run: docker compose -f compose.yaml -f deploy/ci/compose.fake-llm.yml --profile hermes logs --no-color
      - run: docker compose -f compose.yaml -f deploy/ci/compose.fake-llm.yml --profile hermes down -v
        if: always()

  # Every pinned image digest is what its tag resolves to; a wrong or
  # placeholder digest is a red run that prints the right one.
  digests:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - uses: actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b # v5.3.0
        with:
          python-version: "3.11"
      - run: pip install pyyaml
      - run: python3 deploy/ci/digests.py

  # Every profile is a valid compose configuration, and the jitsi profile's
  # own images (meeting page, listen-only tap) build.
  profiles:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - run: docker compose config --quiet
      - run: docker compose --profile hermes --profile whisper --profile jitsi config --quiet
      - run: docker compose --profile jitsi build meeting tap

  # The stt image per engine: the packages are there, a missing key is
  # refused (exit 2, no fallback), and the STT server starts under the
  # launcher and answers /status.
  stt-engines:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - name: build the speechmatics-eu and whisper-local stt images
        run: |
          STT_ENGINE=speechmatics-eu docker compose build stt
          STT_ENGINE=whisper-local docker compose build stt
      - name: speechmatics-eu without its key is refused, never replaced
        run: |
          set +e
          docker run --rm -e STT_ENGINE=speechmatics-eu cothinker-stt:speechmatics-eu python -m deploy.stt_engine --check
          test $? -eq 2
      - name: the STT server packages import
        run: |
          docker run --rm cothinker-stt:speechmatics-eu python -c "import flask, numpy, samplerate, vosk, websockets"
          docker run --rm cothinker-stt:whisper-local python -c "import faster_whisper"
      - name: the engines are configured with their variables
        env:
          CI_DUMMY_KEY: ci-dummy  # pragma: allowlist secret
        run: |
          docker run --rm -e STT_ENGINE=speechmatics-eu -e "SPEECHMATICS_API_KEY=$CI_DUMMY_KEY" cothinker-stt:speechmatics-eu python -m deploy.stt_engine --check
          docker run --rm -e STT_ENGINE=whisper-local cothinker-stt:whisper-local python -m deploy.stt_engine --check
      - name: the speechmatics-eu STT server starts and answers /status
        env:
          CI_DUMMY_KEY: ci-dummy  # pragma: allowlist secret
        run: |
          docker run -d --name stt-sm -e STT_ENGINE=speechmatics-eu -e "SPEECHMATICS_API_KEY=$CI_DUMMY_KEY" cothinker-stt:speechmatics-eu python -m deploy.stt_engine
          for i in $(seq 1 60); do
            if docker exec stt-sm python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5051/status', timeout=3)"; then exit 0; fi
            sleep 2
          done
          docker logs stt-sm
          exit 1
```


- [ ] **Step 4: Run it to see it pass**

Run: `python3 -m pytest -q tests/test_deploy_ci.py tests/test_compose_file.py`
Expected: `29 passed`

- [ ] **Step 5: Commit**

```bash
git add deploy/ci/__init__.py deploy/ci/smoke.py deploy/ci/digests.py deploy/ci/compose.fake-llm.yml .github/workflows/compose.yml tests/test_deploy_ci.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "ci: run the compose stack (zero-key demo, fake-LLM agent path, digests, profiles, stt engines)"
```

### Task B11: Quickstart and `docs/self-hosting.md`

**Files:**
- Modify: `README.md` (Quickstart leads with `docker compose up`; "Where to go next" row; repo map line)
- Create: `docs/self-hosting.md`
- Test: `tests/test_self_hosting_doc.py`

**Interfaces:** Consumes `deploy.stt_engine.ENGINES` (B4) and `compose.yaml` profiles (B9). Every engine needs a `### STT engine: <name>` section with a `Data protection: …` line (ADR 0028).

- [ ] **Step 1: Write the failing test**

````python
# tests/test_self_hosting_doc.py (new)
"""docs/self-hosting.md and the README Quickstart stay in step with the
stack: the zero-key demo comes first, every profile is documented, and
every STT engine has its own section with a data-protection note (ADR 0028)."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from deploy.stt_engine import ENGINES

REPO = Path(__file__).resolve().parents[1]
DOC = (REPO / "docs" / "self-hosting.md").read_text(encoding="utf-8")
README = (REPO / "README.md").read_text(encoding="utf-8")


def _sections(text: str, level: str) -> dict[str, str]:
    parts = re.split(rf"^{level} (.+)$", text, flags=re.M)
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def test_the_quickstart_leads_with_docker_compose_up():
    quickstart = _sections(README, "##")["Quickstart"]
    first_block = re.search(r"```bash\n(.*?)```", quickstart, re.S).group(1)
    assert first_block.strip().splitlines()[-1] == "docker compose up"
    assert "docs/self-hosting.md" in quickstart


def undocumented_engines(doc: str, names) -> list[str]:
    sections = _sections(doc, "###")
    return [n for n in names
            if not re.search(r"^Data protection: \S", sections.get(f"STT engine: {n}", ""), re.M)]


def test_every_stt_engine_has_a_section_with_a_data_protection_note():
    assert len(ENGINES) == 3
    assert undocumented_engines(DOC, ENGINES) == []


def test_an_engine_without_a_section_or_without_its_note_fails():
    assert undocumented_engines(DOC, [*ENGINES, "example-engine"]) == ["example-engine"]
    stripped = DOC.replace("Data protection: the audio stays on this machine", "The audio stays")
    assert undocumented_engines(stripped, ENGINES) == ["whisper-local"]


def test_every_profile_of_compose_is_documented():
    compose = yaml.safe_load((REPO / "compose.yaml").read_text(encoding="utf-8"))
    profiles = {p for svc in compose["services"].values() for p in svc.get("profiles", [])}
    assert profiles == {"hermes", "whisper", "jitsi"}
    for profile in profiles:
        assert f"--profile {profile} up" in DOC, profile


def test_the_doc_names_what_is_not_automated_and_what_is_out_of_scope():
    for needle in ("DNS", "TLS", "UDP port 10000", "no key entry in the operator"):
        assert needle in DOC, needle
````


- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q tests/test_self_hosting_doc.py`
Expected: `1 error` (FileNotFoundError: [Errno 2] No such file or directory: 'docs/self-hosting.md')

- [ ] **Step 3: Write the docs**

````markdown
# docs/self-hosting.md (new)
# Self-hosting CoThinker with Docker Compose

`docker compose up` runs the zero-key demo (README, Quickstart). This page
adds the optional parts one at a time. Everything is configured in one file:

```bash
cp .env.example .env      # .env is gitignored; never commit it
```

`.env.example` lists every variable the stack reads, grouped (agent and
language model, speech-to-text, video call, access tokens, ports), each
with a comment and a safe default. Compose reads only `.env`. The
operator console's **Configuration** panel shows per group whether it is
configured, and which variable names are still missing. It never shows a
value.

| Service | What it is | Port on this machine |
|---|---|---|
| `stt` | the speech-to-text API, engine chosen by `STT_ENGINE` | none |
| `consumer` | minutes and stage proposals from the transcript | none |
| `stage` | the stage | `127.0.0.1:8020` (`STAGE_PORT`) |
| `contract` | the surface contract API, `/docs` | `127.0.0.1:8092` (`CONTRACT_PORT`) |
| `operator` | the operator console, `/console/` | `127.0.0.1:8093` (`OPERATOR_PORT`) |

Links with their tokens are printed in the start log (`docker compose logs
stage operator`). Leave `STAGE_TOKEN` and `OPERATOR_TOKEN` empty and every
start gets fresh ones; set them to keep links stable.

## A language model of your choice (profile `hermes`)

The agent is the Hermes agent's API server (ADR 0005), from the official
image, configured from three variables. Any OpenAI-compatible endpoint
works: a hosted provider, or a local Ollama, vLLM or llama.cpp server.

```bash
# .env
COTHINKER_AGENT=api
API_SERVER_KEY=<output of: openssl rand -hex 16>
LLM_BASE_URL=https://api.example.org/v1      # or http://host.docker.internal:11434/v1 for a local Ollama
LLM_API_KEY=<the provider's key; empty for a local server without one>
LLM_MODEL=<model name as the endpoint knows it>
```

```bash
docker compose --profile hermes up
```

- The Hermes API port (8642) is reachable inside the compose network only;
  it is never published on the host.
- `deploy/hermes/config.yaml` is mounted into the container; Hermes fills
  in the three `LLM_*` values from the environment when it loads it.
- Without `--profile hermes`, `COTHINKER_AGENT=api` has no agent to reach;
  the consumer logs every failed turn. `COTHINKER_AGENT=fake` (the
  default) needs no model.

The first start pulls the Hermes image (about 1.1 GB).

## Speech-to-text of your choice

`STT_ENGINE` picks the one engine behind the speech-to-text API (ADR 0028).
A wrong name, a missing key or an image built for another engine stops the
`stt` service with a message naming what is missing. **No other engine is
ever tried in its place.** The `stt` image is built per engine; changing
`STT_ENGINE` builds the matching image on the next `docker compose up`.

Real engines need audio. In this stack audio comes from the listen-only
tap in the video call (profile `jitsi`); a separate recording machine can
also feed the STT server's audio input (`docs/stt.md`).

### STT engine: replay

The default. An invented meeting (`deploy/demo/meeting.jsonl`) is played
as transcript lines at its own pace. No key, no audio.

Data protection: no audio is processed and nothing leaves the machine;
the meeting is invented.

### STT engine: speechmatics-eu

Speechmatics realtime, EU endpoint, with speaker diarization.

```bash
# .env
STT_ENGINE=speechmatics-eu
SPEECHMATICS_API_KEY=<your key>
STT_LANGUAGE=de
```

Data protection: the meeting's audio is sent to Speechmatics' EU endpoint
for transcription. You need a data-processing agreement with Speechmatics
and the participants' consent; check the provider's retention settings
for your account.

### STT engine: whisper-local

Whisper on this machine, on the CPU (faster-whisper, int8).

```bash
# .env
STT_ENGINE=whisper-local
WHISPER_MODEL=small        # larger models are slower and more accurate
STT_LANGUAGE=de
```

```bash
docker compose --profile whisper up
```

The `whisper` profile downloads the model once into the `stt-models`
volume before the `stt` service starts, and the start log shows it. Without
the profile, the model is downloaded on the first start of `stt` instead.

Data protection: the audio stays on this machine. Only the model is
downloaded, once, from Hugging Face.

### Adding an engine

An engine is anything that serves the speech-to-text API (`GET /events`,
`GET /status`; `tests/contract/stt/` is the contract). Register it in
`deploy/stt_engine.py` with the variables it needs, list them in
`shared/stack_config.py`, and add a section here with its data-protection
note. `tests/test_self_hosting_doc.py` fails until that section exists.

## A self-hosted video call (profile `jitsi`)

The official Jitsi images (`ghcr.io/jitsi/*`, pinned), the meeting page
(`/meeting/`, call only) and the listen-only tap ("Robo"), which feeds every
participant's audio to the STT engine.

```bash
# .env
JITSI_PUBLIC_URL=https://meet.example.org
JVB_ADVERTISE_IPS=203.0.113.10
JITSI_JWT_SECRET=<openssl rand -hex 32>
JICOFO_AUTH_PASSWORD=<openssl rand -hex 16>
JVB_AUTH_PASSWORD=<openssl rand -hex 16>
MEETING_TOKEN=<openssl rand -hex 8>
MEETING_ROOM=demo-room
STT_ENGINE=speechmatics-eu          # or whisper-local; replay does not transcribe a call
```

```bash
docker compose --profile jitsi up
```

What this does **not** set up for you, because it depends on your server:

1. **DNS:** a name for `JITSI_PUBLIC_URL` pointing to this machine.
2. **TLS:** a certificate for that name and a front proxy that terminates
   HTTPS and forwards to the Jitsi web port (`JITSI_HTTPS_PORT`), the
   meeting page (`MEETING_PORT`) and, if participants should see it, the
   stage (`STAGE_PORT`). ADR 0020 describes the paths of a deployment
   (`/meeting/`, `/stage/`, `/api/`).
3. **UDP port 10000** open in the firewall for the media bridge, and
   `JVB_ADVERTISE_IPS` set to the address participants reach.

The tap joins through `JITSI_PUBLIC_URL` from inside the stack, so that
name must resolve and its certificate must be valid from this machine too.

Data protection: the call runs on your server. What happens to the call's
audio is decided by `STT_ENGINE` above.

## Out of scope

Keys are entered in `.env` only; there is no key entry in the operator
console.
````


```markdown
# README.md (replace lines 111-111)
tools/       repo maintenance tooling (inventory classifier, publish checks)
deploy/      the Docker Compose stack's entry points (compose.yaml, .env.example)
```

```markdown
# README.md (replace lines 93-93)
|---|---|
| run CoThinker with your own model, speech-to-text engine or video call | [`docs/self-hosting.md`](docs/self-hosting.md) |
```

````markdown
# README.md (replace lines 63-63)
With only Docker installed:

```bash
git clone https://github.com/birkschmithuesen/cothinker.git
cd cothinker
docker compose up
```

No accounts, no keys. The first start builds one image; then an invented
meeting is replayed through the real pipeline (speech-to-text API,
minutes, stage) with recorded agent answers. The start log prints the
link to open, for example
`CoThinker is running. Open the stage: http://localhost:8020/?t=...`.
The surface contract API is at <http://localhost:8092/docs>, and the
operator console's link is in the log as well. Everything listens on
`127.0.0.1` only. `docker compose down -v` stops it and removes the demo
data.

A language model of your choice, a speech-to-text engine of your choice
and a self-hosted video call are each one optional profile plus a few
lines in `.env` (copy `.env.example`). See
[`docs/self-hosting.md`](docs/self-hosting.md).

### Without Docker

Run the instance loader's format check against
````


- [ ] **Step 4: Run it, then the whole suite and the publish check**

Run: `python3 -m pytest -q tests/test_self_hosting_doc.py`
Expected: `5 passed`

Run: `python3 -m pytest -q`
Expected: no failure in a normal clone of the public repo. Measured in the trial run's scratch clone on 2cebae01 (nested inside another repository): `2 failed, 5595 passed, 118 skipped, 47 xfailed` — the 2 are the known-red `tests/test_acceptance_seg_run.py` cases of Global Constraints, red at the base in the same kind of clone too

- [ ] **Step 5: Commit**

```bash
git add README.md docs/self-hosting.md tests/test_self_hosting_doc.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "docs: Quickstart leads with docker compose up; self-hosting guide for the profiles"
```

- [ ] **Step 6: Identity and publish check over every commit of Part B**

Run: `git log origin/main..HEAD --format="%an <%ae> | %cn <%ce>"`
Expected: 11 identical lines, `Robo <8000653+birkschmithuesen@users.noreply.github.com> | Robo <8000653+birkschmithuesen@users.noreply.github.com>`.

Run: `python3 tools/publish_check.py --repo .`
Expected: last line `CLEAN: 0 hits, <n> lists` (`<n>` = the lists your environment loads; in CI the workflow `publish-check` adds the HMAC list).

### Task B12: Push, CI, and the Jitsi digests (the push lane)

Docker cannot run in the planning environment; the compose-level proof is CI.

- [ ] **Step 1: Rebase and hand over**

```bash
git fetch origin
git rebase origin/main
python3 -m pytest -q
python3 tools/publish_check.py --repo .
```

Expected: the suite line of Task B11 (counts may grow by tests other PRs merged), `CLEAN`. Then push the branch `267-zero-key-docker-demo-with-optional-jitsi`.

- [ ] **Step 2: Push, open the draft PR, and watch**

The implementer pushes the branch and opens a **draft** PR "Zero-key Docker demo with optional Jitsi, LLM and STT of choice". The body states what changed and why in plain words, names ADR 0028 (Part A's PR) as the decision it implements, and ends with `Closes #267`. Then it runs `gh run watch` on the `compose` workflow run.

- [ ] **Step 3: Expected first result — `digests` red with the four Jitsi digests**

`digests` prints, per Jitsi image, `FAIL ghcr.io/jitsi/<img>:stable-11509-1: pinned sha256:000…000, the tag resolves to sha256:<real>`. The implementer takes the run id and the downloaded logs and replaces each placeholder in `compose.yaml` with the printed `sha256:<real>` (four lines, `jitsi-web`, `jitsi-prosody`, `jitsi-jicofo`, `jitsi-jvb`), then:

```bash
python3 -m pytest -q tests/test_compose_file.py
git add compose.yaml
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "compose: pin the jitsi images by the digests their stable-11509-1 tags resolve to"
```

and pushes the branch again. The same procedure applies if `python:3.11-slim` or `nousresearch/hermes-agent:v0.23.6` report a different digest: take the printed one.

- [ ] **Step 4: Any other red job**

The implementer takes the run id and the logs and fixes the cause, adding a pytest case first wherever the cause is Python-level, never by loosening an assertion. Expected risk points, in order of likelihood:

- `agent-fake-llm`: the Hermes assumptions. If the read-only `config.yaml` mount is refused because Hermes writes its config, replace the mount by an entrypoint-free copy: mount the template at `/opt/cothinker/config.yaml:ro`, and add a one-shot `hermes-config` service from the same Hermes image (`entrypoint: ["sh", "-c", "cp /opt/cothinker/config.yaml /opt/data/config.yaml"]`, volume `hermes-data:/opt/data`) that `hermes` depends on with `service_completed_successfully`. If `python3` is missing in the image, use a `CMD-SHELL` healthcheck with `bash -c '</dev/tcp/127.0.0.1/8642'`.
- `demo` over budget: read the step timings. The build is part of the budget by the issue's definition. Trim the build (layer order, packages); never raise `--budget`.
- `stt-engines`: if `samplerate` fails to import, pin `samplerate==0.1.0` in a new `deploy/requirements-stt.txt` installed before `stt/requirements-vserver.txt`, and keep `libsamplerate0`.

- [ ] **Step 5: Green, rebased, ready**

All jobs green (`tests`, `publish-check`, `dco`, `adr-immutable`, `compose`): rebase onto the newest `origin/main`, re-run Step 1, mark the PR ready. **The merge waits for the maintainer's explicit go and for Part A** (rule 4).

---

## Rule-by-rule tests

| Rule | Failing case that proves it (file::test) |
|---|---|
| Unknown `STT_ENGINE` refuses, exit 2, nothing started | `tests/test_deploy_stt_engine.py::test_an_unknown_engine_refuses_and_starts_nothing` |
| Configured cloud engine without its key refuses, no fallback | `tests/test_deploy_stt_engine.py::test_a_cloud_engine_without_its_key_refuses_and_never_falls_back`; CI `stt-engines` (`--check` exits 2 in the real image) |
| Image without the engine's packages refuses | `tests/test_deploy_stt_engine.py::test_an_image_built_for_another_engine_refuses_with_the_rebuild_command` |
| `.env.example` missing a variable fails | `tests/test_compose_file.py::test_a_variable_missing_from_env_example_fails`, `::test_compose_reads_exactly_the_variables_of_env_example`, `tests/test_stack_config.py::test_a_stale_env_example_is_reported` |
| A variable read only by a test fake or a CI file does not count | `tests/test_compose_file.py::test_a_variable_read_only_by_a_test_fake_or_a_ci_file_does_not_count` |
| A new read in the stack code is found | `tests/test_compose_file.py::test_a_new_read_in_the_stack_code_is_found` |
| The console never prints a sentinel secret | `tests/test_operator_config.py::test_the_running_process_never_prints_or_pushes_a_value`, `::test_status_reports_every_group_and_no_value`, `surfaces/operator_console/tests/test_operator_console_config.py::test_the_panel_shows_every_group_and_never_a_value`, `tests/test_stack_config.py::test_the_report_never_carries_a_value` |
| No launcher message carries a secret value | `tests/test_deploy_stt_engine.py::test_no_message_ever_carries_a_secret_value`, `tests/test_deploy_launch.py::test_main_refuses_with_exit_2_and_starts_nothing` |
| An image line without `@sha256:` fails | `tests/test_compose_file.py::test_an_image_line_without_a_full_digest_fails` (4 shapes), `::test_a_from_line_without_a_digest_fails` |
| The Hermes API port is not published | `tests/test_compose_file.py::test_the_hermes_api_port_is_never_published`, `::test_publishing_the_hermes_port_fails_the_rule`; CI `agent-fake-llm` (`docker compose port hermes 8642` empty) |
| CoThinker's ports bind loopback only | `tests/test_compose_file.py::test_only_the_listed_services_publish_ports_and_ours_on_loopback_only` |
| Each engine has a data-protection note | `tests/test_self_hosting_doc.py::test_an_engine_without_a_section_or_without_its_note_fails` |
| The tap's join URL never appears on a command line | `tests/test_deploy_jitsi.py::test_the_tap_joins_as_robo_with_the_url_in_the_environment_only` |
| `COTHINKER_AGENT=api` without a key ≥ 8 chars refuses | `tests/test_deploy_launch.py::test_a_bad_agent_choice_refuses` |

## MUTANTS

Each mutant replaces exactly one occurrence of the old string in the file; the named tests must fail (killed). Run with the trial run's mutant runner or by hand (`edit → python3 -m pytest -q <tests> → git checkout -- <file>`).

Old and New are exact strings; `⏎` is a newline, leading spaces count, *(empty)* deletes the old string.

| # | Rule | File | Old | New | Killed by | Result |
|---|---|---|---|---|---|---|
| M1 | unknown STT_ENGINE refuses | `deploy/stt_engine.py` | `    engine = ENGINES.get(name)⏎` | `    engine = ENGINES.get(name) or ENGINES["replay"]⏎` | `tests/test_deploy_stt_engine.py` | killed |
| M2 | cloud engine without key refuses | `deploy/stt_engine.py` | `    missing = [v for v in engine.required if not (environ.get(v) or "").strip()]⏎` | `    missing = []⏎` | `tests/test_deploy_stt_engine.py` | killed |
| M3 | a refusal never falls back to another engine | `deploy/stt_engine.py` | `        print(f"stt: {e}", file=sys.stderr, flush=True)⏎        return 2⏎` | `        print(f"stt: {e}", file=sys.stderr, flush=True)⏎        engine = ENGINES["replay"]⏎` | `tests/test_deploy_stt_engine.py` | killed |
| M4 | image without the engine's packages refuses | `deploy/stt_engine.py` | `    absent = [m for m in engine.needs_modules if not has_module(m)]⏎` | `    absent = []⏎` | `tests/test_deploy_stt_engine.py` | killed |
| M5 | registry and engine requirements agree | `shared/stack_config.py` | `    "speechmatics-eu": ("SPEECHMATICS_API_KEY",),⏎` | `    "speechmatics-eu": (),⏎` | `tests/test_deploy_stt_engine.py tests/test_stack_config.py` | killed |
| M6 | .env.example missing one variable fails | `.env.example` | `WHISPER_MODEL=small⏎` | *(empty)* | `tests/test_stack_config.py tests/test_compose_file.py` | killed |
| M7 | compose default must equal the registry default | `compose.yaml` | `"127.0.0.1:${CONTRACT_PORT:-8092}:8092"` | `"127.0.0.1:${CONTRACT_PORT:-8093}:8092"` | `tests/test_compose_file.py` | killed |
| M8 | a compose variable without :- default fails | `compose.yaml` | `      STAGE_TOKEN: ${STAGE_TOKEN:-}⏎      STAGE_PORT` | `      STAGE_TOKEN: ${STAGE_TOKEN}⏎      STAGE_PORT` | `tests/test_compose_file.py` | killed |
| M9 | a test fake or CI file does not count (scan scope) | `deploy/compose_check.py` | `    return sorted((repo / "deploy").glob("*.py"))⏎` | `    return sorted((repo / "deploy").rglob("*.py"))⏎` | `tests/test_compose_file.py` | killed |
| M10 | env read shape: environ.get | `deploy/compose_check.py` | `f.attr == "get" and _is_environ(f.value)` | `f.attr == "getitem" and _is_environ(f.value)` | `tests/test_compose_file.py` | killed |
| M11 | env read shape: helper(environ, NAME) | `deploy/compose_check.py` | `                elif len(node.args) >= 2 and _is_environ(node.args[0]):⏎` | `                elif False:⏎` | `tests/test_compose_file.py` | killed |
| M12 | env name shape | `deploy/compose_check.py` | `ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]+$")` | `ENV_NAME = re.compile(r"^[A-Z]+$")` | `tests/test_compose_file.py` | killed |
| M13 | interpolation regex shape | `deploy/compose_check.py` | `(?:(:?-)([^}]*))?\}` | `(?:(:?-)([^}]+))?\}` | `tests/test_compose_file.py` | killed |
| M14 | image line without a digest fails | `compose.yaml` | `nousresearch/hermes-agent:v0.23.6@sha256:0baca7f8fc79c3cac0b06d3537e8d2e98b5ee1283f2d7d73a763d42cabfa579b` | `nousresearch/hermes-agent:v0.23.6` | `tests/test_compose_file.py` | killed |
| M15 | FROM line without a digest fails | `deploy/Dockerfile` | `FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34` | `FROM python:3.11-slim` | `tests/test_compose_file.py` | killed |
| M16 | pin regex shape: digest length | `deploy/compose_check.py` | `@sha256:(?P<digest>[0-9a-f]{64})$` | `@sha256:(?P<digest>[0-9a-f]+)$` | `tests/test_compose_file.py` | killed |
| M17 | pin regex shape: lower-case hex | `deploy/compose_check.py` | `@sha256:(?P<digest>[0-9a-f]{64})$` | `@sha256:(?P<digest>[0-9a-fA-F]{64})$` | `tests/test_compose_file.py` | killed |
| M18 | pin regex shape: tag required | `deploy/compose_check.py` | `(?P<repo>[a-z0-9][a-z0-9._/-]*):(?P<tag>[A-Za-z0-9._-]+)` | `(?P<repo>[a-z0-9][a-z0-9._/-]*)(?::(?P<tag>[A-Za-z0-9._-]+))?` | `tests/test_compose_file.py` | killed |
| M19 | FROM scan covers the whole Dockerfile | `deploy/compose_check.py` | `FROM_LINE = re.compile(r"^FROM\s+(\S+)", re.MULTILINE)` | `FROM_LINE = re.compile(r"^FROM\s+(\S+)")` | `tests/test_compose_file.py` | killed |
| M20 | the Hermes API port is not published | `compose.yaml` | `    expose:⏎      - "8642"⏎` | `    ports:⏎      - "8642:8642"⏎` | `tests/test_compose_file.py` | killed |
| M21 | CoThinker ports bind loopback only | `compose.yaml` | `      - "127.0.0.1:${STAGE_PORT:-8020}:8020"` | `      - "${STAGE_PORT:-8020}:8020"` | `tests/test_compose_file.py` | killed |
| M22 | console never shows a value (registry) | `shared/stack_config.py` | `    missing = [n for n in TOKEN_VARS if not _set(environ, n)]⏎` | `    missing = [environ.get(n) or n for n in TOKEN_VARS]⏎` | `tests/test_stack_config.py tests/test_operator_config.py` | killed |
| M23 | console never prints a value (process log) | `surfaces/operator/__main__.py` | `    elif args.config_from_env:⏎        app = build_fixture_app(` | `    elif args.config_from_env:⏎        print(sorted(os.environ.items()), flush=True)⏎        app = build_fixture_app(` | `tests/test_operator_config.py` | killed |
| M24 | the panel renders the report | `surfaces/operator_console/views.js` | `fill(panel("config").querySelector(".content"), "config", (status.config \|\| []).map(` | `fill(panel("config").querySelector(".content"), "config", [].map(` | `surfaces/operator_console/tests/test_operator_console_config.py` | killed |
| M25 | API key shorter than 8 is incomplete | `shared/stack_config.py` | `len(_value(environ, "API_SERVER_KEY")) < API_SERVER_KEY_MIN` | `len(_value(environ, "API_SERVER_KEY")) < 0` | `tests/test_stack_config.py` | killed |
| M26 | COTHINKER_AGENT=api needs its key | `deploy/launch.py` | `        if len((environ.get("API_SERVER_KEY") or "").strip()) < API_SERVER_KEY_MIN:⏎` | `        if False:⏎` | `tests/test_deploy_launch.py` | killed |
| M27 | the zero-key agent uses the recorded meeting | `deploy/launch.py` | `                {"FAKE_WORKER_SCRIPT": str(MEETING)})` | `                {})` | `tests/test_deploy_launch.py tests/test_deploy_demo_pipeline.py` | killed |
| M28 | the stage banner the CI smoke reads | `deploy/launch.py` | `    banner = (f"CoThinker is running. Open the stage: "` | `    banner = (f"CoThinker is running. Stage: "` | `tests/test_deploy_launch.py` | killed |
| M29 | the tap's join URL never on a command line | `deploy/launch.py` | `            "--join-timeout", "120"]⏎` | `            "--join-timeout", "120", "--join-url", join]⏎` | `tests/test_deploy_jitsi.py` | killed |
| M30 | the tap refuses the replay engine | `deploy/launch.py` | `    if _value(environ, "STT_ENGINE") == "replay":⏎` | `    if False:⏎` | `tests/test_deploy_jitsi.py` | killed |
| M31 | meeting page path prefix | `demo/session_server.py` | `            if page and parts.path == "/meeting/":⏎` | `            if page and parts.path == "/meeting":⏎` | `tests/test_deploy_jitsi.py` | killed |
| M32 | replay never re-sends a delivered line | `deploy/replay_stt.py` | `            return self._t0, self._delivered⏎` | `            return self._t0, 0⏎` | `tests/test_deploy_replay_stt.py` | killed |
| M33 | replay finals carry the speaker (STT-SPEAKER) | `deploy/replay_stt.py` | `"t_end": float(line["t_end"]), "speaker": line["speaker"],` | `"t_end": float(line["t_end"]), "speaker": "",` | `tests/contract/stt/test_stt_contract.py tests/test_deploy_replay_stt.py` | killed |
| M34 | a recorded answer is used once | `tests/fake_worker.py` | `        if i in used or text not in prompt:⏎` | `        if text not in prompt:⏎` | `tests/test_fake_worker_script.py` | killed |
| M35 | main turn keeps one agent session | `gateway/api_worker.py` | `                        turns_per_session=MAIN_TURNS_PER_SESSION,⏎` | `                        turns_per_session=1,⏎` | `tests/test_api_worker.py` | killed |
| M36 | agent key variable default | `gateway/api_worker.py` | `or "API_SERVER_KEY"⏎` | `or "API_KEY"⏎` | `tests/test_api_worker.py` | killed |
| M37 | smoke: a stage update needs a new mark | `deploy/ci/smoke.py` | `    return (first is not None and now.get("mark") != first.get("mark")⏎` | `    return (first is not None and True⏎` | `tests/test_deploy_ci.py` | killed |
| M38 | smoke: banner token shape | `deploy/ci/smoke.py` | `BANNER = re.compile(r"Open the stage: \S+?\?t=(\S+)")` | `BANNER = re.compile(r"Open the stage: \S+?\?t=(\w+)")` | `tests/test_deploy_ci.py` | killed |
| M39 | digests: a mismatch is red | `deploy/ci/digests.py` | `        if actual != f"sha256:{m['digest']}":⏎` | `        if False:⏎` | `tests/test_deploy_ci.py` | killed |
| M40 | fake model route prefix | `tests/fake_openai.py` | `return path[len("/v1"):] if path.startswith("/v1/") else path` | `return path[len("/v2"):] if path.startswith("/v2/") else path` | `tests/test_fake_openai.py` | killed |
| M41 | each engine has a data-protection note | `docs/self-hosting.md` | `Data protection: the meeting's audio is sent to Speechmatics' EU endpoint` | `The meeting's audio is sent to Speechmatics' EU endpoint` | `tests/test_self_hosting_doc.py` | killed |
| M42 | Quickstart leads with docker compose up | `README.md` | `cd cothinker⏎docker compose up⏎` | `cd cothinker⏎docker compose up -d⏎` | `tests/test_self_hosting_doc.py` | killed |

Result in the trial run on 2cebae01: **42/42 killed**.

## Trial run on 2cebae01

Run on 2026-12-02 against public `2cebae01`, from a scratch origin whose `main` is exactly
`2cebae01` (`git clone` of it, so `git fetch origin` and `origin/main` behave as on GitHub).

**Method.** This plan's code blocks were generated from a scratch tree in which every piece was built and
tested first. The finished plan was then run **verbatim** by a driver that walks this document top to
bottom in a fresh clone: it applies every `# <path> (<mode>)` block, runs every line of every `bash` block
(branch, identity, `git add`, commit) and every `Run:` command, Part A then Part B up to Task B11. The bare
full-suite line of Task B11 ran as a separate call because of its length. Nothing was edited by hand in the
trial-run tree.

| Task | RED (before the implementation) | first error | GREEN |
|---|---|---|---|
| A1 | `—` | (no RED step: docs only) | `11 passed` |
| B1 | `3 failed` | the fake worker ignores FAKE_WORKER_SCRIPT and answers ''; the meeting file does not exist yet | `25 passed, 483 deselected` |
| B2 | `1 error` | ModuleNotFoundError: No module named 'deploy.replay_stt' | `21 passed` |
| B3 | `1 error` | ImportError: cannot import name 'stack_config' from 'shared' | `19 passed` |
| B4 | `1 error` | ImportError: cannot import name 'stt_engine' from 'deploy' | `16 passed` |
| B5 | `1 error` | ModuleNotFoundError: No module named 'fake_openai' | `4 passed` |
| B6 | `1 error` | ModuleNotFoundError: No module named 'api_worker' | `64 passed` |
| B7 | `3 errors` | ImportError: cannot import name 'launch' from 'deploy' | `25 passed` |
| B8 | `2 errors` | ImportError: cannot import name 'mount_console' from 'surfaces.operator.__main__' | `79 passed` |
| B9 | `1 error` | ImportError: cannot import name 'compose_check' from 'deploy' | `36 passed` |
| B10 | `1 error` | ModuleNotFoundError: No module named 'deploy.ci' | `29 passed` |
| B11 | `1 error` | FileNotFoundError: [Errno 2] No such file or directory: 'docs/self-hosting.md' | `5 passed` |

- Base sha: `2cebae01285ddc259458f18aa04bfcaf89b95ac8`; Part A head and Part B head are one and eleven signed-off
  commits on top of it, author = committer = `Robo <8000653+birkschmithuesen@users.noreply.github.com>`.
- `python3 docs/architecture/inventory_check.py` after `git add` in B3, B6, B8: `OK` each time.
- `python3 -m surfaces.operator.generate_spec --check` after regeneration in B8: exit 0.
- Full suite on Part B's head: `2 failed, 5595 passed, 118 skipped, 47 xfailed` (base in the same kind of clone:
  `2 failed, 5476 passed, 118 skipped, 47 xfailed`, the same 2 known-red tests): **+119 tests, 0 new failures**.
- MUTANTS: **42/42 killed** (runner applies each exact old → new once, runs the named tests with `-x`, restores;
  `git status` clean afterwards apart from tracked `*.pyc`).
- Publish check, the public repo's own `tools/publish_check.py --repo .` (public denylist plus the planning
  environment's private list, detect-secrets on), on Part A's head and on Part B's head: `CLEAN: 0 hits, 2 lists`.
- `stt/`'s own suite (public `AGENTS.md` rule 12) was not run: no file under `stt/` changes.

**Not run here — proved in CI only** (the planning environment has no Docker socket and no registry route, measurement M5):
`compose` jobs `demo` (stage update ≤ 120 s from a clean `docker compose up`, `/docs`), `agent-fake-llm`
(proposal through Hermes, port 8642 unpublished), `digests` (expected red on the first run: the four Jitsi
placeholders, Task B12), `profiles` (`docker compose config` for every profile, jitsi images build),
`stt-engines` (per-engine images, refusal exit 2, STT server `/status`). None of these is claimed as passed.

**What the trial run changed in this plan** (each found by running it, not by reading):

1. `git config` in the repo does not reliably set the commit identity. Every commit block now
   passes the identity with `git -c` and unsets `GIT_AUTHOR_*`/`GIT_COMMITTER_*`; A1 and B11 check the result.
2. `tests/test_architecture_inventory.py` maps every tracked module under `gateway/ shared/ surfaces/ …`; the
   three new modules there got their rows (B3, B6, B8). The scratch build had missed it because the check only
   sees files in the index.
3. `git diff --stat` in A1 showed five files: the test run rewrites tracked `*.pyc`. The check now reads the
   staged diff, and every task stages explicit paths.

## Hotspots (open public PRs, measured 2026-12-02)

`gh pr list -R birkschmithuesen/cothinker --state open --json number,files`:

| PR | Touches | Overlap with this plan | Instruction |
|---|---|---|---|
| #209 stop tracking `__pycache__` | ~160 tracked `*.pyc` files, `tests/test_repo_cache_artifacts.py` | none in content; every test run of this plan changes tracked `.pyc` files | never stage `.pyc`; if #209 merges first, `git rebase origin/main` drops them cleanly |
| #165 move block tests next to the blocks | `.github/workflows/tests.yml`, `pyproject.toml`, `tests/test_import_boundaries.py`, `tests/test_components_have_tests.py`, block tests | none (this plan adds `.github/workflows/compose.yml` beside `tests.yml` and does not touch `pyproject.toml`) | rebase; re-run the full suite (the test layout moves) |
| #261 InScribe Production audio | `surfaces/inscribe_production/*`, `docs/architecture/blocks-inventory.md` | none | rebase |
| #252 release block and guest view | `blocks/release/*`, `surfaces/guest_view/*`, `tests/golden/release/*` | none | rebase |

Before Part B's review: `git fetch origin && git rebase origin/main`, then Task B12 Step 1. Files of this plan most likely to collide with later PRs: `README.md` (Quickstart), `surfaces/operator/models.py` + the generated `openapi.json`/`asyncapi.yaml` (regenerate after a rebase conflict, never hand-merge them), `tests/fake_worker.py`, `.gitignore`.

## Out of scope / follow-ups

- Entering keys through the operator console or an admin panel (D1). Keys live in `.env` only.
- An operator backend that reports the real compose services (the console runs on the fixture backend plus the real configuration report).
- A level-4 run of the jitsi profile with a real participant (ADR 0025): JWT acceptance, the tap's audio path end to end.
- A prebuilt, published CoThinker image (the demo builds locally; publishing needs a registry decision).
- arm64 proof in CI (the runner is amd64).
- Pinning Python package versions with hashes (the repo's requirements are unpinned today).
- `split.html` (call plus stage) under compose: needs a front proxy for `/meeting/stage/`.
- `docs/architecture/blocks-inventory.md` maps the STT engines ADR 0003 removed to `retire` ("decision 25
  engines"). Under ADR 0028 an engine is kept if it is registered and documented; revisit those rows once ADR 0028
  is accepted (a separate change, not this PR).
- The operator console's status shows the STT engine as reported by its backend (fixture: "speechmatics"); wiring
  the configured `STT_ENGINE` into `Stt.engine` belongs to the compose backend above.

## Assumptions (ANNAHME) — what is checked, by whom

| # | ANNAHME | Checked by |
|---|---|---|
| 1 | The stock `nousresearch/hermes-agent:v0.23.6` reads `/opt/data/config.yaml` mounted read-only, expands `${LLM_*}`, calls `$LLM_BASE_URL/chat/completions` (plain or streamed), takes `API_SERVER_*` from the environment, and has `python3` for the healthcheck | CI `agent-fake-llm`; fallback in B12 Step 4 |
| 2 | The four Jitsi digests | CI `digests`, filled in B12 Step 3 |
| 3 | `depends_on.required: false` and profiles behave as specified (Compose ≥ 2.20) | CI `profiles`, `demo` |
| 4 | Cold build plus start fits in 120 s on the CI runner | CI `demo` |
| 5 | `samplerate` 0.1.0 + `libsamplerate0` import in the stt images; `faster-whisper==1.2.1` installs on `python:3.11-slim` | CI `stt-engines` |
| 6 | Jitsi accepts the session endpoint's JWTs with `JWT_ACCEPTED_ISSUERS=cothinker`, `JWT_ACCEPTED_AUDIENCES=jitsi` | not automated: follow-up level-4 run |
| 7 | Compose builds `cothinker:local` once for the four services sharing it | CI `demo` (build time in the log) |
| 8 | GitHub's `ubuntu-latest` has Docker Compose v2 and `docker buildx` | CI (every compose job) |
