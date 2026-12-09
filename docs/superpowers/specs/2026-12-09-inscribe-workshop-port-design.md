# InScribe Workshop — port the seat phone, table desk and overview desk 1:1 at every checkpoint (design)

- **Issue:** #383. The sign-off #81 follows it.
- **Measurements:** `2026-12-09-inscribe-workshop-port-measurements.md`, cited as M§n; IDs L-, G-, K-, R- are defined
  there.
- **Plan:** `docs/superpowers/plans/2026-12-09-inscribe-workshop-port.md`.

## 1. Problem

The sign-off comparison so far used one state per cue and the example instance's content. A lost element and a
different text looked the same on the sheet. The measurements separate the causes. Most of what looked like a port
loss is not one:

1. **Page code is nearly 1:1** (M§2, M§3).
   - The phone, table-desk and overview-desk pages handle the same message types with the same render code.
   - The remaining code hunks are later fixes of the previous implementation (G-1, G-2, G-6, G-7, G-10), one skin
     rule lost in the port (L-1) and the static cue sheet (L-2).
2. **The five "already seen" differences are content or capture conditions** (M§7).
   - The cue-2/4 words and sentences, and the number of role facts, are content (K-9, K-5).
   - The desk tiles appear because the reference run's real phones held the seats, so the reference desk frames show
     "seat already taken" (R-2).
   - The new cue 8 is the reference `8-graph`, not cue 8 (R-5).
3. **The real port losses sit on the server** (M§4).
   - The surface never sends the live transcript (`words`, `words_confirmed`), although every final passes
     through `Room.feed_final` (L-3).
   - `wire.py` forwards neither the confirmed terms nor `role_prompt`, although the blocks emit them (L-5, L-7).
   - The phone's `pick`, `turn_speak` and `turn_done` are dropped (L-8).
   - The desk hello and `desk_state` lack fields that have a source (L-6, L-9).
4. **Fifteen phone checkpoints and sixteen overview-desk checkpoints cannot be reached** by any declared state
   (M§8). Several existing states also show a later sub-state than their name says (R-3, R-5).
5. **The comparison itself differs from the reference capture** (R-1, R-4, R-6):
   - viewport and density;
   - table count and phones present;
   - no capture of the inner scroll container;
   - the overview desk is not drawn.

## 2. Single source of truth per concern

| concern | source of truth | where it lives |
|---|---|---|
| Flow and content per state (which states exist, what each shows, order of steps) | the previous page at 2da3bf02, plus the previous server's messages for that state | read-only reference material; numbers copied into M§4, M§6 |
| Later fixes the port already carries (G-1, G-2, G-6, G-7, G-10) | kept as they are until the maintainer decides (smaller, reversible) | gate list |
| Look (colour, type, spacing) | `surfaces/design/tokens.yaml` (ADR 0023, amended by ADR 0033) | the token CSS; for the phone today the skin `stage/static/workshop/workshop.css` (G-9) |
| Event wording and event data (roles, questions, setting questions, strings, room-mode words, cue sheet, timer minutes) | instance content | private for the reference instance, invented for the example |
| The state of the room at a checkpoint (who is seated, which turn, what was said) | a declared state in `surfaces/inscribe_workshop/states.toml` (actions) plus the instance's fixtures (payloads, speech) | public actions; private or invented payloads |
| Which messages a phone or desk must receive at a checkpoint | the message types of the reference run per checkpoint (M§4.1), minus the gated types | a public test fixture of type names only (no content) |

## 3. ADR check

- **ADR 0011 / 0018** (one template, two formats; product names; port reproduces the last state 1:1; no dual
  structure).
  - This work is the 1:1 reproduction that ADR 0018 asks for.
  - Each port-back replaces the old path in the same change. No flag, no fallback.
  - One exception has a reason: the overview-desk cue sheet. Its static template file stays the default when an
    instance ships no cue sheet, the same way `strings.js` has a template master and instance overrides. That is a
    default, not a second path.
- **ADR 0015** (public repo, private instances).
  - The reference instance's content, the reference renders and the side-by-side sheets stay private.
  - The plan writes the override into the private instance repository only, at a placeholder path.
  - Public tests use invented data.
- **ADR 0019** (surface contract; fixture mode with invented data).
  - The new message routes are existing intent kinds, forwarded by the surface.
  - No new field is invented: each routed payload is the block's own payload or the original's message shape, which
    the page already reads.
  - The speech fixture is instance data in the same spirit as the fixture scenario.
  - `ANNAHME:` the contract files (`surfaces/contract/`) do not list the workshop phone's wire messages. Verify. If
    they do, the new message types get a contract entry in the same change.
- **ADR 0022** (test levels).
  - New tests are level 1, next to the code (`surfaces/inscribe_workshop/tests/`, `tests/test_render_inscribe_workshop.py`).
  - None touches the network.
- **ADR 0023 / ADR 0033** (tokens, dark default).
  - The token look is the one intended difference, and it is not reverted.
  - **Conflict to name:** the seat phone does not load the token CSS. Its look comes from the skin `workshop.css`
    with its own palette (M§2.1, G-9). That contradicts AGENTS.md rule 11.
  - Fixing it is look work outside a 1:1 flow port, so it goes on the gate list, not into this plan.
  - ADR 0033's status line in this repository reads "proposed" while ADR 0023 says "amended by ADR 0033". This is
    named, not changed.
- **No ADR is written or changed.**
  - The choice of how the comparison gets the same state (§4) is tooling inside the design gate, not an
    architecture decision.
  - The new state keys are additive to an existing surface file.

## 4. How the new side gets the same content and the same state

### Approaches

**(a) Drive the new surface through its own launcher, with a private instance override and a state script (chosen).**
- Every checkpoint is a declared state in `states.toml`.
- The setup runs an ordered list of actions through the existing `Room` APIs (intro taps, interview turns, picks,
  speech, speak-queue taps).
- The instance supplies the payloads blocks would produce from a language model: its fixture scenario for cues 5-9,
  plus a new speech fixture for the scripted lines.
- The pages then receive exactly what `wire.py`, `room.py` and `desk.py` produce today. The comparison therefore
  shows the server-side port losses, which are most of the real gap (M§4).

**(b) Replay the recorded frames into the new pages.**
- The recorded JSON frames are complete, and the envelope is the same as `wire.py`'s (M§4.1). A replay into the new
  phone page would work without translation.
- It is rejected as the primary path because it bypasses `wire.py` and the blocks. It would show the page code as
  1:1, which the measurements already prove, and hide every server-side loss.
- It also cannot serve the table desk: none of its sockets was recorded (M§4.1).

**(c) Mix.** Rejected: the replay half adds a second runtime path for no new information (YAGNI).

**How #382 does it, and why that does not carry over.**
- #382's draft replays recorded payloads into the wall. That fits the wall: its input is polled state documents
  (whole-state JSON per poll). Replaying a poll is the same as having the state.
- Phones and desks get a push stream of incremental messages, which `wire.py` derives from block intents. Their
  "state at a checkpoint" is the whole history, and what we must test is the derivation.

**What is reused from the reference run.**
- Its message types per checkpoint, as type names only. They become a public test oracle (§6): "this state delivers
  at least these message types".
- Its recorded payloads, as the private source the build transcribes into the private fixtures.

### 4.1 State script (`states.toml`)

New optional keys on `[setup.<state>]`, all additive. Existing keys keep their meaning.

| key | value | effect (existing API) |
|---|---|---|
| `checkpoint` | reference checkpoint name | the checkpoint this state is compared with; default: the state name without its `phone-`/`desk-`/`god-` prefix |
| `scenario_upto` | cue id | play the instance fixture scenario only up to this cue (default: `phase`). States `5`, `6`, `8` use the previous cue, so the W-answers, the poster and the feedback data are not there yet (R-5) |
| `script` | array of action tables, run in order after the phase move | see below |
| `others` | adds `"held"` | every seat of every comparison table is held by an in-process phone with the mic allowed, the driver seat included for `page = "desk"` (the desk frames then draw "seat taken", R-2), the driver seat excluded for a phone |
| `mic` | `"allow"` (existing), adds `"pending"` | `"pending"`: the in-process seats do not grant the microphone (the reference `0b-login`); otherwise they do, as today. The renderer keeps tapping the page's own button for `"allow"` |
| `frames` | `"off"` | the table desk is opened with `&on=`: no seat frame logs in (the reference `0`, `0b-open`) |

A section `[compare.<state>]` holds keys that are merged over a state's setup **only** under `--compare`. It is
used for the signed-off `god-*` states: their own setup, and with it their reference, stays unchanged, while the
comparison render runs them under the reference conditions (seats held, and the fixture withheld at 5, 6 and 8).

Actions of `script` (each one call, no new runtime):

| action | example | call |
|---|---|---|
| intro tap | `{intro = 2, op = "speak"}` / `"done"` | `Room.vorstellen_tap(nn, 2, "vorstellen_speak"/"vorstellen_done")` |
| interview turn | `{turn = "start"}` / `"done"` | `Room.act_table(nn, UserAction("turn:control", "tap", "operator", {"op": …}))` |
| pick | `{pick = 1}` (1-based option) | `Room.act_table(nn, UserAction("questions:round", "tap", "operator", {"op": "pick", …}))` |
| speech | `{say = "<fixture key>"}` | every entry of the speech fixture under that key, in order (§4.2) |
| speak-queue tap | `{speak = 3, op = "request"}` / `"done"` | `Room.speak_tap(nn, 3, "speak_request"/"speak_done")` |

- The action vocabulary is generic. The words spoken come from the instance.
- An unknown action or key is an error (exit 2 from the launcher, a `ValueError` in tests), never ignored.
- **Today's `turn = "start"/"answer"`** is expressed as `script` actions in the same change, and the `turn` key is
  removed (ADR 0018: no dual structure).
- `others = "connected"` and `"desk"` stay for the existing states.

### 4.2 Speech fixture (instance data)

File `fixtures/workshop-speech.json` in the instance:

```json
{"<key>": [{"table": "01", "seat": 2, "final": {"text": "...", "...": "..."}},
           {"table": "01", "intent": {"id": "terms:board", "payload": {}}},
           {"table": "01", "block_output": {"from": "capture-bullets", "kind": "bullet", "...": "..."}}]}
```

Each entry uses one of three entry points:
- `final`: goes through `Room.feed_final` (the one speech entry point; the block chain runs).
- `intent`: goes through `Room.inject`.
- `block_output`: goes through `Table.handle_block_output`.

Why three:
- The previous run used deterministic stand-ins for the note and term models. Where a block needs a model to turn a
  line into notes or terms, the fixture carries the block's output instead.
- A `final` alone yields the live transcript (L-3) and `capture-terms`' captured words. Word extraction runs without
  a model (`blocks/capture_terms/__init__.py:135-139`).
- Confirmed terms and the interview notes come from model output. The fixture carries them as a `words-confirmed`
  intent and a `capture-bullets` `block_output`.

Where it lives:
- The file is read by a new module in this surface (`surfaces/inscribe_workshop/speech_fixture.py`).
- It does not extend `surfaces/external_display/scenario.py`. That loader belongs to the display surface (#382),
  whitelists its intent ids for the wall, and models per-cue snapshots, not ordered speech.
- The example instance gets an invented speech fixture of the same shape.
- The private instance gets one transcribed from the reference run's scripted lines and recorded outputs.

### 4.3 Comparison conditions (R-1, R-2, R-6)

`--compare` makes the renderer run under the reference capture conditions:
- tables `01`-`08`, from `--tables`;
- every seat held from `0b-login` on, declared by the states themselves (`others = "held"`) and, for the signed-off
  god states, by `[compare.<state>]`;
- the reference viewports:
  - phone 390x844 at device scale factor 2;
  - table desk 1440x900;
  - overview desk 1920x1080;
  - feedback 390x844 at device scale factor 2.

The phone is rendered once per seat 1-5 (the `seat` of the state replaced), matching the reference variants.

The desk at `0` and `0b-open` is opened with `&on=`, as the reference URL was: frames blank, nobody logged in.
An empty `on=` logs no seat in (`desk.js:44-48`).

The god states that have signed-off references (`god-0` … `god-9`) are **not changed**. Under `--compare` their
`[compare.<state>]` keys apply, and they are rendered into the sheet directory only. Their reference PNG is never
touched.

### 4.4 Capturing the inner scroll container (R-4)

For each phone state the renderer writes two images:
- **`viewport`**: the screen as the reference shows it.
- **`scroll`**: the full content of `#page-scroll`, stitched. The renderer reads `scrollHeight` and `clientHeight`,
  sets `scrollTop` to each offset of `scroll_offsets(scrollHeight, clientHeight)`, takes a viewport screenshot at
  each, and stacks them with Pillow; the last tile is cropped to the remainder.

The viewport is never resized, because a resize re-runs `fitPanelToScreen` and changes the scale (M§10). The
reference side has only the viewport. The sheet shows original | new viewport | new scroll. For the prologue
(`6-fertig`), `pairs.json` also records the drawn prologue text (DOM) next to the text the reference run's
`scene_state` frame carried, so a missing line is visible even below the fold.

### 4.5 Sheets and `pairs.json`

`--old <reference dir>` (the private reference renders plus their `manifest.json`):
- After rendering, pair every reference render of surface `phone`, `desk`, `gp-desk` and `feedback` with the new
  render of the same surface, checkpoint and variant.
- Write `<surface>__<checkpoint>__<variant>.png`:
  - original left, new right, same height;
  - a header line with surface, checkpoint, variant, both viewports and the new state name.
- Write `pairs.json`:
  - every pair;
  - every reference render without a partner, with its reason. Reasons: no declared state for the checkpoint; the
    state is gated, with its G-id; no counterpart surface (the feedback page, G-19).
- Exit 1 when a reference render of `phone`, `desk` or `gp-desk` has no partner. A missing feedback partner is
  listed, not fatal, while G-19 is open.
- Other surfaces (`wall`, `floor`, `room`, `results`) belong to #381/#382. They are counted in `pairs.json` as "out of
  scope" and never fail the run.

Sheets go to a directory outside the repository (default under the system temp directory), are attached to #383,
and are never committed.

**Why no new module for the sheet.**
- The renderer `tools/design_gate/render_inscribe_workshop.py` already has the browser, the launcher wiring and the
  contact sheet. The composer is about 40 lines of Pillow added to it.
- #382 adds a composer of its own to `render_external_display.py`. Sharing one belongs after both merge (noted on the
  gate list as a follow-up, not done here, to avoid a cross-PR dependency).

## 5. Port-backs (code changes)

Each change is test-first, with a test on invented data that fails today.

| id | change | file(s) |
|---|---|---|
| L-1 | restore `border-top: 0` on `.speak-queue, body[data-step] .speak-queue` | `stage/static/workshop/workshop.css` |
| L-2 | serve `/desk/cue-sheet-data.js` and `/table/NN/cue-sheet-data.js` built from the instance's `content/cue-sheet.json` (`export const CUE_SHEET = …;`); the static file stays the template default | `surfaces/inscribe_workshop/app.py`, `strings.py` (one builder next to the strings builder) |
| L-3 | `Room.feed_final` sends the live transcript relay to the table: `words` `{person, text, final: true, filtered: false, utt_id}`, then `words_confirmed` `{person, text, utt_id}` (the original shapes) | `room.py` |
| L-5 | `WIRE` rule: the `capture-terms` intent `words-confirmed` → `terms` `{terms: [{term, persons}]}` | `wire.py` |
| L-6 | phone hello and desk hello replay the last `turn`, `questions` and `picked` of the interview; desk hello also sends `release` when a poster exists. A desk `view_state` is not sent: no desk page reads it | `room.py`, `desk.py` |
| L-7 | per-seat route `role_prompt:<person>` → `role_prompt` to that seat's socket (like `role_finding_card:`) | `wire.py`, `room.py` |
| L-8 | `Table.on_text` handles `pick` and `swipe` (asker), and `turn_start`, `turn_speak` and `turn_done`, as `UserAction`s to the interview-round block | `room.py` |
| L-9 | `desk_state` fills `vorstellen` (with the per-person word-count line), `speaking_seat` during the interview, `interview_t0` and `poster` (`status = "ok"` and title) from what the table has seen | `desk.py`, `wire.py`, `room.py` |

`words_history` is not ported: the overview desk ignores it (M§4.2), so there is no L-4. The `words` and `terms`
mappings carry the original message fields the page reads (`table-state.js:997-1000,1050-1053`, `gp-desk.js:953-971`).
Every rule maps fields on the server side; no page changes.

## 6. Tests

- **Level 1, surface** (`surfaces/inscribe_workshop/tests/`):
  - one test per L-change, each naming the mutant it kills;
  - the state-script parser (unknown key or action fails);
  - each action calls the right `Room` API;
  - the speech fixture loader (shape errors raise).
- **Message-type oracle** (`surfaces/inscribe_workshop/tests/test_checkpoint_messages.py`):
  - for every declared state, run `setup_state` against the example instance with an in-process driver connection;
  - assert that the set of message types it received contains the expected set from
    `surfaces/inscribe_workshop/tests/checkpoint_messages.toml` (type names per checkpoint from M§4.1, gated types
    removed, invented-data-safe).
  - This is the public proof that the view-intent path delivers what each checkpoint needs.
- **Render wiring** (`tests/test_render_inscribe_workshop.py`):
  - viewports and density per surface;
  - god states rendered under `--compare` only;
  - per-seat phone variants;
  - `scroll_offsets`;
  - stitching;
  - pairing and `pairs.json` reasons;
  - exit code on an unpaired phone/desk/gp-desk render;
  - the desk URL with `&on=` at `0`/`0b-open`.
- **Provenance:** `surfaces/inscribe_workshop/PROVENANCE.toml` sha256 and notes are updated for every touched static
  file. The existing surface test enforces it.

## 7. Private instance override

Written by the build into the private instance repository (placeholder `$PRIVATE_INSTANCE`), on a branch named after
the build card, committed there:
- `instance.toml` gains `[template]` and `[blocks.intro-round]`, `[blocks.interview-round]`, `[blocks.setting-round]`
  and `[blocks.timer]`, transcribed from its own content files;
- `content/strings.override.json`, `content/external-display/strings.json` and `layout.json` for the room-mode words
  and cue table, and `content/cue-sheet.json`;
- `fixtures/one-day.json`, transcribed from the reference run's recorded payloads at cues 5-9;
- `fixtures/workshop-speech.json`, transcribed from the reference run's scripted lines and recorded outputs.

Nothing of it enters this repository. The public plan names no content.

## 8. Error handling

- A state with an unknown key or action, or a speech-fixture key the instance lacks, makes the launcher exit 2 with
  the state and key named. It never renders an empty state.
- A `script` action the room rejects (for example a speak tap outside a step that takes it) raises in the setup. The
  state does not render silently wrong.
- The comparison exits 1 on any unpaired phone, desk or overview-desk reference render. A broken reference manifest
  (missing `png` or `viewport`) exits 2.

## 9. Acceptance (from the issue)

1. One side-by-side sheet per checkpoint and surface:
   - original | new, same content (private instance), same viewport;
   - made with `--compare --old`, attached to #383, never committed.
2. Every element of the reference render is present in the new one (checked against M§6), except items the
   maintainer has accepted from the gate list.
3. Full suite green. Then the sign-off #81.

## 10. Gate list (not implemented; the maintainer decides)

G-1 to G-19 as defined in M§2-M§6, collected at the top of the plan with a one-line recommendation each. Two of them
are surfaces or block work rather than fixes:
- G-19: the feedback page has no counterpart. Build it here or as its own issue?
- G-12 to G-15: `pulse`, the interview `talk_share`, `discussion_eval_clock` and the speech-recognition `status` have
  no emitter in any block. Block work, own issue?
- G-20: terms at cue 8 need `capture-terms` in phase 8 of the template.

## 11. Out of scope

- The wall, floor and room (#382), and the results pages (#381).
- Reverting the token look (ADR 0023/0033).
- Re-styling the phone onto tokens (G-9).
- The desk actions without a handler (G-18).
- Any change to `surfaces/external_display/`, `surfaces/guest_view/` or `tools/design_gate/render_external_display.py`.
