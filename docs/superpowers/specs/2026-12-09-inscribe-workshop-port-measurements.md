# InScribe Workshop — seat phone, table desk, overview desk: port measurements (issue #383)

Companion of `2026-12-09-inscribe-workshop-port-design.md` (same folder) and the plan
`docs/superpowers/plans/2026-12-09-inscribe-workshop-port.md`. Every number here comes from a file that was read
or a command that was run on 2026-12-09; anything not checked is marked `ANNAHME:` with what to verify.

**Sources.** `original:<path>:<line>` cites the previous implementation (private, read-only reference material) at
commit 2da3bf02, the commit the reference renders were made from. Paths without the prefix are this repository at
844a1303. "The reference run" is the run of the previous implementation that produced the reference renders, with
the reference instance's content; its manifest, received websocket frames (`behaviour`) and renders are private and
are summarised here as numbers only. "Example" is `instances/example-workshop/`. Event wording is described, never
quoted.

**Method.** File pairs were diffed after stripping comment-only lines, trailing `//` comments, `/* */` and HTML
comments and normalising whitespace; every remaining hunk was read by hand and its line numbers checked on both
sides. Server messages were counted from the reference run's recorded frames. Renders were inspected visually
(phone seat 1 at all 26 phone checkpoints, table desk and overview desk at all 28, feedback page once — all 28 share
one hash) and against the manifest's DOM probe.

Two readings were confirmed by checking the code:
- **L-1:** the two speak-queue rules have equal specificity, so the later one wins.
  `original:stage/static/workshop/workshop.css:822-823,1317-1318`.
- **The table desk's `on=` parameter:** an empty value logs no seat in, so the frames stay blank.
  `surfaces/inscribe_workshop/static/desk.js:44-48`.

ID scheme used by the design and the plan: **L-n** port loss (to port back), **G-n** deliberate or out-of-scope
difference (gate list, needs the maintainer's yes), **K-n** content difference (disappears when both sides render the
same content), **R-n** capture/reachability gap (comparison tooling).

---

## 1. Capture conditions of the reference renders

| surface | variant(s) | states | viewport | dsf | full_page | PNG | URL shape | DOM probe |
|---|---|---|---|---|---|---|---|---|
| phone | seat1..seat5 (table 01) | 26 each (all checkpoints except `0`, `0b-open`) | 390x844 | 2 | yes | 780x1688 | seat link of table 01 | panel, step, feedbackMode, roomMode, sceneState, goodbye, … |
| table desk | `tisch-01` | 28 | 1440x900 | 1 | no | 1440x900 | `/table/01/desk?t=…` (`&on=` at `0`, `0b-open`) | `iframes`: "blank" at `0`, `0b-open`; "seat_taken (real phones hold the seats)" at the other 26 |
| overview desk | `base` | 28 | 1920x1080 | 1 | no | 1920x1080 | `/table/01/gp-desk.html#01=…&…&10=…` (ten table tokens) | none (28 of 28 null) |
| feedback page | `seat1-phone` | 28, one hash for all | 390x844 | 2 | yes | 780x1688 | `/feedback/?t=…&table=01&seat=1` | status 200 |

- All states have `settle_ok = true` and `injected = false`; no cue was skipped.
- The reference run had **8 tables** with 5 seats each. Table 01 used five real browser phones, and tables 02-08 used
  wire clients that logged in and were driven in lockstep. The overview desk showed 40/40 phones from `0b-login` on.
- The phone PNG height equals the viewport height in every state. The page body has `overflow: hidden`
  (`stage/static/workshop/workshop.css:136`, same rule in the original at :130), and all content scrolls inside
  `#page-scroll` (`workshop.css:145`). A full-page screenshot therefore captures one screen only. Content cut by this
  in the reference renders: the role story at `1`, the prologue text at `6` and `6-fertig`, and the word list at
  `8-graph`.
- Seat hashes: seats 1-5 are identical at `2`, `4`, `7` and `9`, and seat 1 is identical across `1b-speak-P2..P5`.
  Every other phone state differs per seat (role card).
- New renders today (`tools/design_gate/render_inscribe_workshop.py`):
  - one state per cue (12 phone, 12 desk);
  - phone 390x844 at dsf 1 (`:30`), desk 1280x800 (`:31`);
  - overview desk not drawn (`:88` filters `phone-`/`desk-`);
  - 3 tables (`:33`), example instance.
  - **R-1:** viewport, density, table count and instance all differ from the reference capture.

## 2. Page files: seat phone

Loaded by `surfaces/inscribe_workshop/static/table.html`. The skin is `./skin/workshop.css`, served from
`stage/static/workshop/` (`surfaces/inscribe_workshop/app.py:43`, `:202-204`). The phone does not load
`surfaces/design/tokens.css`. The `<link>` and `<script>` lines are identical on both sides.

### 2.1 Differences that change what is drawn or done

| # | original | new | difference | drawn effect | class |
|---|---|---|---|---|---|
| G-1 | `original:workshop/static/table.html:172` | `surfaces/inscribe_workshop/static/table.html:167-168` | now-name `font-size: 32px` becomes `clamp(20px, 9vw, 32px)`, plus `overflow-wrap: normal; word-break: keep-all; hyphens: none` | a long name no longer breaks mid-word (`ANNAHME:` the skin `font:` shorthand at `workshop.css:487,505` wins on size, so only the no-break rules act; verify in a render) | deliberate (a later fix), gate |
| G-2 | `original:workshop/static/table.html:229`, `original:workshop/static/table.js:3049` | `table.html:222`, `table.js:3046-3053` | poster slot `aspect-ratio: 800/1440` becomes `var(--poster-ratio, 800/1440)`, set from the loaded image | whole poster visible at its own ratio, no cover crop (cue 6) | deliberate (a later fix), gate |
| G-3 | `original:workshop/static/table.js` (no branch) | `table.js:1840`, `table-state.js:618-622` (`loginBoardAtStartLock`) | at cue 0b with the start lock held and no `turn` yet, the phone shows the login board | cue 0b shows greeting, mic permission and "n of N connected". `ANNAHME:` the original showed the same board only once a `turn` with state `ready` had arrived (the original hub sent `turn` on hello, `original:workshop/hub.py:3620`). Verify with the `0b`/`0b-login` renders after L-6 | deliberate (data source), gate only if the render differs |
| — | `original:workshop/static/table.js:670` | `table.js:670`, `table-state.js:108-112` (`talkShareForSeat`) | own speaking seconds picked from a per-seat map on the phone | same bars | deliberate (data source), see G-4 |
| G-4 | `original:workshop/hub.py` `_emit_room_talk` (per-seat send) | `surfaces/inscribe_workshop/wire.py:201-218,244` | `feedback_talk_share` is broadcast with every seat's seconds to every phone of the table | nothing drawn differs. Each phone's socket carries all seats' times; the original sent only the phone's own. `ANNAHME:` the map is keyed by seat, the original by person-for-seat — equal only when seat k plays person Pk | other deliberate (privacy shape), gate |
| — | `original:workshop/static/table.js:77-78,211` | `table.js:77-78,211` | local-storage key prefixes renamed | a phone that saw the prologue under the old key sees it once more | scrub, no render effect |
| K-1 | `original:workshop/static/table.html:758` | `table.html:714` | feedback-card logo text: event name becomes "Workshop" | logo line on the non-live feedback card | content (instance strings) |
| K-2 | `original:workshop/static/strings.en.js:10,119,162,220,229,235,313,361,453-454,465` | `surfaces/inscribe_workshop/static/strings.en.js:10,118,161,218,227,233,311,357,447-448,459` (and the same keys in `strings.js`) | frame header, assistant persona name, domain, W-question intro, cue-2 and cue-4 transition sentences are generic in the template | header text, writing-scene wording, cue-5 intro line, cue 2/4 sentences | content: every one is a `strings.js` key that `content/strings.override.json` can set per instance (`surfaces/inscribe_workshop/strings.py:272-285`) |
| K-3 | `original:workshop/static/wall-config.js:128-129` | `wall-config.js:131-132` | goodbye QR targets become example.org | link targets at cue 9 (not drawn as text) | content. `ANNAHME:` not overridable per instance today; verify whether `GOODBYE_QR_ITEMS` can come from instance content, otherwise G-5 |
| L-1 | `original:stage/static/workshop/workshop.css:1318` | `stage/static/workshop/workshop.css:1335` | `border-top: 0` dropped from `.speak-queue, body[data-step] .speak-queue` | a hairline above the speak-queue block in the sort and setting steps (`workshop.css:839-840` now wins). `ANNAHME:` cascade reading, verify in the `5-nach-12` render | port loss |
| G-6 | none | `workshop.css:561` | new `#timer` font rule | timer panel type size | deliberate (a later fix), gate |
| G-7 | none | `workshop.css:741-742` | new `#feedback-record-link` 44 px tap target | second link on the non-live feedback card | deliberate (a later fix), gate |
| — | `original:stage/static/workshop/workshop.css:26,28` | `workshop.css:32,34` | accent read through `var(--ct-accent, …)` | none (a later `:root` at `:883` sets the same values) | look (ADR 0023) |
| — | `original:stage/static/workshop/workshop.css:1289,1291,1338` | `workshop.css:1306,1308,1355` | motion durations through variables | none | look |
| G-8 | `original:workshop/static/wall-config.js:445` | `wall-config.js:446` (+ `termGrowthExtraPx` at `:125-129`) | `TERM_GROWTH_FACTOR` 1.0 becomes 3.0 | wall term sizes, and the overview desk's room-look slider default (`surfaces/inscribe_workshop/static/gp-desk.js:179`); the phone imports the module but does not read the value | deliberate (newer original state), wall scope (#382) — gate, shared file |

Look note (not a port difference): the phone takes its look from the skin `workshop.css`, not from
`surfaces/design/tokens.css`. AGENTS.md rule 11 says a surface takes its look from the tokens only. Retrofitting the
skin is look work, outside the 1:1 flow port. It is listed as G-9 so the maintainer sees it.

### 2.2 Scrub-only hunks (no visual effect)

Counts are raw hunks minus the substantive ones above; they are an upper bound.
- table.html 101
- table.js 517
- table-state.js 162
- views.js 11
- phone-fit.js 3
- speak-queue.js 25
- your-turn.js 35
- motion-values.js 13
- motion-patterns.js 7
- item-diff.js 6
- wall-hint-fit.js 1
- ring.js 3
- timer.js 9
- status-row.js 2
- prologue-make.js 9
- prologue-words.js 3
- setting.js 6
- login-line.js 21
- mic-level.js 5
- room-grid.js 18
- room-look-apply.js 13
- strings.js 146 (18 text hunks = K-2)
- strings.en.js 88 (18 text hunks = K-2)
- wall-config.js 80 (3 substantive = K-3, G-8)
- transcript-strip.js 6

No substantive hunk; raw count not taken (`ANNAHME:` comment-only):
- floor-config.js
- floor-layout.js
- wall-separators.js
- audio-worklet.js
- vad.js
- pcm.js
- gain-calibration.js

### 2.3 Message handling on the phone

- `onHubEvent` and `applyEvent` handle the same message types on both sides: 42 `case` labels, none added or removed
  (`original:workshop/static/table.js:539-680`, `table.js:538-682`).
- The new server sends two types the phone ignores: `seat_status` and `condense` (`wire.py:148,141`). No visual effect.

### 2.4 Wall and floor helpers the phone loads (shared-file hotspot with #382)

| file | pulled in via | used by the phone |
|---|---|---|
| `wall-config.js` | `table.js:37` | `GOODBYE_QR_ITEMS` |
| `wall-separators.js` | `wall-config.js:7` | dependency only |
| `floor-config.js` | `login-line.js:28,202` | `PX_PER_M`, re-export |
| `floor-layout.js` | `floor-config.js:9` | dependency only |
| `login-line.js` | `table.js:36` | `ROLE_COLORS` |
| `wall-hint-fit.js` | `table.js:35` | room-mode word fit |
| `room-grid.js` | `table.js:49` | transition ride canvas |
| `room-look-apply.js` | `table.js:50` | `mergeRoomLook` |

This plan changes none of them. They appear in the plan's shared-files table because #382 may change them.

## 3. Page files: table desk and overview desk

| # | original | new | difference | drawn effect | class |
|---|---|---|---|---|---|
| — | `original:workshop/static/desk.html:21`, `gp-desk.html:9,13` | `desk.html:21`, `gp-desk.html:6,10` | tab title; `lang="de"` becomes `"en"` | none in the render | scrub |
| — | `original:workshop/static/gp-desk.html:62-64` | removed | owner-pill CSS | none (no element uses it on either side) | scrub |
| G-10 | `original:workshop/static/desk.js:304` | `desk.js:303` | a `step` event with a null step clears the remembered step | the desk's read-only `step …` line falls back to the interview rule instead of the stale step during the interview | deliberate (a later fix), gate |
| K-4 | `original:workshop/static/cue-sheet-data.js:14-60` | `cue-sheet-data.js:9-35` | the reference instance's cue sheet (titles, phase names, minutes, per-surface text; 12 rows) replaced by an invented 11-row example; columns renamed | the overview desk's cue list, countdown, drift and planned minutes | content — but the file is **static**, not instance content: **L-2** (§5) is needed so that both sides render the same cue sheet |
| — | `original:workshop/static/gp-desk.js:1527-1528` | `gp-desk.js:1501-1502` | cue-row field `Moderation` renamed `Facilitation` together with the data | none | scrub |
| — | `original:workshop/static/gp-desk.js:260,262` | `gp-desk.js:255,257` | two room-look labels read from strings | none (German identical) | scrub |
| — | `original:workshop/static/gp-desk.js:756-858` | `gp-desk.js:743-844` | alert owner argument | none (not rendered) | scrub |
| G-11 | `original:workshop/hub.py` asset route (`/table/NN/gp-desk.html`, token in fragment only) | `surfaces/inscribe_workshop/app.py:130-163` | the overview desk is `/desk?t=<token>#01=…`; the page request needs a token | none drawn; the comparison must use the new URL | deliberate (data source), gate (security shape) |

Scrub-only hunks:
- desk.html 6
- desk.js 13
- gp-desk.html 41
- gp-desk.js about 232 of 268
- views.js, transcript-strip.js, login-line.js, floor-config.js, room-grid.js: 11, 6, 21, 63, 18

**The "five coloured tiles" (cues 2/4/7 on the table desk).**
- The desk's five frames are phone pages: `desk.js:57-76` (`setFrameSrcs`) and `desk.html:100-121`. They are
  identical on both sides.
- At a transition cue each phone shows its full-screen room-mode overlay (`table.html:305`, `table.js:1472-1474`).
- In the reference run, real phones held the five seats. The original refuses a second socket per seat
  (`original:workshop/hub.py:1976-1979`), so 26 of 28 reference desk frames show the "seat already taken" panel.
  The DOM probe confirms it.
- The new server refuses the same way: `room.py:303-306` sends `view_state {view: "seat_taken", reason: "busy"}`.
- The new design gate opens the desk with `others = "desk"` (`surfaces/inscribe_workshop/states.toml:8`), so the
  frames *are* the seats and draw live panels.
- At cue 6 the new frames show the prologue, not a tile: cue 6 is not a transition cue.
- Classification: **R-2** (capture condition). It is not a port loss and not a content difference.
- `ANNAHME:` with the seats held by other phones, the new desk draws the same "seat taken" frames. Verify with the
  `others = "held"` state of the plan.

## 4. Server side: what the phones and desks receive

### 4.1 Recorded frames per checkpoint (reference run)

Frames are drained per checkpoint, so each row covers the window since the previous checkpoint, including page-open
replays. Counts are received frames.
- Phone: seat 1 of table 01.
- Overview desk: 10 table sockets, so counts are about 10× one table.
- No socket of the table desk was recorded. Its frames were refused (§3).

| checkpoint | phone seat 1 | overview desk |
|---|---|---|
| 0 | — (no phone) | status, questions, release, view_state, turn, speak_queue, room_mode, goodbye, start_lock, seats, words_history 10 each; desk_state 20 |
| 0b-open | — | desk_state 31, desk_control_result 5, room_mode 10, goodbye 10 |
| 0b-login | status/questions/release 5, start_lock 1, view_state 1, seats 5, **turn 1**, room_mode 1, goodbye 1, speak_queue 1 | status/questions/release 41, seats 40, desk_state 40 |
| 0b | status/questions/release 6, seats 5 | seats 40, desk_state 40 |
| 1 | step 1, speak_queue 1, view_state 1, role_finding_card 1, goodbye 1 | step 10, desk_state 30 |
| 1b | step 6, vorstellen_points 1, vorstellen 1 | vorstellen_points 8, vorstellen 8, desk_state 10 |
| 1b-speak-P1..P5 | step 6, status 6, release 6, vorstellen 1-2 | vorstellen 1-2, desk_state 1-4 |
| 2 | room_mode 9, vorstellen 1 | room_mode 90, vorstellen 71, desk_state 82 |
| 3 | step 7, room_mode 1, start_lock 1, speak_queue 1, questions 2, **role_names 5, role_prompt 5**, turn 2, view_state 1 | questions 18, role_names 50, role_prompt 50, turn 18, desk_state 28 |
| 3-ask | picked 1, turn 3, **pulse 23, words 16, words_confirmed 5, talk_share 6**, bullets_live 1, **terms 1** | words 86, words_confirmed 33, talk_share 55, pulse 30, terms 8 |
| 3-picked | talk_share 8, picked 1 | talk_share 64, picked 8 |
| 3-answer | talk_share 16, turn 4, pulse 54, words 31, words_confirmed 10, bullets_live 1, terms 1 | talk_share 128, words 171, words_confirmed 66, pulse 68 |
| 3-listen | pulse 53, talk_share 17, turn 5, bullets_live 2, terms 2, words 16 | talk_share 136, words 86, bullets_live 16, terms 16 |
| 3-terms | talk_share 14, turn 3, pulse 22, words 13, terms 1 | talk_share 112, words 83 |
| 4 | talk_share 10, room_mode 1 | talk_share 80, room_mode 10 |
| 5 | talk_share 4, step 1, speak_queue 1, sort 1, **discussion_eval_clock 1** | step 8, sort 8, discussion_eval_clock 8 |
| 5-nach-12 | **speak_queue 12**, pulse 115, words 47, words_confirmed 16, discussion_eval 12, terms 6, sort 6 | desk_state 108, discussion_eval 54, terms 27 |
| 6 | step 7, room_mode 1, speak_queue 1, turn 1, scene_state 2 | scene_state 16, turn 8 |
| 6-fertig | scene_state 6, mic_off 1 | mic_off 8 |
| 7 | room_mode 1, goodbye 1 | room_mode 10 |
| 8 | step 7, speak_queue 1 | step 14, speak_queue 8 |
| 8-queue | speak_queue 2, feedback_talk_share 29, pulse 111 | speak_queue 16, pulse 111 |
| 8-graph | feedback_talk_share 242, speak_queue 16, setting_hint 1, words 49, feedback_keywords 7, terms 4 | words 392, feedback_keywords 56, speak_queue 128 |
| 9 | goodbye 1 | goodbye 10, desk_control_result 1 |

Values seen in the frames:
- `step`: `role_finding` at 1-2, `null` at 3-4, `sort` at 5, `prologue` at 6-7, `feedback` with `feedback_mode: "live"` at 8-9.
- `room_mode` is `transition` at 2, 4 and 7.
- `speak_queue` has `scope: "room"` from cue 8 on.

The envelope `{type, …payload, seq, t_emit, cause, t_audio_end}` is the same as `wire.py:60-64`.

### 4.2 Original message type vs new sender

| type | original | new | verdict |
|---|---|---|---|
| step, seats, view_state, start_lock, room_mode, goodbye, vorstellen, vorstellen_points, role_names, role_finding_card, sort, setting_hint, setting_check, scene_state, feedback_keywords, feedback_talk_share, bullets_live, desk_control_result | `original:workshop/hub.py` (various) | `wire.py:222-258`, `room.py:272-317`, `desk.py` | sent |
| turn, questions, picked | `original:workshop/hub.py:2240,2604,2541` | `wire.py:236-238` | sent. On hello the original also replays `turn` and `questions` (`original:workshop/hub.py:3476,3620`). The new hello does not (`room.py:313-323`): **L-6** |
| **words**, **words_confirmed** | the live transcript relay, one message per recognised utterance: `words` `{person, text, final, filtered, utt_id}` (`original:workshop/hub.py:5953-5957`), `words_confirmed` `{person, text, utt_id}` (`original:workshop/hub.py:5592`) | nothing is sent. `Room.feed_final` (`room.py:575-582`) stores the final and dispatches it to the blocks only. The `capture-terms` intent `words` is a different thing: a ranked list of captured words (`blocks/capture_terms/__init__.py:152`, `table.py:134-137`) | **L-3** port loss (surface: emit from `feed_final`) |
| words_history (desk hello) | `original:workshop/hub.py:3634` | not sent | no visual effect: the overview desk ignores it on purpose (`surfaces/inscribe_workshop/static/gp-desk.js:972-974`); not ported (L-4 unused) |
| **terms** | `{terms: [{term, persons}]}`, the phone shows terms with at least two persons (`original:workshop/terms.py:697,762`, `surfaces/inscribe_workshop/static/table-state.js:1050-1053`) | no rule. `capture-terms` emits `words-confirmed` `{confirmed: [{word, mentions, persons, confirmed}]}` (`blocks/capture_terms/__init__.py:156`, `table.py:134-140`). `terms:board` (`:193`) is the long format's board mode and needs a language model | **L-5** port loss (map `words-confirmed` to `terms`) |
| terms at cue 8 | `original:workshop/hub.py` (4 frames at `8-graph`) | `capture-terms` is not in phase 8's blocks (`templates/inscribe/template.toml:191`) | **G-20** (template change) |
| **role_prompt** | `original:workshop/hub.py:5245-5464` | no rule; `intro-round` emits `role_prompt:<person>` per seat (`blocks/intro_round/__init__.py:153`); `wire.py:249-252` notes it is per-seat but no route exists | **L-7** port loss |
| pulse | `original:workshop/hub.py:3670,4851` | no emitter in any block | **G-12** (needs block work) |
| talk_share (interview word share) | `original:workshop/hub.py:6684` | no emitter (`speaking-share` emits `talk:feedback` only, `blocks/speaking_share/__init__.py:98`) | **G-13** (needs block work) |
| discussion_eval_clock | `original:workshop/hub.py:2994` | no emitter | **G-14** (needs block work) |
| status (speech-recognition status) | `original:workshop/hub.py:2603,3451,6563-6598` | no emitter | **G-15** (needs block/STT work) |
| speak_queue at cue 5 (table queue) | `original:workshop/hub.py:5013` | `speaker-queue` runs room-wide (`templates/inscribe/template.toml:32-34`); `room.py:587` ignores taps outside step `feedback`; `wire.py:362-365` sends an empty snapshot in sort | **G-16**: a per-table queue at cue 5 changes the block's room-wide semantics or the template |

### 4.3 Phone and desk input the new server drops

`Table.on_text` (`room.py:226-258`) handles these inputs:
- `hello`, `desk_control`, `mic_permission`, `vad`;
- `speak_request`, `speak_done`, `speak_takeover`;
- `vorstellen_speak`, `vorstellen_done`.

It does not handle the following:
- **`pick`** and **`swipe`** (the asker picks or skips a question card, `table.js:1601,1614,1630`), and
  **`turn_start`**, **`turn_speak`** and **`turn_done`** (the turn controls, `table.js:2528,2638,2651`): **L-8**,
  port loss. In the new launcher the interview only moves through `UserAction`s the driver injects
  (`surfaces/inscribe_workshop/__main__.py:105-113`). A real phone tap does nothing.
- `shown` and `client_log`: telemetry, no visual effect, not planned.

### 4.4 Table desk and overview desk

- **Desk hello.**
  - Original (`original:workshop/hub.py:3619-3634`): view_state, turn, speak_queue, room_mode, goodbye, start_lock,
    desk_state, seats, words_history, plus status, questions and release on connect.
  - New (`surfaces/inscribe_workshop/desk.py:179-191`): speak_queue, room_mode, goodbye, start_lock, desk_state,
    seats.
  - Missing: `turn`, `questions`, `view_state` (**L-6**); `status` (G-15); `release` (**L-6**, the poster state on
    reload). `words_history` is ignored by the page (no visual effect).
- **`desk_state`** (`original:workshop/hub.py:4875-4950` vs `desk.py:137-168`, `wire.py:543-567`). The same 28 keys.
  - Constant or empty in the new desk, but with a source in the new blocks (**L-9**, port loss):
    - `vorstellen`: from the intro round's `vorstellen:room` intent, plus the per-person "STT ok (N words)" / "no
      text" line (`original:workshop/hub.py:4274-4290`). The word counts come from the finals.
    - `speaking_seat` during the interview: from `turn`.
    - `interview_t0`: from the turn's start.
    - `poster`: `status = "ok"` and the title from the `poster:<nn>` intent. The overview desk's POSTER badge needs
      `"ok"` (`gp-desk.js:1137-1140`).
    - `stt_tick` (a model call's tick per seat) has no source and stays "·" (part of G-17).
  - Constant, with no source in this repository (**G-17**, gate):
    - `ops`: live health. Only `people` is live (`wire.py:519-540`).
    - `room_look`: all null.
    - `probe_mode`, `demo_active`, `asker_without_phone`, `mic_live`, `pending`, `textfile_errors`,
      `mic_gate.override`.
    - These drive the alerts, the badges and the room-look popup seen at the reference checkpoints
      `1b-speak-P2..P5`, 4, 5, 6 and 8-queue.
- **Desk actions answered `bad_action`** (`desk.py:69-78`):
  - from the table desk: `reset`, `assign_role`, `solo_test`;
  - from the overview desk: `force_start`, `release_seat`, `retry_poster`, `set_probe_mode`, `room_look_set`,
    `room_look_reset`, `cue_reset_scene`.
  - The buttons draw; no reference render depends on pressing them. Listed as **G-18** (functional, outside the
    render comparison).

## 5. Content and data source

| # | concern | original source | new source | gap |
|---|---|---|---|---|
| K-5 | roles (name, object, bio, story, points) | `original:workshop/roles.en.json` | `[[blocks.intro-round.roles]]`, `[[blocks.interview-round.roles]]` in `instance.toml`, plus `content/roles.<lang>.json` (`seats.py:176-185`) | none; the instance must carry them (the private instance's `instance.toml` has no `[template]` or `[blocks.*]` today) |
| K-6 | object icons | `original:workshop/object_icons.json` | `content/object_icons.json` (`seats.py:188-191`), `[blocks.*.icons]` | none |
| K-7 | interview questions (generic + per-role pools) | `original:workshop/questions.en.json` | `[blocks.interview-round.questions]`. `ANNAHME:` the per-role deck shape is read when a top-level `roles` key is present (`blocks/interview_round/flow.py:243`); verify by loading the transcribed deck | none if the ANNAHME holds |
| K-8 | setting questions | `original:workshop/setting_questions.en.json` | `[blocks.setting-round] questions` (`blocks/setting_round/__init__.py:91`) | none |
| K-2 | phone UI strings with event wording | `original:workshop/static/strings*.js` | `content/strings.override.json` (`strings.py:272-285`) | none |
| K-9 | room-mode words, sentences, icons (cues 2, 4, 7) and the cue table that sets room modes | `original:workshop/static/strings*.js` `room.*`, `original:workshop/hub.py:595` | `content/external-display/strings.json`, `layout.json` (`room.py:449-473`, `strings.py:293-323`) | none in code. The private instance needs both files (they are #382's content files too) |
| L-2 | overview-desk cue sheet | `original:workshop/static/cue-sheet-data.js` (static) | `surfaces/inscribe_workshop/static/cue-sheet-data.js` (static, invented). The example ships `content/cue-sheet.json`, which nothing in this surface reads | **port gap in the data source**: the cue sheet must come from the instance so the same content can be shown |
| K-10 | planned minutes | cue sheet | `[blocks.timer] items` (`desk.py:122-127`, `blocks/timer/__init__.py:90-93`). `ANNAHME:` exact keys | instance config |
| K-3 | goodbye QR targets | `original:workshop/static/wall-config.js:128-129` | `wall-config.js:131-132` static | `ANNAHME:` no instance seam; G-5 if none exists |

## 6. Per-checkpoint inventory

Legend:
- **Y**: drawn today.
- **D**: drawn differently (reason given).
- **NR**: not reachable by any declared state today.
- **K**: the difference is content.

### 6.1 Seat phone (seat 1; other seats differ by role only)

| checkpoint | elements of the reference render | new today |
|---|---|---|
| 0b-login | header with cue title and QR icon, role-icon line with seat name, greeting heading, mic-permission text, "n of 5 connected", "mic records only in your turn" note, pinned connect button | D: `phone-0b` is the nearest state, but it shows the count of the in-process seats; K for the name |
| 0b | as above plus a "microphone connected" pill and a "keep this page open" note, no button | D: `phone-0b` has no `mic = "allow"` (`states.toml:22-25`), so the pill is missing (R-3) |
| 1 | header "Your role", name line, heading, long role story (cut by the capture) | D: K-5 (story length); capture cut (R-4) |
| 1b | header, name line, role facts (8 for seat 1), "press Speak" line, Speak button | D: K-5. The reference facts per seat are 8, 7, 8, 9, 8; the example has 4 per role (`instances/example-workshop/instance.toml:41,51,61,71,81`). No cap in code (`table.js:2246-2247`) |
| 1b-speak-P1 | red "microphone · you speak" header, "tap to turn the mic back on" banner, facts, progress bar, Done button | NR |
| 1b-speak-P2..P5 | intro header, banner, facts, disabled "introduced" button (seat 1 identical across P2..P5) | NR |
| 2 | full-screen transition: colour, icon, upper-case word, sentence with a year | D: K-9 (word and sentence are instance strings; the template sentence carries no year) |
| 3 | header "Microphone" with record dot, banner, progress bar, "answer the question" heading, Speak button | D: `phone-3` uses `turn = "answer"` (`states.toml:43-46`), a later step than the reference's "right after Go" (R-3) |
| 3-ask | questions header, name line, bar, "tap the question you ask …" heading, 2 question cards plus an own-question card, hint | NR |
| 3-picked | the same with the chosen question shown, "only one question per round" | NR |
| 3-answer | listening header, question, "speaking now" block, "already spoke" list with role groups and notes | NR; needs L-3 (words), L-5 (terms) |
| 3-listen | as 3-answer, list longer (transcript strip) | NR; needs L-3, L-5 |
| 3-terms | as 3 (round 3) after all five turns, terms per speaker | NR; needs L-5 |
| 4 | full-screen transition (cue-4 word, sentence) | Y with K-9 (sentence) |
| 5 | discussion header, name line, intro question, 7 W-question rows, speaking-time bars (empty), Speak | D: `phone-5` plays the example fixture's W-answers from cue 5 on, so it shows the `5-nach-12` look (R-5) |
| 5-nach-12 | as 5 with answer lines under 5 rows, speaking-time bars | D: K (4 rows answered in the example); the speak-queue hairline L-1 is to be checked here; the queue G-16 |
| 6 | prologue header, name line, grey poster placeholder, "your prologue" heading, text starting | NR: `phone-6` already shows the finished poster (R-5) |
| 6-fertig | poster with title band, title heading, prologue text (cut by the capture) | D: K (poster and text content); G-2 (poster ratio); capture cut (R-4) |
| 7 | full-screen "back in the present" transition | Y |
| 8 | feedback header, name line, empty body, Speak button | D: the example fixture feeds talk share and keywords from cue 8 on, so the new cue 8 looks like `8-graph` (R-5) |
| 8-queue | header with person icon, speaking-time bars, disabled "you are next" | NR |
| 8-graph | banner, speaking-time bars, word list (cut), Speak | D: K (3 words in the example) |
| 9 | goodbye header, two pinned link buttons | Y |

### 6.2 Table desk (1440x900)

Chrome present on both sides in every state:
- table toolbar, control row, assign row, timer line, status line;
- five seat frames with Reload / Log out.

Two differences in the chrome:
- **K-11**: the timer line reads "auto" where the reference reads "manual", with different limits. `ANNAHME:` the
  instance timer config (`desk.py:62` `manual_phases`); verify against the private override.
- The status line shows the start role of the content (K-5).

| checkpoint | frames in the reference | new today |
|---|---|---|
| 0, 0b-open | five blank frames (not logged in) | D: `others = "desk"` logs the frames in (R-2) |
| 0b-login, 0b, 1, 2, 3, 3-ask, 3-picked, 3-answer, 3-listen, 3-terms, 4, 6, 6-fertig, 7 | five "seat already taken" panels with Try again (from 3 on with a role label) | D: live panels (R-2); NR for the sub-states |
| 1b, 1b-speak-P1..P5 | live intro panels; at P1..P5 the speaking seat in a red "you speak" header | 1b: D (R-2, K-5); P1..P5: NR |
| 5, 5-nach-12 | blocked panels with a question block and Speak in blue-headed frames | D (R-2); 5-nach-12 NR |
| 8, 8-queue, 8-graph | five feedback panels with role label and Speak, no bars | D (R-2, R-5); 8-queue and 8-graph NR |
| 9 | five feedback panels | D: the new frames show goodbye panels. `ANNAHME:` the reference frames had not yet been refreshed by the goodbye message when the shot was taken. Verify after R-2 |

### 6.3 Overview desk (1920x1080)

Reference chrome in every state:
- transition buttons, Go, Show, Probe, QR gate, Room look;
- phase label, countdown, wall clock, drift, projected end;
- phones connected, tables red, tables amber;
- cue list (3 rows) with Go, Cue back, restart scene, restart all;
- a grid of **8** table cards: start role, "n/5 present", badge, status, mic-permission line, filter line,
  per-seat talk bars;
- room panel, alerts, speak queue, floor plan.

The signed-off new references (`surfaces/inscribe_workshop/reference/god-*.png`, 12 files) draw the same chrome
with these differences:
- 3 table cards; the other positions read "no table registered" (R-1);
- 0/40 phones in every state (`god-*` states have no `others`, `states.toml:151-209`) (R-6);
- alerts, speak queue and room panel empty.

| checkpoint | reference content | new today |
|---|---|---|
| 0 | countdown, "Go – start arrival", gate closed, 0/40 | Y (R-1 table count, K-4 cue sheet) |
| 0b-open | gate open, empty cards | NR |
| 0b-login, 0b | 40/40, "all on plan", mic-permission lines | NR / D (R-6) |
| 1, 1b | cards "find your role", cue list at 1b | D (R-6, K-4) |
| 1b-speak-P1 | speaking line on table card 1 | NR |
| 1b-speak-P2..P5 | alerts (audio doubled, wrong microphone), red/amber counters | NR; the alerts need G-17 (ops) |
| 2 | "transition running" next to Go, amber alert | D: no alert (G-17) |
| 3 | cards "answering round 2", per-seat bars | D: cards read "Interview", no bars (G-13 talk_share; L-9 speaking seat) |
| 3-ask, 3-picked, 3-answer, 3-listen | room panel with transcript lines and tags | NR; needs L-3 |
| 3-terms | cards "round 3", room panel lines | NR; needs L-3, L-5 |
| 4 | amber tables, "turn without acknowledgement" alerts | D: no alerts (G-17) |
| 5 | cards "setting questions 0/6", amber alerts | D: card text, no alerts (G-17) |
| 5-nach-12 | red/amber counters, room panel with answer lines | NR |
| 6, 6-fertig | cards "prologue ready", DONE and POSTER badges, "table stuck" alerts | D/NR: no badges (L-9 poster), no alerts (G-17) |
| 7 | POSTER badges, transition running | D (L-9) |
| 8 | cards "feedback · poster and prologue on the phones" | D (R-6 counters) |
| 8-queue | speak queue entries, alerts | NR |
| 8-graph | room panel with a feedback line | NR; needs L-3 |
| 9 | countdown "--:--", Go disabled, "last cue reached" | Y (`ANNAHME:` god-9 chrome identical; verify in the sheet) |

### 6.4 Feedback page (390x844, dsf 2)

- **Reference (all 28 checkpoints, one hash):**
  - Elements: a plain title "Table 01 · Seat 1", a Speak button that turns into Done, a status line, "Saved (0)".
  - System font, white ground. The page does not follow the cue.
  - Original server: `original:workshop/feedback_rec.py:177,186`.
    - `GET /feedback/?t=&table=&seat=` and `POST /feedback/upload` with an audio blob.
    - Writes a per-seat audio file plus an index line under the run folder.
    - Maximum 50 MB, one lock (`original:workshop/feedback_rec.py:54,96-105`).
  - Linked from the phone's feedback card (`original:workshop/static/table.js:4007-4009`).
- **New:** no counterpart.
  - No `/feedback/` route, upload endpoint or page in `surfaces/`, `templates/`, `blocks/`, `shared/`, `stage/`
    or `instances/`.
  - The phone link still exists (`table.js:4005-4007`, `table.html:720`, `strings.js:364`) and leads to a 404.
- Classification: **G-19**, a missing surface. It needs the maintainer's yes to build it here or as its own issue.

## 7. Already-seen differences, classified

| seen | class | evidence |
|---|---|---|
| cue 2: the new phone shows another transition word and lacks the year text | content (K-9). The template sentence also carries no year (K-2) | `original:workshop/static/strings.en.js:452-455` vs `instances/example-workshop/content/external-display/layout.json:171` (cue 2 label key) and `strings.json:3-4`; same render path `table.js:1471-1485` |
| cue 4: subtext differs | content (K-9) | `original:workshop/static/strings.en.js:465` vs `instances/example-workshop/content/external-display/strings.json:7`; template `strings.en.js:459` |
| cues 2/4/6/7: five coloured tiles on the new table desk | capture condition (R-2), not content or code. At 6 the frames show the prologue, not a tile | §3. Reference frames were refused ("seat taken"), `original:workshop/hub.py:1976-1979`; new refusal `room.py:303-306`; new gate state `others = "desk"` |
| cue 1b: about 7 role facts vs 4 | content (K-5) | reference roles carry 8, 7, 8, 9, 8 `points`; example 4 each; no cap in `original:workshop/static/table.js:2249-2250` or `table.js:2246-2247` |
| cue 8: original phone nearly empty vs new bars and words | capture state (R-5), not code: the new cue 8 equals the reference `8-graph` | same render path `original:workshop/static/table.js:1327-1337` vs `table.js:1326-1336`; the bars hide while both values are 0 (`table-state.js:687-694`); the example fixture feeds talk share from cue 8 on |

## 8. Reachability of the 28 checkpoints

Today's state keys:
- `phase`, `seat`, `page` (phone / `desk` / `god`);
- `others` (`connected` / `desk`);
- `turn` (`start` / `answer`, turn 1 only);
- `mic` (`allow`; acted on only by the renderer, `render_inscribe_workshop.py:122`).

The instance fixture scenario (`fixtures/one-day.json`) is played up to the phase, and a cue's intents apply from
that cue on (`surfaces/external_display/scenario.py:7-13`, `surfaces/inscribe_workshop/scenario_play.py:13-28`).

| checkpoint | reachable? | needed (existing API) |
|---|---|---|
| 0 | desk, god yes; phone not captured in the reference | desk frames blank: driver seat not logged in, no others (R-2) |
| 0b-open | god ≈ `god-0b` | god without seats |
| 0b-login | phone ≈ `phone-0b` | all five seats logged in, mic of the driver seat pending; god with 40 phones (R-6) |
| 0b | no | mic allowed on every seat (`mic = "allow"` + others) |
| 1, 1b, 2, 4, 7, 9 | yes | — |
| 1b-speak-Pk | no | intro taps: `Room.vorstellen_tap(nn, seat, "vorstellen_speak"/"vorstellen_done")` (`room.py:608-621`), seats before k done |
| 3 | yes (`turn = "start"` is the reference look) | — |
| 3-ask, 3-picked | no | turn n: `turn:control` ops through `Room.act_table` (as `__main__.py:105-113`), pick through `questions:round`, driver seat = asker |
| 3-answer, 3-listen, 3-terms | no | turns 3/4/5 plus speech: `Room.feed_final` (`room.py:575-582`) or the capture blocks' intents; L-3, L-5 for the drawn result. `ANNAHME:` `capture-terms`/`capture-bullets` produce output from `feed_final` without a language model; verify, else the speech fixture carries their outputs as intents |
| 5 | no | the fixture's cue-5 intents must be withheld (a "scenario up to the previous cue" switch) |
| 5-nach-12 | partial | fixture as today; the queue (G-16), clock (G-14) and pulse (G-12) remain gated |
| 6 | no | fixture withheld for cue 6 |
| 6-fertig | yes (`phone-6`) | — |
| 8 | no | fixture withheld for cue 8 |
| 8-queue | no | `Room.speak_tap(nn, seat, "speak_request")` for two seats (`room.py:584-606`) |
| 8-graph | partial | fixture as today |

**Summary.**
- Reachable today with a matching look:
  - phone: 7 of 26;
  - table desk: 0 of 28, because every desk state differs by R-2;
  - overview desk: 12 of 28 (with R-1 and R-6).
- Not reachable without new state keys:
  - 15 phone checkpoints;
  - 16 overview-desk checkpoints.

## 9. Instance shape the launcher reads

Requirements:
- `instance.toml` `[template] name = "inscribe", format = "workshop"` (`surfaces/inscribe_workshop/__main__.py:148-150`).
- `[blocks.<id>]` tables, merged into the template block config (`shared/templates.py:136-141`,
  `shared/instance.py:54`).

The private instance at the rig version has neither `[template]` nor `[blocks.*]`. The launcher refuses it.

| reference content file | new location |
|---|---|
| roles per language | `[[blocks.intro-round.roles]]` (id, short, given, seat_order, object, bio, story, points), `[[blocks.interview-round.roles]]` (id, short, given, seat_order, object), `content/roles.<lang>.json` |
| object icons | `[blocks.intro-round.icons]`, `[blocks.interview-round.icons]`, `content/object_icons.json` |
| questions per language | `[blocks.interview-round.questions]` (K-7) |
| setting questions | `[blocks.setting-round] questions` |
| string overrides | `content/strings.override.json` (keyed by language) |
| room-mode words and cue table | `content/external-display/strings.json`, `layout.json` |
| cue sheet | `content/cue-sheet.json` (read after L-2) and `[blocks.timer]` (K-10) |
| scripted speech of the reference run (lines, expected notes and terms per interview turn; discussion turns; feedback turns) | a speech fixture in the instance (format in the design §5.3) |

## 10. Inner scroll container (capture)

- `#page-scroll` is the one scrolling element (`table.html:322-330`, `workshop.css:145`).
- The prologue lines (`#panel-prologue #prologue-lines`) are not their own scroller (`table.html:227`); they scroll
  with `#page-scroll`.
- Two other inner scrollers exist:
  - `#role-story` (`workshop.css:353`, max 150 px);
  - `#feedback-keywords` (`table.html:778`, max 40 vh).
- `fitPanelToScreen` (`table.js:1785-1822`) shrinks the panel down to a scale of 0.68 to fit one screen. It never
  grows the page.

A full capture therefore needs the height of `#page-scroll`'s content, not of the document.
