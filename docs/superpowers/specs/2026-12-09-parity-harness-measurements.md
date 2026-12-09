# Parity harness (issue #384): measurements

State 2026-12-09, base `main` at `844a1303`. Numbers, identifiers and
`file:line` only; no text of the original content. Trees cited:

- **new**: this repository, paths relative to the repository root.
- **original**: the original workshop build at commit `2da3bf02` (the commit
  the reference renders were made from), cited as `original:<path>:<line>`.
- **original (interview)**: the interview-theater build, the original of the
  InScribe Production group page and monitor, cited as
  `original:interview_theater/<path>:<line>`.
- **rig v2**: the reference rig in the private instance repository (branch
  head `f37cab2`, not its main branch), cited as `rig:<module>:<line>`.
- **recorded run**: the known recorded run of the original made by rig v2.

None of these trees is committed here.

## 1. The recorded run (what "reproduces a known recorded run" is measured against)

| fact | value |
|---|---|
| manifest / behaviour schema | the rig's own `<name>-reference-manifest/1` and `<name>-reference-behaviour/1`; the parity harness does not reuse these names |
| `git_commit` / `git_dirty` | `2da3bf02` / `false` |
| cues | `0, 0b, 1, 1b, 2, 3, 4, 5, 6, 7, 8, 9` (12, all covered) |
| states (PNGs with a manifest record) | 802; errors 0; blocked connections 0; blocked requests 0 |
| states per surface | wall 196, results 336, phone 130, floor 28, room 28, gp-desk 28, feedback 28, desk 28 |
| unreachable views (`unavailable`) | 906: results 896 (per-table pages before release: HTTP 404), phone 10 (no phone joined yet at `0`, `0b-open`) |
| stubbed parts | 14: stt, seat-phones, llm-chat, notes-llm, discussion-eval, wall-themes, embeddings, prologue, table-agent, poster, timing, base-url, nginx, processes |
| `behaviour.jsonl` rows | 871 over 63 checkpoints |
| rows per kind | probe 341, poll 211, ws 158, hub 105, cue_index 28, http 28 |
| main checkpoints (28 rows each, 18 at `0`/`0b-open`) | `0`, `0b-open`, `0b-login`, `0b`, `1`, `1b`, `1b-speak-P1..P5`, `2`, `3`, `3-ask`, `3-picked`, `3-answer`, `3-listen`, `3-terms`, `4`, `5`, `5-nach-12`, `6`, `6-fertig` (29), `7`, `8`, `8-queue`, `8-graph`, `9` |
| sub checkpoints | `3-turn1..5` (8 rows each), `5-turn1..3` (8), `5-turn4..6` (1), `5-turn1..6-live` (2), `8-turn1..9` (1), `8-turn1..9-live` (2) |
| row sources | speech 76; `phone-01-1..5` 52 each; wall 43; wand.json 43; wall crops strip/front/right/back/left 28 each; floor 28; god-page 28; god (ws) 28; control/cue/room_mode/seat_qr_gate/room-look/seats.json 28 each; hub 28; results 28; poster 1 |
| row shape | `{schema, checkpoint, cue, source, kind, t_ms, data}`; ws `data` = list of `{dir, t_ms, raw, json}` (`rig:common.py:264-290`) |
| probe keys, phone | `data, goodbye, intro, login, overlay, picked, prologue, shareBars, speak, speakQueue, text, wList` |
| probe keys, wall crop | `feedback, full, goodbyeItems, groups, hint, newsletterBoxes, persons, posterEls, posters, quoteEls, roomModeColour, roomModeOn, roomModeWord, shareEls, termsWithoutPerson, timers, wListEls, wallPostersAttr, wallText`; full wall adds `edges, rendered, themeAnchors` |
| probe keys, floor | `bigRing, feedbackCircleOn, overlayCount, roomCueIndex, seatMode, seatQrGateOpen, seatQrUrl` |
| expectation report | 59 results: 52 `X-<cue>-<w\|b\|h>-<nn>` + `G-01..07`; pass 51, visual 4 (`X-0-w-02`, `X-0-b-02`, `X-1-b-01`, `X-8-w-03`), not producible 4 (`X-6-w-03`, `X-6-w-04`, `X-6-h-02`, `X-8-w-04`), fail 0 |

## 2. Rig v2 (private instance repository, `reference-rig/`)

### 2.1 Modules reused by the original target (D1)

| module | lines | what the original target reuses (line) |
|---|---|---|
| `common.py` | 326 | `normalise(row)` (204), `VOLATILE_KEYS` (187, 34 keys), `BehaviourLog` (264), `read_behaviour` (291), `check_consistency` (217), `state_record` (78), `prepare_out_dir` (57) |
| `stack.py` | 568 | `start_stack(run, out) -> Stack` (471), `Stack` (357, `.stop()` 377), `apply_sim_env` (141), `PACE` (112), `STUBBED` (52, 14 entries) |
| `drive.py` | 989 | `go_to(room, cue_ids, target)` (180), `Capturer(room, stack, out, behaviour)` (202) with `_settle` (345), `checkpoint(...)` (415), `sample_live` (493); `run_sequence` (772); `RecordingSession` (109) |
| `conductor.py` | 328 | `Conductor(cap, room, stack, behaviour, tables, seat_phones)` (47): `tap_pick` 69, `tap_enroll` 78, `send` 133, `say`/`say_async` 146/158, `q3_round` 221, `tap_speak_queue` 238, `take_mic` 254, `speak_turns` 259, `q5_discussion` 295, `q8_feedback` 311 |
| `seat_phone.py` | 201 | `SeatPhone(url, nn, seat)` (37), `SeatPhones(hub_port, tokens)` (140): `connect`, `allow_mic`, `set_mic`, `control`, `close` |
| `fake_stt.py` | 218 | `ReactiveStt(nn)` (51) with `say(text, *, label, word_s, ...)` (124); `ReactiveSttServers(tables)` (192); releases words at the pace of the PCM the hub receives |
| `probes.py` | 123 | `WALL_PROBE_JS` (19, reads the page's own `wallDebug` hook), `FLOOR_PROBE_JS` (63), `PHONE_PROBE_JS` (71) |
| `netguard.py` | 74 | `NetGuard(allowed_ports)` (17): `allow`, `install`, `uninstall`, `.blocked` |
| `speech_fixtures.py`, `fake_plan.py`, `fake_infomaniak.py` | 251 / 214 / 121 | content fixtures and deterministic model stand-ins (private: they carry content) |
| `show_bootstrap.py` | 81 | `install()` (66), `ensure_show(path, source_repo)` (48); two environment variables name the show worktree and the repository it is added from; both defaults are hard-coded absolute paths |
| `check_expectations.py` + `expectations.toml` | 1099 / 661 | 52 `[[x]]` entries (48 machine, 4 visual), fields `id, cue, surface, says, check, source, signal, assert`, optional `probe` (28), `reuses` (39), `producible=false` + `evidence` (4); the toml grew from 596 to 661 lines since the brief was written |

### 2.2 Where the original build is hard-wired in rig v2

- Boot: in-process imports of the original hub, wall, results app and
  feedback recorder; `hub._serve_forever` and `DISCUSSION_PULSE_AFTER_S`
  patched (`rig:stack.py:153-255`).
- Cue driving: the operator desk's Go button `.op-cue-go` and the original's
  own design-gate helpers (`GO_ENABLED_JS`, `_cue_index_js`, `Q0_*_JS`)
  (`rig:drive.py:180-200`).
- Selectors: `#enroll-done`, `#questions .card[data-own]`, `.picked`
  (`rig:conductor.py`), `window.__sendControl`, `body.dataset.panel/step`
  (`rig:drive.py:59-86`), `window.wallDebug` / `window.floorDebug`
  (`rig:probes.py`).
- Hub internals read directly: `h.tables`, `t.step`, `t.flow.phase`,
  `t.sockets`, `t.seat_sockets`, `h.cue_index` (`rig:drive.py:727`).
- Table 01 hard-coded (`NN = "01"`) in conductor, drive, probes and the
  checker; the checkpoint list is a fixed cue script (`rig:views.py:25`,
  `rig:drive.py:794`).

Consequence: rig v2's driving code cannot drive another build. The parity
harness reuses it unchanged behind an adapter (the original target), and the
port gets its own adapter.

### 2.3 Rig v2 runs here

| command (run from this worktree, both rig environment variables pointing at a checkout of the original at `2da3bf02`) | result |
|---|---|
| `python3.11 <rig>/render_all.py --out <dir> --until 0b` | `74 states, 0 errors, covered ['0', '0b']`; manifest: 0 blocked connections, 0 blocked requests, `git_commit` `2da3bf02`, `git_dirty` false; states wall 28, results 16, phone 10, floor 4, room 4, gp-desk 4, feedback 4, desk 4 |
| `python3.11 -m pytest -q -p no:cacheprovider <rig>/tests` | `109 passed, 1 warning in 146.92s` (the warning: the `smoke` mark is not registered); 109 `def test_` functions in 8 files, the smoke test (`test_smoke_render_until_0b`) included |

The test command for the private instance repository is therefore
`python3.11 -m pytest -q reference-rig/tests` **with** the rig's two
environment variables set to an existing checkout of the original; the
hard-coded defaults no longer exist on this host.

### 2.4 Reproduction of the recorded run, prefix `0`..`0b` (D5 prototype)

The smoke run above wrote 92 behaviour rows; the recorded run has 92 rows in
the same four checkpoints (18 + 18 + 28 + 28).

| comparison of normalised rows, per checkpoint, as multisets | equal rows |
|---|---|
| `common.normalise` only | 75 / 92 (`0` 16/18, `0b-open` 16/18, `0b-login` 19/28, `0b` 24/28) |
| + tolerance T1 loopback port (`127.0.0.1:<n>` -> `127.0.0.1:PORT` in strings) + T2 order of list items + T3 key `clock` | 83 / 92 |
| + T4 key `phase_t0` + T5 key `device` | **92 / 92** |

What each tolerance covers (measured, not assumed):

| id | key or rule | where it differed | why it is volatile |
|---|---|---|---|
| T1 | loopback port in strings | floor probe `seatQrUrl` (4 rows, 5 URLs each) | every run picks free ports |
| T2 | list order | wall probe `persons`/`rendered` (same 40/48 items, other order); ws frame lists (same frames, other interleaving) | iteration and network interleaving |
| T3 | `clock` | ws `hello` frames | wall clock |
| T4 | `phase_t0` | ws `desk_state` frames | wall clock |
| T5 | `device` | phone `hello` frames | a fresh browser context gets a fresh device id |

Not measured: cues `1`..`9` (a full rig v2 run takes about 14.5 minutes).
Speech pacing, model stand-ins and the prologue may add tolerances there; the
design closes the list (a new tolerance needs an id, a key and a reason).

## 3. The original's surfaces (raw material for the state matrix)

Counts are candidate visible states per surface, from the original's code
branches; the matrix (Part A) settles the final rows.

| surface | renders it | state selectors | candidate states |
|---|---|---|---|
| seat phone | `original:workshop/hub.py:7823` (route), `original:workshop/static/table.html:422-710`, `table.js`, `table-state.js`, `views.js` | `body.dataset.panel` via `showPanel()` (`table.js:1956-1964`): 15 panel ids; `stepOf()` 7 steps; `state.turn.state` 6 values (`hub.py:1082`); `micStatusMode()` 4 (`table-state.js:237`); `controlState()` 4 (`:278-325`); `state.mic` 3 (`:1123`); `boardMicGate()` 4 (`:612`); `#mic-resume` 3 variants (`table.js:1076-1083`); seat-taken reasons 3 (`hub.py:1969`, `:1994`, `:4657`); overlays `roomMode`, `goodbye`, `feedbackMode` (3), `audio`, `micOff`; prologue scene 4 (`table.js:3321-3335`) | about 45 |
| table desk | `original:workshop/hub.py:7828-7831`, `static/desk.js` | layout `SEATS` (`desk.js:~30`), `sizeKey` (`:110`), phase bar (`:168-190`), state header (`:208`), demo banner (`:225`, `:234`), solo (`:236-239`), STT fallback toggle (`:267-271`) | about 12 |
| overview desk | `original:workshop/static/gp-desk.html`, `gp-desk.js` | `trackMicMissing` (`:733`, called `:930`), `alertsFor` (`:741-860`, about 19 alert kinds), `alertLevel` (`:863`), `micGateLineText` (`:1590`), `forceStartVisible` (`:1600`), seat-ring mic badge (`:1087-1103`), `roomChipState` (`:712`), `statusLine` (`:1176`), `prologueStage` (`:1163`), controls (`:2301-2315`), offline bar (`:1968`) | about 30 |
| wall | `original:workshop/wall.py:3286`, `static/wall.js`, `wall-hint-timer.js` | `applyRoomMode` (`wall.js:4527`), hint keys (`wall.py:965-1027`, `CUE_WALL_HINT` 12 entries), `wallEmpty` (`wall.js:3213-3218`), `group-point-empty` (`:2569-2598`), feedback wall (`:1316`), goodbye (`wall.py:2090`), steps band (`wall.js:478`) | about 20 |
| floor | `original:workshop/wall.py:3352`, `static/floor.js`, `floor-markers.js` | `seatDisplayMode` (`floor-markers.js:161`), `seatQrAllowed` (`:201`), `isMicConnected` (`:113`), `isTableComplete` (`:211`), seat QR gate (`floor.js:831`), room mode (`:993`), blackout/testgrid (`:791`, `:803`) | about 10 |
| room | `original:workshop/wall.py:3354`, `static/room.js` | `PROJECTION` (`room.js:20`) vs fit (`:67-78`) | 2 |
| results | `original:workshop/conference_app.py:~813` | redirect (`_root`), gone 410 (`:714`, `:788`), empty gallery (`:474`, `:494`), empty graph (`:546`), per-table 404 (`:192-225`), poster block (`:159`), list empty (`:344`, `:361`) | about 9 |
| feedback | `original:workshop/feedback_rec.py:177-205`, `static/feedback.html` | idle, recording (`:120-122`), uploading (`:83`), saved (`:92`), upload failed (`:95-96`), mic denied (`:106`), unsupported (`:132-133`) | 7 |
| group page (interview) | `original:interview_theater/web_vereint.py:2609` | phase (`:2649-2652`), `chat_vorhanden` (`:2635`), workbench editable (`:2631`), `_wb_inhalt_html` branches (`web.py:3961-3986`), interview mode / buttons (`web_daten.py:2435-2467`) | about 16 |
| monitor + ticker (interview) | `original:interview_theater/web.py:2379`, `:2723` | profile switches (`:2398-2405`), per-group badge (`:2413`), progress (`:2768`), attention (`:2790`), ticker newest / age / status (`:2550-2627`) | about 10 |

The interview-theater rig's own matrix: 9 states (`pre, 1..7, post`) x 21
surfaces = 189 cells, 116 applicable, 73 not applicable; `dashboard` and
`dashboard_ticker` applicable in all 9. Its recorded run: 225 entries,
195 PNGs, no `behaviour.jsonl`, no DOM probe rows.

## 4. The original's tests

| fact | value |
|---|---|
| `.py` files under `original:tests/` | 566 |
| workshop-surface modules in the input list (D8) | 259 |
| of these, present at `2da3bf02` | 252; absent: 7 (`hub_config`, `hub_feedback_keywords_reset`, `wall_q8_cross_table_merge`, `wall_q8_open_page_sync`, `wall_term_growth_367`, `workshop_hub_echo_pairs`, `workshop_login_line_gate_browser`) |
| keyword groups of the 259 | wall 73, workshop 54, hub 24, seat 17, prologue 13, table 12, floor 11, room 11, phone 9, mic 8, feedback 7, gp_desk 6, login 4, role 4, desk 3, interview 2, intro 1 |
| style of the 252 present | script-style checks (`check(...)`/`fails` lists); 1 has a `def test_` function; 80 drive a node harness; 72 use Playwright |
| names shared with this repository's test modules | 1 (`room_talk_time`) |
| the 14 special-case modules | all 14 exist; 13 are in the 259 list, `test_reconnect` is not (it tests the meeting consumer's STT stream, not a workshop surface) |
| the 4 acceptance scenarios (`intro-06-late-joiner`, `live-02-turn-timeout`, `speakers-09-unknown-voice`, `faults-19c-stt-reconnect`) | all four use `driver: consumer` (the meeting consumer, not the workshop hub); keys `id, title, levels, driver, triage, consumer, speakers, track, checkpoints, final`, optional `fault{kind, at_line, times}`; loader `original:tests/acceptance/scenario.py:68`, runner `original:tests/acceptance/runner.py:261` |

Group page / monitor tests in the interview-theater build: 12 monitor/ticker
modules and about 33 group-page modules (names in the design, §8).

## 5. The port (this repository)

| fact | value |
|---|---|
| one process for phone, table desk, overview desk, wall, floor, room | `python3 -m surfaces.inscribe_workshop --run DIR --token T [--tables 01-10] [--port 8770]` (`surfaces/inscribe_workshop/__main__.py:37-52`, `:148-164`); wall/floor/room mounted by `create_display_router(room.display, ...)` (`surfaces/inscribe_workshop/app.py:165-167`) |
| in-process stack driver that already exists | `tools/design_gate/render_inscribe_workshop.py:77-139` (`Room` + uvicorn thread + Playwright) |
| room API used to drive | `Room.advance(to, cause)` (`room.py:492`), `act_table(nn, action, cause)` (`:558`), `feed_final(nn, final)` (`:575`), `speak_tap` (`:584`), `vorstellen_tap` (`:608`); test seams `clock` (`:339`) and `open_stt` (`:343`) |
| desk actions | `Desk.apply(msg, nn)` (`desk.py:226`), handlers (`:69-78`) incl. `cue_advance`, `skip_roles`, `pass_turn`, `room_transition` |
| wire | websocket `/table/{nn}/ws?t=`, envelope `wire.envelope` (`wire.py:60`); server -> phone types in `SURFACE_TYPES` (`:57`) and `WIRE` (`:221-243`); desk `DESK_WIRE` (`:580-583`); client -> server in `room.py:226-258` |
| wall / floor transport | polled JSON (`surfaces/external_display/app.py:186-199`) |
| results | `surfaces/guest_view/app.py:137` renders HTML strings; no server; 5 states in `states.toml` |
| feedback recorder | no surface on `main` (issue #381 adds one) |
| group page / monitor | `surfaces/inscribe_production/app.py:92`, `dashboard.py:213`; launcher `design_gate.Gate` (`design_gate.py:94-142`) |
| existing state lists | `states.toml`: inscribe_workshop 36, external_display 26, inscribe_production 42, guest_view 5 |
| DOM hooks | phone `body[data-view\|data-panel\|data-step\|data-round\|data-mic\|data-wake\|data-audio\|data-picked]` (`static/table.html:4-20`), `window.__gpDesk` (`gp-desk.js:2741`), wall `body.dataset.wallStep/wallEmpty` (`wall.js:292`, `:2181`), production `data-phase`/`data-tab` (`page.py:311`, `:363`) |
| STT seam | `shared.stt.open_stt(cfg, *, <engine builder>=None)` takes a keyword-only engine builder with the surface of `SpeechmaticsStream` (`shared/stt.py:252-268`); `FixtureEngine` exists only in `surfaces/inscribe_production/design_gate.py:50-70` and recognises nothing |
| browser skip idiom | `pytest.importorskip("playwright.sync_api")` + `pytest.skip("chromium unavailable: ...")` (`surfaces/inscribe_production/tests/conftest.py:38-51`) |
| pixel diff | `tools/design_gate/reference_diff.py:131` `diff_images(reference_path, live_path, *, max_diff_pixel_ratio=0.01, aa_tolerance=32, masks=(), diff_image_path=None)` |
| publish check flags | `--repo`, `--private-list`, `--hmac`, `--hmac-generate`, `--skip-detect-secrets`, `--tree`, `--public-only` (`tools/publish_check.py:300-306`) |
| test configuration | test command `python3 -m pytest -q`; `testpaths = tests, blocks, modules, templates, surfaces` (`pyproject.toml:4-5`); Playwright not in root requirements |
| Python | `python3` and `python3.11` are the same 3.11.15 interpreter here, both with fastapi, uvicorn, playwright, Pillow, PyYAML, websockets |
| next free ADR number | 0034 (0030 is taken by an open pull request) |
