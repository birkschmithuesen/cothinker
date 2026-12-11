# Quote wall (issue #380): measurements

State 2026-12-09, base `main` at `583c079a`. Numbers and `file:line` only. A
premise the issue makes is marked **holds**, **refuted** or **partly**; a refuted
premise is planned around in the design spec
(`2026-12-09-quote-wall-design.md`). Every chain re-checks the rows it relies on
in its Task 0, because main moves.

## 1. Premises of the issue, checked

| # | premise (issue #380) | verdict | evidence |
|---|---|---|---|
| P1 | "reuse the verbatim check from `condense`" | **partly** | The check itself is already shared: `shared/text_match.py:37` `is_verbatim(quote, text, min_len=15)`, normalisation `:30` (NFKC, casefold, typographic quotes/dashes to ASCII, whitespace collapsed). `blocks/condense/quotes.py:21` `verbatim_quotes` only adds de-duplication and a log token on top (`:28-32`) and pins `CONDENSE_MIN_LEN = 1` (`:18`). A block may not import another block: `tests/test_import_boundaries.py:107-120`. So `quote_pick` imports `shared.text_match.is_verbatim`, the one shared place; no extraction is needed. |
| P2 | `release` state has a "quote+prologue shape" | **holds** | `blocks/release/logic.py:22-26` `build_release` -> `{released_at, withdrawn_at, version, quote, prologue, table, poster}`; `:29-30` withdrawal nulls `quote`/`prologue`; `:33-36` `state_of` -> `none/released/withdrawn`. Block keeps one record per table in memory only (`blocks/release/__init__.py:54`, `:78`), no persistence. Golden files `tests/golden/release/*.json` (`blocks/release/tests/test_release.py:26`). Readers of the shape: `surfaces/guest_view/app.py:51-68`, `surfaces/guest_view/tests/test_guest_view.py:22`. Template use: `templates/inscribe/template.toml:48`, `:198`. |
| P3 | the wall is "a layout in `room_display`" | **refuted** (no layout concept yet) | `surfaces/room_display/app.js:9` `VIEW_KEYS = ["live","topics","results","queue","share","memory"]`; a view is chosen by `switcher.js` / keys `1`-`6` (`app.js:174-175`). There is no `layout` parameter; the only URL parameter is `?api=` (`app.js:8`). Data: `GET <api>snapshot` (`app.js:86`), SSE `<api>events`, event name `view-intent` (`app.js:27`, `:184`); intent kinds it handles `app.js:10-13`, others are logged as `dropped <kind>` (`:108-110`). `surfaces/external_display` has its own layout system (`surfaces/external_display/render.py:43-44`, `layout.py`), separate from `room_display`. |
| P4 | browser mic capture exists ("seat path") | **holds** | `getUserMedia` `surfaces/inscribe_workshop/static/table.js:1165`, `:1238`; worklet `static/audio-worklet.js:50` posts 640-sample frames (40 ms) of s16le mono 16 kHz (`static/pcm.js:5` `OUT_RATE = 16000`, `:22` `Downsampler`, `:57` `toS16`, `:66` `Chunker`); the worklet also imports `vad.js` and `gain-calibration.js` (`audio-worklet.js:5-7`), processor name `table-capture` (`:55`). Transport: binary WebSocket `/table/<NN>/ws?t=<token>` (`table.js:464-465`), server `surfaces/inscribe_workshop/app.py:219-239` -> `room.py:261-265` `Table.on_pcm` -> `audio.py:40-46` `open_table_session` -> `shared.stt.open_stt`. Client backlog while the socket is down: 250 frames = 10 s, oldest dropped (`table.js:56`, `:440-444`), drained unpaced on reconnect (`:479`). Off by default: `surfaces/inscribe_workshop/__main__.py:157-159` builds `Room` without `stt_config`. |
| P5 | "No silent switch to a local STT engine (ADR 0003)" | **partly** | ADR 0003 is superseded by ADR 0028 (`docs/adr/README.md:16`); the rule "never by fallback" holds in ADR 0028 (`docs/adr/0028-open-stt-engine-seam.md:25-26`, `:39-40`). |
| P6 | late transcription "after reconnect" is possible | **partly** | In-process seam is realtime only: `shared/stt.py:106-117` `SttAudioSession.send_pcm(pcm16k)` / `flush(timeout_s=2.0)` / `events()`; `open_stt` `:252-269` accepts only its one default engine name (`:261-262`) and an injected engine callable (`:263`). No batch call exists. No pacing in code: the engine module's `CHUNK_S = 0.1 # paced in real time` (`:34`) is unused; `send_pcm` `:263-267` has no throttle; reconnect flush `shared/stt_inprocess.py:243-261` sends back-to-back. Server buffer cap `BUFFER_S = 10.0` (`stt_inprocess.py:42`), overflow counted in `dropped_bytes` (`:195-201`). Whether the vendor's realtime API accepts faster-than-realtime audio is not decided by any code here. |
| P7 | "existing notify hook / log event" | **partly** (no notify hook) | No `notify_operator` / notify hook exists (grep: only `Condition.notify*`). The log event path exists: `shared/blocks.py:63` `BlockContext.trace(event, fields)`, wired by `shared/session_runtime.py:64`, `:165`; sink `shared/events.py:111-159` `EventLog.record`, which keeps only allow-listed fields: numeric `:58-69` (includes `duration_s`, `count`), token `:73-81`; event name must match `TOKEN_RE` `:87` (`[A-Za-z0-9_-]{1,32}`). Operator-facing status: `StatusIntent` severity `info/warning/error` (`surfaces/contract/models.py:584-588`). |
| P8 | "durable per-instance store (SQLite)" | new | Only SQLite use today: `scripts/messung-prompt-wiederholung.py:23`, `:54` (read-only URI). Block state today is JSON via `shared/modules.py:58-98` `StateStore` (atomic `os.replace`, `flock` in `update`). |
| P9 | "`delete_after` ... a scheduled job" | new | No `delete_after`, no scheduler (no cron/apscheduler/timer units). Periodic work today: asyncio lifespan tasks (`surfaces/contract/app.py:128-135`, `surfaces/operator/app.py:40-46`). `[instance] expires` is parsed (`shared/instance.py:42`, `:97`) but read nowhere (grep `\.expires`: no hit). |
| P10 | "CORS allow-list from instance config" | **holds** (mechanism) | `fastapi.middleware.cors.CORSMiddleware` added only when origins are passed: `surfaces/contract/app.py:148-154`, `surfaces/operator/app.py:58-64`. |
| P11 | "password-protected staff view" | new (mechanism exists) | Operator console: Bearer token, `surfaces/operator/app.py:66-74`; constant-time compare `surfaces/operator/auth.py:18-27` `check_token`. Secrets are env-variable names in `[secrets]`, `shared/instance.py:27` `ENV_NAME = ^[A-Z][A-Z0-9_]{2,63}$`, checked `:83-84`. |
| P12 | "a recorded 3-minute sample" | **refuted** (none is 3 min) | Only committed audio: `demo/acceptance/clips/de-parl-01.opus` 166.51 s, `-02` 141.12 s, `-03` 152.08 s (ffprobe), German, mono 16 kHz Opus 24 kbit/s; each with `<id>.ref.txt`, one sentence per line. Provenance `demo/acceptance/clips/SOURCES.md`: VoxPopuli, CC0 1.0. `de-parl-01` + first 13.49 s of `de-parl-02` = 180.00 s. |
| P13 | "fixture server" / fixture STT engine | **partly** | No in-process engine emits text from audio. `surfaces/inscribe_production/design_gate.py:50-70` `FixtureEngine` recognises nothing; test fakes `tests/test_stt_inprocess.py:57-96`, `tests/test_inscribe_workshop_audio.py:36-64` emit only pushed events; `deploy/replay_stt.py` replays a JSONL over SSE and ignores audio (selected by `STT_ENGINE=replay`, `deploy/stt_engine.py:92-104`). |
| P14 | blocks call a model | **holds** | Port `shared/llm.py:17-18` `LlmPort.complete(system, user, *, timeout_s=60) -> str`, handed in as `ctx.llm`; `None` without a key. Provider: `gateway/block_host_wiring.py:85-104` `InfomaniakLlm(client=None, *, model=None, schema=None)`, `schema_name="condense"` fixed at `:99`; `default_llm_for` `:107-112` returns it only for `"condense"` and only when `INFOMANIAK_API_KEY` is set (`gateway/infomaniak_chat.py:76-78`); base URL override `COTHINKER_INFOMANIAK_BASE` (`:39`, `:71-73`); model `CONDENSE_MODEL` `block_host_wiring.py:67`. Tests without key: `FakeLlm` `blocks/condense/tests/test_condense.py:20`; `llm_for` receives the package id (`shared/session_runtime.py:151-163`). `surfaces/` may not import `gateway` (`tests/test_import_boundaries.py:93-104`). |

## 2. Code seams the design builds on

| seam | `file:line` |
|---|---|
| block protocol, context | `shared/blocks.py:52-79`; `EVENT_KINDS` `:28-30` |
| block id -> package (`x-y` -> `blocks.x_y`), `make_block()` | `shared/block_registry.py:8-37` |
| one runtime per session, built directly by non-meeting templates | `shared/session_runtime.py:8-24`, `:70-111`; extra block config `:67`, `:84-85`; `act` `:247-256`; `advance` `:231-237`; phase intent id `phase:bar` `:45` |
| phases may advance to any phase id | `shared/phases.py:70-76` |
| template TOML; `[[blocks]]` extra keys become config | `shared/templates.py:17-19` (api 1, core rules, top keys), `:65-133` `load_template`, `:98`; instance override `:136-143` `merged_block_config` (shallow, instance wins) |
| instance `[blocks.<id>]` table | `shared/instance.py:54-55`; check CLI `:131-139` (`python3 -m shared.instance check <dir>`) |
| view intent kinds (closed set) | `shared/surface.py:21-41`; action kinds `:43-45` |
| contract app builder, player protocol | `surfaces/contract/app.py:112-227` (`player.snapshot`, `subscribe`, `unsubscribe`, `run`; `/snapshot` `:156`, `/events` `:206`, `/actions` `:167`) |
| contract models | `surfaces/contract/models.py:447` `StageStateSnapshot`, `:759` `ViewIntent` union, `:941` `UserAction` union, `:584` `StatusIntent`, `:896` `EditAction`, `:879` `ChooseAction`, `:902` `TapAction` |
| spec generation and drift check | `surfaces/contract/generate_spec.py:33` `EXTRA_MODELS`, `:36-44`, `:110-119`; tests `tests/test_surface_contract_spec.py:33-47` |
| fixture scenarios | `surfaces/contract/fixtures/__init__.py:29-33` `load_scenario` |
| choice list block (pattern for an action-driven block) | `blocks/choice_list/__init__.py:45-56`, `:145-169` |
| live-transcript block (consumes `utterance`) | `blocks/live_transcript/__init__.py:60-113` |
| headless server thread for tests | `surfaces/contract/check.py:77-94` `_ServerThread`, static `_StaticServerThread` |
| Playwright fixtures | `surfaces/room_display/tests/conftest.py:42-61`; skip pattern `surfaces/inscribe_production/tests/conftest.py:40-51` (`pytest.importorskip("playwright.sync_api")`); fake capture device `surfaces/inscribe_production/design_gate.py:90-91` |
| IndexedDB precedent | `surfaces/inscribe_production/static/chat.js:824-839` (`indexedDB.open('it_audio_puffer', 1)`) |
| `set_offline` precedent | none (grep) |
| hex-colour scanner over every `surfaces/**/*.css` | `surfaces/design/tests/test_no_hardcoded_colors.py:5`, `:71`, `:84`; tokens build `python -m surfaces.design.build --out-dir surfaces/<name>` (`:45`) |
| every component dir needs `tests/test_*.py` | `tests/test_components_have_tests.py:24-28`, `:91`; templates may hold no `*.py` (`tests/test_inscribe_production_extensions.py:84-85`), so template tests live in `tests/` and the template joins `ALLOWLIST` (precedent `templates/meet-dev`, commit `0d5f0060`) |
| audio seconds per byte | `BYTES_PER_S = 32000` in the in-process engine module (`:33`, the module `SttEvent` comes from); `shared/stt_inprocess.py:61-73` `AudioClock.add` |

## 3. Audio on disk today (privacy baseline)

| writer | default | `file:line` |
|---|---|---|
| in-process STT (`shared/stt*.py`), `inscribe_workshop` | never writes audio | `surfaces/inscribe_workshop/room.py:579` writes only `raw.jsonl` |
| `stt_server` debug WAV | off (`--debug_audio`) | `stt/fundusapps/stt_server/sr.py:280-290`, `args.py:96` |
| `whisper_backend` debug WAV | off (`--debug_audio`) | `stt/fundusapps/stt_server/backends/whisper_backend.py:94`, `:125-132` |
| `bbb_tap` `WavRecorder` | on while the tap runs; not used by this design | `stt/fundusapps/bbb_tap/pcm.py:40-55` |

## 4. Tests and CI

| fact | `file:line` |
|---|---|
| suite command | `python3 -m pytest -q` (D12); `pyproject.toml:4` testpaths `tests blocks modules templates surfaces`, `--import-mode=importlib` |
| CI installs Chromium | `.github/workflows/tests.yml:17` |
| CI installs no ffmpeg explicitly | `.github/workflows/tests.yml:13-17` (no `ffmpeg` line) |
| stt suite runs separately | `.github/workflows/tests.yml:26`, `stt/pytest.ini` |
| ADR 0022 levels | `docs/adr/0022-four-test-levels-tests-live-with-the-code.md:21-24` (L1 `<component>/tests/`, L2 `tests/contract/<api>/`, L3 template run, L4 `demo/acceptance/`) |
| next free ADR number | `0034` (`docs/adr/` has 0001-0033 except 0030, which is open PR #320) |
