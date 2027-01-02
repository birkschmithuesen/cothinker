# CoThinker target architecture

Status: accepted as a concept by Birk on 2026-11-20; the individual decisions
are recorded as ADRs under [`docs/adr/`](../adr/README.md). As of
2026-12-20, 27 are accepted, 7 are still `proposed` and 1 is superseded
(`docs/adr/` carries each one's current status). This document describes the shape and
the interfaces; it does not repeat the reasoning — each section names the ADR
that carries it.

Companion documents:

- [plugin inventory](blocks-inventory.md) — every source module of today's
  four applications mapped to exactly one plugin, STT module part, phase
  engine, surface or core API (machine-checked).
- [gap-analysis.md](gap-analysis.md) — historical snapshot of the pre-port
  tree (`fe3351d4`) against this target; not current.
- Diagrams: [arch-en-v3.png](arch-en-v3.png) (layers and APIs),
  [stt-module-en.png](stt-module-en.png) (STT module internals),
  [inventory diagram](blocks-inventory.png) (plugin inventory; outdated: it
  still shows 12 Reflect plugins, the template now has 16 — the table in
  the plugin inventory is the maintained one).

Interface sketches below are Python `Protocol`/`dataclass` shapes. They fix
names, directions and ownership; field lists are the minimum and grow
additively.

## 1. Layers (ADR 0001)

```
 instance            instance.toml + content + profiles     private repo per instance
 ───────────────────────────────────────────────────────────────────────────────────
 templates           Reflect · workshop (one-day) · InScribe (long) · Kollektivgedächtnis
                     = blocks + phases + rules, no code
 plugins             capture bullets · condense · timer · speaker queue · …
 surfaces            stage · InScribe Workshop · InScribe Production · External Display
 STT module          engines + transcript pipeline, behind the STT API
 ───────────────────────────────────────────────────────────────────────────────────
 core                five APIs · phase engine · kernel · session runtime
```

- **Core** (public repository): the five APIs (§2), the phase engine (§4),
  the kernel that runs a template's plugins, and the session runtime
  (session folder, event routing, traces, sync safety). The core contains no
  template logic.
- **Modules** are the packaging unit for everything that plugs into the core:
  plugins, templates, surfaces and STT engines. A module may live in the core
  repository or in its own repository (licence per ADR 0014).
- **Instance**: configuration and content for one deployment (which
  template, which plugins configured how, which surfaces, which STT engine and
  pipeline stages). Instances live in private repositories (ADR 0015).

**Network seams**: every process boundary (STT server, stage, workshop web
app, External Display) is rebuilt on **FastAPI** when it is touched. Today
`stage/stage.py` uses `http.server`, and the STT server uses Flask; each
moves to FastAPI the next time it changes. The InScribe Workshop web app
(`surfaces/inscribe_workshop/app.py`) is already a FastAPI app. Plugins, templates and the phase engine stay in-process behind the
kernel and never gain a network hop of their own (ADR 0017).

A session is an episode of an instance, not its lifespan: state that spans
sessions (an InScribe piece across three workshop days, a Kollektivgedächtnis
graph across two days) belongs to the instance's project, not to the session.

## 2. The five core APIs (ADR 0002)

| API | Direction | Who implements | Who calls |
|---|---|---|---|
| STT API | audio → transcript events | STT module | kernel |
| Agent API | prompt → reply events | adapters (Hermes API server first) | plugins |
| Surface API | view intents out, user actions in | surfaces | kernel, phase engine |
| Module API | load, version, describe | modules | core loader |
| Instance API | read configuration and content | core | everything |

### 2.1 STT API (ADR 0028, ADR 0004)

One event type that is meant to *be* today's SSE wire (additive only — a
field is never renamed or removed), and two transports. Today the server
class is `TranscriptionEvent` (`stt/fundusapps/stt_server/events.py`) and the
session-host-side type is `TranscriptEvent` (`shared/stt.py`); the sketch below is
the target unification under the session-host-side name.

```python
@dataclass(frozen=True)
class TranscriptEvent:               # one line of the /events wire
    type: str                        # "partial" | "final" | "thought_end" | "mic_gate"
    recognizer_id: str
    timestamp: float
    text: str = ""
    turn_id: str | None = None
    t_start: float | None = None     # audio clock, seconds
    t_end: float | None = None
    audio_epoch: float | None = None
    speaker: str | None = None       # set by the speaker-labels stage
    channel: int | None = None
    backend: str | None = None       # engine name; old values stay valid on the wire

class SttSource(Protocol):           # what every consumer sees
    def events(self) -> Iterator[TranscriptEvent]: ...
    def close(self) -> None: ...

class SttAudioSession(SttSource, Protocol):   # in-process transport, audio pushed by the caller
    def send_pcm(self, pcm16k: bytes) -> None: ...

def open_stt(cfg: "SttConfig") -> SttSource: ...
# cfg.transport == "sse":       remote STT server (a recording machine), reads /events
# cfg.transport == "inprocess": engine runs in the caller's process (per-table browser audio)
```

Engines (ADR 0028): the seam is open and the operator picks one engine by
configuration (`STT_ENGINE`): **replay** (default, an invented meeting),
**Speechmatics EU** (realtime, diarization) or **local Whisper** (offline).
An unknown or incomplete choice stops; there is no automatic fallback between
engines.

### 2.2 Agent API (ADR 0005)

Today's `shared/agent.py` `AgentPort` is the API; the meeting's in-process
worker moves onto it.

```python
class AgentPort(Protocol):
    def open_session(self, context_id: str, briefing: str) -> Session: ...
    def send_turn(self, session: Session, text: str, attachments: list | None = None,
                  model: str | None = None) -> Iterator[Event]: ...
    def stop(self, session: Session) -> None: ...
    def close(self, session: Session) -> None: ...
# Event.kind in {"text_delta", "tool_started", "tool_finished", "subagent_started",
#                "subagent_finished", "thinking", "done", "failed"}
```

Rules on top of the transport:

- The agent **returns** content; a plugin writes it. No agent edits a session
  file itself (the meeting's main turn does today — see gap analysis §4).
- The core adapter checks the returned text for failure markers
  (`API call failed`, `HTTP 4`) in addition to the structured `failed` event;
  a run that fails this check counts as failed.
- Module tools reach the agent as an MCP stdio server per session, generated
  from the plugin tool specs (ADR 0018).

### 2.3 Surface API (ADR 0006, ADR 0007)

Plugins and the phase engine emit **view intents**; surfaces render them and
send **user actions** back. A surface never calls a plugin, a plugin never
writes a surface's file.

```python
# first eight kinds as decided; `shared/surface.py` today has sixteen
# (adds voice, knowledge, listen, transcript, transcript_partial, tasks, chat, screen)
INTENT_KINDS = {"prompt", "choice_list", "timer", "status", "artefact",   # decision 15
                "queue", "share", "graph", ...}                             # ADR 0018

@dataclass(frozen=True)
class ViewIntent:
    id: str                    # stable per block instance; a new value replaces the old one
    block: str                 # emitting block id, e.g. "timer"
    kind: str                  # one of INTENT_KINDS
    audience: str              # "room" | "person:<id>" | "operator"
    payload: Mapping[str, object]
    expires_at: float | None = None

@dataclass(frozen=True)
class UserAction:
    intent_id: str
    kind: str                  # "choose" | "accept" | "reject" | "edit" | "tap" | "voice" | "message"
    person: str | None
    payload: Mapping[str, object]
    at: float

class Surface(Protocol):
    name: str
    kinds: frozenset[str]      # intent kinds this surface can render
    def render(self, intents: Sequence[ViewIntent]) -> None: ...
    def actions(self) -> Iterator[UserAction]: ...
```

- An intent kind a surface cannot render is dropped for that surface and
  logged; it never fails the plugin.
- "Talk on" is a user action too: a voice command is a `UserAction` with
  `kind="voice"`, so everything reachable by tap is also reachable by speech.
- The stage keeps its single-writer rule: the session host is the only
  writer of `buehne.json`; the stage surface renders from it.
- **Coupling rule (ADR 0007):** plugins reach surfaces only through the
  Surface API; a template *may* ship a surface extension that renders
  exactly one intent kind, lives in the template, and plugs into an
  extension point the generic surface declares. First cases: the workbench
  (InScribe Production) and the term board.

### 2.4 Module API (ADR 0002, ADR 0008)

Today's `shared/modules.py` (`CORE_API_VERSION = 1`) is the seed. Target:

```python
# module.toml
# [module]  name = "reflect-blocks"  api_version = 2  entry = "__init__:Module"
# provides = ["block:capture-bullets", "template:reflect", "surface:stage"]

class Module(Protocol):
    name: str
    api_version: int
    def blocks(self) -> list["BlockFactory"]: ...
    def templates(self) -> list[Path]: ...       # template.toml files
    def surfaces(self) -> list["SurfaceFactory"]: ...
    def profile_dir(self) -> Path | None: ...     # agent profile parts (SOUL sections, skills)
```

A module is loaded only through `api_version` match; a mismatch is an error
at start, never at first use.

### 2.5 Instance API (ADR 0001)

Today's `shared/instance.py` (`InstanceConfig`, `instance.toml`) reads only
`[template]`, `[plugins.<id>]` and `[modules] enabled`. The `[stt]`,
`[surfaces]` and `[modules] search` tables below are the target, not today's
code; the file grows additively:

```toml
[instance]   name = "example"  languages = ["de", "en"]
[template]   name = "reflect"                 # which template this instance runs
[stt]        engine = "speechmatics-eu"       # or "whisper-local"
             transport = "sse"                 # or "inprocess"
             stages = ["thought-end", "speaker-labels", "correction"]
[surfaces]   stage = true  external_display = false
[plugins.timer]  default_minutes = 60          # per-plugin overrides of the template
[modules]    search = ["modules", "../inscribe"]
```

`InstanceConfig.plugin_config(id) -> Mapping` and
`InstanceConfig.module_config(name) -> Mapping` read the tables above.

## 3. STT module internals (ADR 0028, ADR 0004)

Diagram: [stt-module-en.png](stt-module-en.png).

```
audio source ─► audio stage ─► engine ─► transcript pipeline ─► STT API (TranscriptEvent)
(mic, BBB tap,   (clock, VAD,   Speechmatics EU   thought end ─► speaker labels      │
 browser PCM)     mic gate)     | local Whisper   ─► correction (display only) ──────┘─► display sink
```

- **Pipeline stages** are pluggable. Target: switched per instance (the `[stt]`
  `stages` key). Today they are session host flags (`gateway/consumer.py`), and only the
  in-process transport runs stage objects (`shared/stt_inprocess.py`). The
  stages: thought end (audio smart-turn or text-based), speaker labels
  (diarization label → name; enrollment), correction.
- **Correction is display-only.** Its output goes to a display sink (its own
  file, a surface intent) and **never** back into the event stream that plugins
  and the agent consume. This is a prompt-injection boundary: a corrected text
  is model output and must not become model input. The type system enforces
  it — the correction stage returns a separate result type, not
  `TranscriptEvent`. Today that is `CorrectionResult` (`gateway/correction.py`);
  the boundary holds by module structure and convention there, and
  `CorrectionNote` below is the target name for the typed version.

```python
class TranscriptStage(Protocol):
    name: str
    def feed(self, ev: TranscriptEvent) -> Iterable[TranscriptEvent]: ...

class DisplayStage(Protocol):            # correction
    name: str
    def feed(self, ev: TranscriptEvent) -> Iterable["CorrectionNote"]: ...
```

- Every utterance reaches the raw transcript before any stage runs; a stage
  crash never costs raw material.
- Target: both transports share engines and stages, the SSE server running
  the pipeline before publishing. Today the SSE server only has the
  thought-end tap (`stt/fundusapps/stt_server/__main__.py`); speaker labels
  and correction run in the session host, and the in-process transport runs stage
  objects in the caller's process.

## 4. Phase engine (ADR 0009)

The core runs a template's phases. A phase says which plugins run, with which
prompts and rules, on which surfaces.

```python
@dataclass(frozen=True)
class PhaseSpec:
    id: str
    titles: Mapping[str, str]          # language -> title
    blocks: tuple[str, ...]            # block ids active in this phase
    surfaces: tuple[str, ...]
    goal: Mapping[str, str] = {}
    enter_when: tuple[str, ...] = ()   # rule ids, e.g. "operator", "voice:next", "timer:elapsed"
    exit_when: tuple[str, ...] = ()

class PhaseEngine(Protocol):
    def current(self) -> PhaseSpec: ...
    def advance(self, to: str, cause: str) -> None: ...   # cause recorded in history
    def back(self) -> None: ...                           # reverses the last advance
    def history(self) -> Sequence["PhaseChange"]: ...
```

- **Every transition is recorded** (`phase-history.jsonl` in the session
  folder: from, to, cause, time) and **reversible** with `back()`. No
  automatic switch without that history.
- The engine may advance on its own (a rule fires); not advancing needs a
  reason, not advancing.
- Phase changes are core events every plugin receives.

## 5. Plugins (ADR 0008)

Everything that does work is a plugin. A plugin has a **small fixed external
API**; its internals stay as they were written for their first user and are
not generalised ahead of a second one.

```python
@dataclass
class PluginContext:
    instance: InstanceConfig
    session_dir: Path
    state: StateStore                 # plugin-private, atomic write, update under lock
    agent: AgentPort | None
    llm: "LlmClient | None"
    language: str                     # the session's output language
    clock: Callable[[], float]        # injected, so plugins are testable
    emit: Callable[[ViewIntent], None]
    artefact: Callable[[str, str], None]   # (name, text) -> written by the kernel

@dataclass(frozen=True)
class CoreEvent:
    kind: str     # "utterance" | "segment" | "phase" | "action" | "tick" | "block_output"
                  # (today `shared/kernel.py` also has "agent_reply", "block", "cue", "partial")
    payload: Mapping[str, object]

class Plugin(Protocol):
    id: str
    api_version: int
    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None: ...
    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]: ...   # may fan out to other plugins
    def stop(self) -> None: ...
```

- Plugins talk to each other only through `CoreEvent`s the kernel routes
  (`block_output`), never by import.
- A plugin writes only through `ctx.artefact` and `ctx.state`; the kernel owns
  the session folder (single writer per file).
- Inventory of plugins and their sources: [plugin inventory](blocks-inventory.md).

**Plugin tools.** A started plugin may return a list of `ToolSpec`s from an
optional `tools()` function; `fn` is bound to the started instance. The plugin
kernel collects them once, after `start()`, rejecting bad or duplicate tool
names right there rather than at call time. From then on the kernel lists
them, checks a call's arguments against the tool's JSON schema, calls the
bound function, and keeps a short log of calls (with the result, for
read-only tools). A successful call on a non-read-only tool also dispatches
a `block_output` event, so other plugins see the write the same way they see
any other plugin's output. A tool that raises never propagates: the kernel
logs it and returns an `{"ok": false, "error": "tool_failed: <Type>"}`
envelope instead. The MCP bridge the agent talks to exposes exactly this
list — nothing a plugin didn't declare.

## 6. Templates (ADR 0009)

A template is plugins + phases + rules, no code of its own.
Anything unique to a template (the InScribe piece model, dramaturgy checks) is
a plugin.

```toml
# templates/reflect/template.toml
[template]
name = "reflect"
api_version = 1
surfaces = ["stage"]
optional_surfaces = ["external-display"]
rules = ["grounding", "add-dont-restructure"]

[[blocks]]
id = "capture-bullets"
prompt = "prompts/capture-bullets.{lang}.md"

[[blocks]]
id = "timer"

[[phases]]
id = "session"
blocks = ["capture-bullets", "topics", "decisions-tasks-questions", "condense",
          "minutes-document", "mirroring-coach", "knowledge-link", "timer",
          "speaker-queue", "speaking-share", "status-line", "graph",
          "voice-attribution", "call-window", "live-transcript", "meeting-chat"]
surfaces = ["stage"]
```

**Rules every template carries:**

- `grounding` — the agent states facts about the system, the material and
  the saved state only from plugin or tool results, never from its own
  memory of the conversation.
- `add-dont-restructure` — while the room reads along, a new insight adds a
  line; it never reorders what is shown.

## 7. Surfaces (ADR 0006, ADR 0012)

| Surface | Today | Renders |
|---|---|---|
| stage (meeting web view) | `stage/stage.py` + `gateway/stage_state.py` | intents of Reflect; read-only for viewers |
| InScribe Workshop (one-day format) | `surfaces/inscribe_workshop/` | phones, operator console |
| InScribe Production (long format) | InScribe's own web stack | phases, chat, workbench |
| External Display | `surfaces/external_display/`; Kollektivgedächtnis screens | projection or screen, attachable to any template |
| guest view | `surfaces/guest_view/` | read-only |

Telegram is not a target surface (ADR 0013).

## 8. Instance examples

| Instance | Template | Surfaces | Notes |
|---|---|---|---|
| a meeting | Reflect (ADR 0010): 16 plugins, one phase | stage (+ External Display optional) | STT over SSE from a recording machine |
| a one-day workshop | InScribe, one-day format (ADR 0011) | InScribe Workshop, External Display (wall, floor) | STT in-process per table |
| a production (InScribe long format) | InScribe, long format (ADR 0011) | InScribe Production | 6–7 phases over several days |
| Kollektivgedächtnis | Kollektivgedächtnis: interview round → capture terms → merge terms → graph → condense to sentence + image generation | External Display (wall graph, dream screen), operator console | STT over SSE; lives in its own repository |

## 9. Safety invariants the target keeps

- The STT wire is additive only; a running recording machine is never
  restarted by the software.
- One writer per session file; the stage file has exactly one writer.
- No conversation text in the event trace (`shared/events.py` filter).
- The raw transcript section of a minutes document is written only by the
  session host.
- No automatic fallback to a US service for speech recognition; text models
  follow the instance's explicit configuration.
- Correction output never flows back into model input (§3).

## 10. ADRs behind this document

Status lives in each ADR; at the time of writing 0001–0002, 0004–0018 and 0028 are accepted. ADR 0010's title still says 12 plugins (an accepted ADR is not rewritten); the template has 16.

| ADR | Title | Sections |
|---|---|---|
| [0001](../adr/0001-instance-core-module-layering.md) | Instance, core and module layering | §1, §2.5 |
| [0002](../adr/0002-five-core-apis.md) | Five core APIs | §2 |
| [0028](../adr/0028-open-stt-engine-seam.md) | Open STT engine seam, chosen by configuration, never by fallback (supersedes 0003) | §2.1, §3 |
| [0004](../adr/0004-transcript-pipeline-inside-stt-module.md) | Transcript processing inside the STT module | §3 |
| [0005](../adr/0005-agent-api-hermes-api-server.md) | Agent API via the Hermes API server, no in-process import | §2.2 |
| [0006](../adr/0006-surface-api-view-intents-user-actions.md) | Surface API: view intents out, user actions in | §2.3, §7 |
| [0007](../adr/0007-coupling-rule-blocks-surfaces.md) | Coupling rule between plugins and surfaces (accepted) | §2.3 |
| [0008](../adr/0008-everything-that-works-is-a-block.md) | Plugins with a small fixed API | §5 |
| [0009](../adr/0009-methods-are-templates.md) | Methods are templates; the core runs phases | §4, §6 |
| [0010](../adr/0010-reflect-first-template.md) | Reflect: name and first template, 12 plugins | §6, §8 |
| [0011](../adr/0011-inscribe-one-template-two-formats.md) | InScribe: one template, long and one-day format | §8 |
| [0012](../adr/0012-external-display-surface.md) | External Display as its own surface | §7 |
| [0013](../adr/0013-telegram-parked.md) | Telegram parked | §7 |
| [0014](../adr/0014-licence-agpl-cla-dco-modules-own-licence.md) | Licence: AGPL core, CLA and DCO; modules may carry their own licence | §1 |
| [0015](../adr/0015-public-repo-fresh-export-private-instances.md) | Public repository from a fresh export, private instance repositories | §1 |
| [0016](../adr/0016-public-repo-issues-and-prs.md) | Work in the public repository through issues and pull requests | — |
| [0017](../adr/0017-network-seams-fastapi-blocks-in-process.md) | Network seams on FastAPI, plugins stay in-process | §1 |
| [0018](../adr/0018-product-names-interaction-migration-rules.md) | Product names, interaction and migration rules | §1, §2.2, §2.3, §7, §8 |
