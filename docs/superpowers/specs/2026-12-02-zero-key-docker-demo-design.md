# Zero-key Docker demo with optional Jitsi, LLM and STT of choice — design (public issue #267)

Plan phase. Base: the public repo `origin/main` `2cebae01` (2026-12-02), read from the public
worktree. Measurements: `2026-12-02-zero-key-docker-demo-measurements.md` (M1–M5). Implementation plan:
`../plans/2026-12-02-zero-key-docker-demo.md`. Every claim below that names a file and line was read on `2cebae01`;
every piece of new code named here was built and run in a scratch clone of `2cebae01` before this spec was
written (the plan's "Trial run on 2cebae01" section has the numbers).

## Goal and scope

A new contributor runs `git clone … && docker compose up`, with no `.env`, and within 2 minutes sees the stage
fill with an invented meeting. Language model, speech-to-text engine and video call are each one `.env` group
plus an optional compose profile away. Scope = issue #267, its Acceptance list is the build's acceptance (D1).

Out of scope (D1): entering keys through the operator console or an admin panel. Keys live in `.env` only.

## Decisions taken before this spec (cited, not reopened)

| D | Decision |
|---|---|
| D1 | Scope = issue #267; key entry in a UI is out of scope. |
| D2 | The STT seam opens: any engine behind the STT API, chosen by `STT_ENGINE`; new ADR supersedes ADR 0003; no silent fallback; data-protection note per engine. Shipped: replay (default, no key), Speechmatics EU, local Whisper (profile). |
| D3 | Agent = Hermes API server (ADR 0005) through `AgentPort`; decide with M2 evidence whether the stock image is enough. |
| D4 | The zero-key default needs neither Hermes nor a model; Hermes is an opt-in profile; its API port is never published. |
| D5 | ADRs are their own PR, first, status `proposed`, festival-desk format; 0028 (0029 only if needed). Merge of both PRs only after the maintainer's explicit go; ADR 0003 gets only its status line changed. |
| D6 | Every image pinned `repo:tag@sha256:…`; unmeasured digests resolved and verified by CI, a wrong/missing digest is red. |
| D7 | One config file `.env.example` → `.env` (gitignored); compose reads only it; groups agent/model, STT, video call, tokens; the console shows per group whether configured, never a value (sentinel test). |
| D8 | Public hygiene: the `commit_identity` of `FACTORY.yaml`, `git commit -s`, no `Co-Authored-By:`, no internal ids, paths or workflow terms, English, invented data; branch `267-zero-key-docker-demo-with-optional-jitsi`; PR body ends `Closes #267`. |
| D9 | Python-level pieces get pytest here; compose-level acceptance runs in a new GitHub Actions workflow; the implementer pushes the branch, opens the draft PR, watches the run, and fixes red jobs from the run id and logs. |
| D10 | Reuse before new; a new helper needs a "no existing piece because …" line; standard tools first. |

## D3 settled: stock Hermes image, no new `AgentPort` adapter, ADR 0005 unchanged, no ADR 0029

Evidence on `2cebae01`:

- The meeting's main turn always runs a worker **subprocess** speaking a JSON-line protocol: `WorkerClient(command=
  shlex.split(a.worker_command) …)` (`gateway/consumer.py:3641-3649`), protocol in `gateway/worker.py:20-25`.
  The `AgentPort` seam is wired only for the coach and call **lanes** (`agent_seam()` `gateway/consumer.py:2207-2231`,
  used at `:3489-3493` and `build_lanes` `:2192-2194`, all under `--lanes`).
- ADR 0005 already decides that every agent call goes through `AgentPort` and names the open step: "The meeting's
  main turn must first return structured content … only then does the transport switch" (`docs/adr/0005…md:18`).
  The first half is done: the host parses the fenced JSON reply and files minutes items and stage proposals itself
  (`tests/test_consumer.py:8187-8225`, `test_buehne_items_reach_the_stage_through_the_host`).
- `gateway/agent_lane.py` `SeamRunner.run(job)` returns exactly `WorkerClient.run`'s dict over any `AgentPort`
  (`gateway/agent_lane.py:12-15`, `:107-169`); `shared/agent.py` `HermesApiAgentPort` (`:248-383`) speaks the
  Hermes API server's `/api/sessions` + `/chat/stream`.
- The stock image `nousresearch/hermes-agent:v0.23.6` (M2) is configured by a mounted `config.yaml` whose string
  values expand `${VAR}` from the environment (upstream `hermes_cli/config.py:1441`), `model: {provider: custom,
  base_url, api_key, default}` for any OpenAI-compatible endpoint (upstream `providers.md:715-725`), API server on
  `API_SERVER_ENABLED/HOST/KEY`, port 8642 (upstream `docker.md:100-111`).

Decision: the `hermes` compose profile runs the **stock image** with `deploy/hermes/config.yaml`
(`${LLM_BASE_URL}`, `${LLM_API_KEY}`, `${LLM_MODEL}`). CoThinker reaches it through the **existing**
`HermesApiAgentPort`. The missing piece is the transport switch ADR 0005 announces, as a ~90-line stdio program
`gateway/api_worker.py`: it speaks the worker line protocol on stdin/stdout and runs every turn through
`SeamRunner(HermesApiAgentPort(...))`, one agent session per meeting (the serial worker keeps history too). It is
not a new `AgentPort` adapter and imports no agent runtime, so ADR 0005 holds unchanged and no ADR 0029 is
written. Proven at Python level against a Hermes-API double through the real consumer
(`tests/test_api_worker.py::test_a_stage_proposal_comes_through_the_agent_api_into_the_stage_file`), at compose
level by CI job `agent-fake-llm`.

ANNAHME (CI `agent-fake-llm`): the stock image reads `/opt/data/config.yaml` mounted read-only, expands the three
variables, talks to a `custom` provider at `http://fake-llm:8000/v1`, has `python3` for the healthcheck,
and answers `/api/sessions` with `API_SERVER_KEY` from the environment.

## The default stack (no `.env`, no profile)

One locally built image (`deploy/Dockerfile`, `FROM python:3.11-slim@sha256:7032…`, M4); a shared named volume
`cothinker-data` at `/data` (`project/`, `entities/`, `run/session.path`, `spool/`).

| Service | Command | Reuses | Host port |
|---|---|---|---|
| `stt` | `python -m deploy.stt_engine` → engine `replay` | the STT API wire of `shared/stt.py` | none |
| `consumer` | `python -m deploy.launch consumer` → `gateway/consumer.py --stt http://stt:5051 --worker-command tests/fake_worker.py` | `gateway/consumer.py`, `tests/fake_worker.py`, `instances/example/` | none |
| `stage` | `python -m deploy.launch stage` → `stage/stage.py --token …` | `stage/stage.py` | `127.0.0.1:8020` |
| `contract` | `python -m deploy.launch contract` → `surfaces.contract --live-pointer /data/run/session.path` (`/docs`) | `surfaces/contract` live mode, the consumer's session pointer (`gateway/consumer.py:884-903`) | `127.0.0.1:8092` |
| `operator` | `python -m deploy.launch operator` → `surfaces.operator --fixtures --config-from-env --console-dir surfaces/operator_console` | `surfaces/operator` fixture backend, `surfaces/operator_console` | `127.0.0.1:8093` |

The one URL printed at start: the stage launcher prints `CoThinker is running. Open the stage:
http://localhost:8020/?t=<token>`; the contract and operator launchers print their `/docs` and console links.
Empty `STAGE_TOKEN`/`OPERATOR_TOKEN` → a fresh random token per start. All CoThinker ports bind `127.0.0.1`.

`surfaces/contract --fixtures meeting` (D10) is **not** used in the stack: it plays a fixed 10-second scenario
independent of the `replay` engine (`surfaces/contract/player.py:32-38`, frames in `fixtures/meeting/__init__.py:216-389`);
live mode on the pointer shows the same session as the stage.

The operator console runs on the **fixture** backend (a scripted status) plus the real configuration report;
`--demo-kit` drives `demo/demo.sh`/systemd and cannot run in a container. A compose backend reporting the real
containers is a follow-up.

### How the invented meeting goes through the real pipeline

- Entry point: the **STT API** (SSE `/events`), the same one the consumer reads from a real STT server
  (`shared/stt.py:223-242`, consumer `--stt` `gateway/consumer.py:3008`, connect `:4242-4243`). The `replay`
  engine (`deploy/replay_stt.py`) serves `deploy/demo/meeting.jsonl` (15 invented English lines, three speakers,
  ~104 s) as `final` events at each line's `t_end`. A line delivered once is never re-sent to a reconnecting
  client. It is a third built-in subject of the STT contract test (`tests/contract/stt/test_stt_contract.py`).
  No existing piece because `demo/acceptance/replay.py` `_server` (`:61-93`) binds loopback only and replays per
  connection, and importing it pulls jiwer/PyYAML (measured: `import demo.acceptance.replay` loads `jiwer`, `yaml`).
- Everything after the STT API is the real consumer, blocks, `StageWriter` and stage.
- Recorded agent answers: `tests/fake_worker.py` gains `FAKE_WORKER_SCRIPT` — every meeting line with an `agent`
  object answers the first turn whose prompt contains that line's text, once (headline, mirror, decision, question,
  minutes items). Proven: the stage shows a scripted headline, mirror and decision through the real consumer and
  the real `stage/stage.py`, started with the launchers' own command lines
  (`tests/test_deploy_demo_pipeline.py`, ~6 s at 8× speed).

## Configuration: `.env.example` → `.env`

Single source: `shared/stack_config.py` `VARS` (name, group, default, secret, comment); `.env.example` is generated
from it (`python3 -m shared.stack_config --write .env.example`, `--check` in the tests). `.env` is gitignored.

| Group | Variables (default) |
|---|---|
| agent | `COTHINKER_AGENT` (`fake`), `COTHINKER_AGENT_URL` (`http://hermes:8642`), `API_SERVER_KEY`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (all empty) |
| stt | `STT_ENGINE` (`replay`), `STT_LANGUAGE` (`en`), `SPEECHMATICS_API_KEY` (empty), `WHISPER_MODEL` (`small`) |
| call | `JITSI_PUBLIC_URL` (`https://meet.example.org`), `JITSI_HTTP_PORT` (`8000`), `JITSI_HTTPS_PORT` (`8443`), `JVB_ADVERTISE_IPS`, `JITSI_JWT_SECRET`, `JICOFO_AUTH_PASSWORD`, `JVB_AUTH_PASSWORD`, `MEETING_ROOM` (`demo-room`), `MEETING_TOKEN` |
| tokens | `STAGE_TOKEN`, `OPERATOR_TOKEN` (empty = generated per start) |
| ports | `STAGE_PORT` (`8020`), `CONTRACT_PORT` (`8092`), `OPERATOR_PORT` (`8093`), `MEETING_PORT` (`8094`) |

"Every variable the stack reads", mechanically (`deploy/compose_check.py`, `tests/test_compose_file.py`):

1. the names interpolated in `compose.yaml` (`${NAME:-default}`) — what compose reads from `.env` — must equal
   the names in `.env.example`, every interpolation must use `:-` with the registry default (so no `.env` is
   needed);
2. every environment read in `deploy/*.py` (AST: `environ.get("X")`, `environ["X"]`, `os.getenv("X")`,
   `helper(environ, "X", …)`) must be a key some compose service passes and a name in `.env.example`; the set must
   contain `STT_ENGINE`, `COTHINKER_AGENT`, `STAGE_TOKEN`, `OPERATOR_TOKEN` (non-vacuous);
3. `deploy/hermes/config.yaml`'s `${…}` ⊆ the `hermes` service's environment.

Containers see only what compose passes them, so (1)+(2) cover the stack. `tests/` and `deploy/ci/` are never
scanned; a test proves a variable read only there does not count.

The operator console's **Configuration** panel (`OperatorStatus.config`, `ConfigGroup{name,title,state,missing}`)
shows per group `demo | off | configured | incomplete | generated` and the **names** of missing variables, never a
value; proven with a sentinel in every variable across `/operator/status`, `/operator/events`, the served console
files, the process log and the rendered page.

## STT engine seam (ADR 0028)

- `STT_ENGINE` is read in `deploy/stt_engine.py` and nowhere else. `register(Engine(name, required, command,
  cwd, note, needs_modules))`; requirements per engine are the registry's `STT_ENGINE_REQUIRED` (a test pins the
  two equal).
- "Configured" = every required variable non-empty and every needed package importable in this image.
- Refusal text (exit 2, nothing started): `STT_ENGINE='x' is not a known engine (known: replay, speechmatics-eu,
  whisper-local). Nothing was started and no other engine is tried.` / `STT_ENGINE=speechmatics-eu needs
  SPEECHMATICS_API_KEY in .env. …` / `… needs faster_whisper, which this image does not have. The stt image is built
  per engine: run docker compose up --build. …`.
- `speechmatics-eu` and `whisper-local` run the existing STT server (`python -m fundusapps.stt_server …
  speechmatics-rt|whisper`, cwd `stt/`) with the four settings its `args.py` requires at import
  (`STT_HOST/PORT`, `SST_AUDIO_DEVICES=tcp:127.0.0.1:5053`, `STT_AUDIO_DEVICES_SR`; `args.py:74-77`).
- The `stt` image is built per engine: `image: cothinker-stt:${STT_ENGINE}`, build arg `STT_ENGINE`; the STT
  server's packages (`stt/requirements-vserver.txt` + `libsamplerate0 libportaudio2`, `--prefer-binary`) only for
  non-replay engines, `faster-whisper==1.2.1` (PyPI, measured) only for `whisper-local`. Measured: `samplerate`
  has no compiled wheel for cp311 on amd64 or arm64 (only the pure 0.1.0 needing the system library), and the
  server imports it unconditionally (`stt/fundusapps/stt_server/sr.py:17`) — so the zero-key image carries none
  of it. Changing `STT_ENGINE` changes the image tag, so `docker compose up` builds the right image.
- Profile `whisper`: one-shot `whisper-models` (`deploy.stt_engine --prefetch`) downloads the model into the
  `stt-models` volume (`HF_HOME=/models`) before `stt` starts (`depends_on … required: false`). Without the
  profile the model downloads on first start (documented).
- Real engines need audio: the listen-only tap in profile `jitsi`, or an external recording machine (`docs/stt.md`).

## Hermes service (profile `hermes`)

`nousresearch/hermes-agent:v0.23.6@sha256:0baca7f8fc79c3cac0b06d3537e8d2e98b5ee1283f2d7d73a763d42cabfa579b`
(M2), `command: ["gateway", "run"]`, env `API_SERVER_ENABLED=true`, `API_SERVER_HOST=0.0.0.0`,
`API_SERVER_PORT=8642`, `API_SERVER_KEY`, `LLM_*`; `hermes-data:/opt/data`, `./deploy/hermes/config.yaml:
/opt/data/config.yaml:ro`; `expose: ["8642"]`, **no `ports:`**; healthcheck = TCP connect with `python3`.
`COTHINKER_AGENT=api` switches the consumer's `--worker-command` to `gateway/api_worker.py` (URL
`COTHINKER_AGENT_URL`, key `API_SERVER_KEY` ≥ 8 chars, else exit 2); `consumer depends_on hermes
(service_healthy, required: false)`.

## Fake OpenAI-compatible server (CI)

`tests/fake_openai.py` (stdlib; `/v1/models`, `/v1/chat/completions` plain and streamed with `[DONE]`,
`/requests` counter). Every completion is a fenced JSON reply with one `mirror` proposal whose text is `MARKER =
"Proposal through the agent API"`; the recorded demo answers never contain it (test). CI job `agent-fake-llm`
asserts `/parts` `mirror == MARKER` **and** the fake counted ≥ 1 completion, so the proposal came through Hermes,
not the fake worker; and `docker compose port hermes 8642` is empty.

## Jitsi profile

Services `jitsi-web`, `jitsi-prosody` (alias `xmpp.meet.jitsi`), `jitsi-jicofo`, `jitsi-jvb` from
`ghcr.io/jitsi/*:stable-11509-1` (M3; Docker Hub has no such tag) — their env trimmed from upstream's
`docker-compose.yml` at that tag (read via `gh api`): web 8000/8443, JWT auth (`JWT_APP_ID=cothinker`,
`JWT_ACCEPTED_ISSUERS=cothinker`, `JWT_ACCEPTED_AUDIENCES=jitsi`, matching `demo/session_server.py`'s claims
`:64-71`), `JICOFO_AUTH_PASSWORD`, `JVB_AUTH_PASSWORD`, `JVB_ADVERTISE_IPS`, UDP 10000. Digests: ANNAHME — not
measurable in the planning environment (M3, ghcr token endpoint times out, re-checked 2026-12-02); committed as an all-zero
placeholder and resolved by CI job `digests`, which fails and prints the real digest per tag.

`meeting` (launcher → `demo/session_server.py` with two additive options, `DEMO_SESSION_HOST` and
`DEMO_PAGE_FILE`: serves `demo/page/index.html` at `/meeting/` and the endpoint at `/meeting/api/session`) and
`tap` (image built with `TAP=1`: Chromium + `numpy`, `websocket-client`; launcher starts Chromium `--no-sandbox`
with CDP 9223, then `python -m fundusapps.bbb_tap --cdp … --pcm tcp:127.0.0.1:5053`, join URL minted by
`robo_join_url` into the environment only; `network_mode: service:stt` because the STT server takes PCM on loopback
only, `pcm_source.py:21,34-35`). The tap refuses `STT_ENGINE=replay`.

Not automated, documented in `docs/self-hosting.md`: DNS for `JITSI_PUBLIC_URL`, TLS and a front proxy (ADR 0020
paths), UDP 10000 in the firewall, `JVB_ADVERTISE_IPS`. The tap joins through the public URL from inside the stack.

## Docs

README "Quickstart" leads with `git clone … && docker compose up` (the stdlib instance check moves under "Without
Docker"); `docs/self-hosting.md` walks the profiles, with one `### STT engine: <name>` section per engine carrying a
`Data protection:` line — a test refuses an engine without one.

## Where each acceptance item is proven

| Issue acceptance | Here (pytest) | CI (`.github/workflows/compose.yml`) |
|---|---|---|
| clean machine `docker compose up` → stage progresses ≤ 2 min, `/docs` | pipeline without Docker (`test_deploy_demo_pipeline.py`) | job `demo`: no `.env`, `smoke.py demo --budget 120` measured from before `docker compose up` (build included), `/docs` 200 with Swagger |
| fake-LLM agent path → stage proposal | `test_api_worker.py` through the real consumer | job `agent-fake-llm` |
| `.env.example` lists every variable | `test_compose_file.py`, `test_stack_config.py` | — |
| ADR(s) as PR, `proposed` | Part A; `check_adr_immutable` | `adr-immutable` (existing) |
| pytest green, publish check clean, images pinned | suite + `tools/publish_check.py`; pin test | `tests`, `publish-check` (existing), job `digests` |

## Risks and assumptions (ANNAHME, who checks)

1. Hermes stock image behaviour listed under D3 — CI `agent-fake-llm`.
2. Jitsi digests — CI `digests` (placeholder → red → filled from the log by the implementer).
3. Compose ≥ 2.20 on the runner and on a contributor's machine (`depends_on.required: false`) — CI `profiles`
   (`docker compose config`); README names Docker Compose v2.
4. The 2-minute budget includes building the image on a cold runner — CI `demo` measures it; if red, the implementer
   publishes nothing new but trims the build (the runtime image installs only fastapi/uvicorn/httpx/pydantic/PyYAML
   and git).
5. `samplerate==0.1.0` + `libsamplerate0` import cleanly in the speechmatics/whisper image — CI `stt-engines`.
6. Jitsi JWT settings accept `demo/session_server.py`'s tokens — not proven in CI (no participant); documented as
   follow-up "level-4 run of the jitsi profile" (ADR 0025).
7. arm64 hosts — not proven (CI is amd64); the default image uses only pure-Python/manylinux-aarch64 wheels.
