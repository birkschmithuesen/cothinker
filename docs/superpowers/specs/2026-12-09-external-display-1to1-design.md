# External display — port the original wall and floor 1:1 at every cue (design)

Issue: #382. Sign-off that follows it: #82. Measurements: `2026-12-09-external-display-1to1-measurements.md`
(same folder; every number below is taken from there). Plan: `docs/superpowers/plans/2026-12-09-external-display-1to1.md`.

## 1. Problem

The comparison of the external display against the previous implementation (private, read-only reference
material) at every cue shows the new wall as a thin band: transition titles shrink to a strip (cues 2, 4, 7),
the timer is missing at cue 5, the theme group with its poster is missing at cue 9, and cue 2's title text
differs. The issue asks to find, file by file, where the port diverged and bring it back, keeping only two
intended changes: the data source (view intents instead of the run folder) and the look from the design
tokens (ADR 0023, amended by ADR 0033). Venue wording stays in instance content. Any other difference needs
the maintainer's yes.

The measurements show that the visible gap has four separate causes, and only one of them is page code:

1. **Geometry and viewport, not code.** The previous wall is one canvas of 11049 x 1050 px made of five
   projector segments (strip 284, front 1635, right 3710, back 1920, left 3500 px; 1000 or 1050 px high),
   rendered 1:1, never scaled to the window. The reference renders show it as the 1920 x 1080 front frame
   (strip + front, the front projector's output), as each segment at its native size (`?wall=<segment>`),
   and as the full panorama. The new wall runs the same canvas code, but the example instance's
   `layout.json` describes a 4500 x 400 px room, and the design gate renders the whole panorama in one
   4500 x 400 viewport. The transition overlay is `position: fixed; inset: 0` with the word at
   `min(16vw, 20vh)` in both implementations, so it fills whatever window it is in: a 1080 px tall window
   on the old side, a 400 px tall one on the new side. That is the "title shrinks to a strip".
2. **Content, not code.** The cue-2 title word, its sentence and its icon come from instance strings
   (`room.<key>`, `<key>Sentence`, `<key>Icon`) and the cue table's `room_mode.label_key`. The old render
   ran with the reference instance's words; the new render ran with the example instance's words. A 1:1
   comparison must render both sides with the same instance content.
3. **Geometry model, one real code divergence.** The previous pages map a wall's metres onto its own
   segment's pixels (the front wall's 8.23 m onto the 1635 px front segment, 198.66 px/m horizontally; the
   other walls 233.3 px/m). The port derives every segment's metres from one room-wide `px_per_m` and
   subtracts the strip as a shift. With the reference geometry the front timer moves 223 px left, the
   front Wi-Fi QR and the two goodbye QR plates move and grow by 17 %, the front start grid changes pitch
   and the front legend inset grows from 358 to 420 px.
4. **Behaviour that differs from the reference state.** The port carries a few hunks of the newer
   original state (term growth, a final overlap pass), one port-only change (hint wrap), a cue-hint table
   moved into the layout (the example layout's cue 9 hint is `feedback` where the previous table says
   `goodbye`). The measurements list each with file:line on both sides. One observed gap is not a code
   divergence: the metre grid still visible in today's design-gate renders at cues 5 and 9 is a cold page
   load caught mid-fade (the grid fades over the 8 s room motion in both implementations; the gate waited
   3 s). The comparison must wait past the longest motion before the screenshot.

## 2. Single source of truth per concern

| Concern | Source of truth | Where it lives |
|---|---|---|
| Behaviour (what is drawn, when, where, how it moves) | the previous page at commit 2da3bf02, the state the reference renders were made from | read-only reference material; cited as `original:<path>:<line>` |
| Later fixes of the previous implementation that the port already carries | kept by default (brief: reversible, smaller); each one that changes the picture is on the gate list | measurements §A |
| Look (colour, type face, spacing) | `surfaces/design/tokens.yaml` (ADR 0023, amended by ADR 0033), instance override in `instances/<name>/look/tokens.yaml` | tokens.css, token-colors.js |
| Venue wording (transition words, sentences, icons, hint lines, goodbye headings) | instance content `content/external-display/strings.json` | private for the reference instance, invented for the example |
| Room geometry (segments, metres, groups, timer spots, doors, stairs, floor) and the cue table | instance content `content/external-display/layout.json` | private for the reference instance, invented for the example |
| Data per cue (seats, terms, themes, posters, timer start) | view intents (`render.py`, `display.py`); for the public goldens an invented fixture scenario (`fixtures/one-day.json`) | example instance |

Per file, the measurements name which original state is the reference (2da3bf02 by default). A hunk the port
took from the newer state (00b3f6f0) stays and is listed on the gate list when it changes the picture.

## 3. ADR check

- ADR 0012 (External Display as its own surface): unchanged. The pages stay a surface that renders view
  intents; nothing here ties it to one format. The design gate applies to the change (sheets, #82).
- ADR 0023 / ADR 0033 (design tokens, dark default): unchanged. Colours and faces stay token-driven. The
  token look differs visibly from the reference renders (ground, ring, sky, role colours, heading face with
  no 800 weight shipped); that is the intended change and is not reverted. Named so the maintainer sees it on
  the sheets, not as a conflict.
- ADR 0015 (public repo, private instances) and AGENTS.md rule 7: the reference geometry numbers, words and
  renders stay private. The public example gets an invented geometry of the same structure; the acceptance
  sheets are made locally against the private instance and attached to the issue, never committed.
- No conflict with an accepted ADR was found. No ADR is written or changed by this work.

## 4. Approaches considered

**A. Fix the example layout only.** Give the example a projector-shaped geometry and re-render. Cheap, but it
leaves the geometry-model divergence (cause 3), the behaviour items (cause 4) and the comparison viewport
(cause 1) in place; the next sheet would still compare a panorama-sized window with a projector window.

**B. Compare on the same data and the same windows, then fix what remains (chosen).** Three parts:

1. A comparison mode in the existing design-gate renderer that opens the new pages in exactly the windows
   the reference rig used (front frame 1920 x 1080, each segment at its native size, the panorama), against
   a given instance, and composes one old | new sheet per cue and segment plus the floor.
2. "Same data": a replay source that serves the payloads the old run recorded at each checkpoint (the
   reference rig logged every poll of the wall state, cue, room mode, seat and control files) to the new
   pages, with the page clock pinned to the checkpoint's time. The new page and the old page then draw from
   identical input, so any remaining difference is the page, the geometry or the look. The view-intent path
   is covered separately by golden tests on `render.py` (public, invented data).
3. Code fixes, test-first, for every drawn difference the measurements list, plus an example layout of the
   same structure as the reference room so the public design gate and goldens show a projector room, not a
   band.

**C. Re-run the old rig and the new display side by side from the same live script.** Closest to a real
show, but it needs both stacks running with speech fakes and gives no guarantee that both sides saw the same
state at the moment of the screenshot. Rejected as the primary path; B's replay gives the guarantee
directly.

## 5. Design

### 5.1 Comparison tool (extends `tools/design_gate/render_external_display.py`)

- `--variants full,strip,front,right,back,left,panorama` (default: today's single page viewport). `full` is a
  1920 x 1080 window on the plain `/wall` page; a segment is `/wall?wall=<segment>` at that segment's own
  size from the instance layout; `panorama` is the canvas size (sum of segment widths x tallest segment),
  screenshot as a full page. Floor: the floor canvas size from the layout. Room: 1920 x 1080. The variant
  viewports are a pure function next to `tools/design_gate/viewport.py:page_viewport`, unit-tested.
- `--replay <recorded-run.jsonl> --checkpoint <name>`: instead of building a runtime, serve the recorded
  payloads through the same `create_app` router with a small display object whose methods return the
  recorded `/wall/state.json` (the old `wand.json` body), `/wall/cue.json`, `/wall/room_mode.json`,
  `/floor/seats.json`, `/wall/control.json`, `/wall/seat_qr_gate.json`, `/wall/room-look.json`. Before
  navigation the page clock is pinned to the checkpoint's recorded time (Playwright clock), so timers show
  the same remaining time. The screenshot waits at least 13 s after load (longer than the longest motion,
  the 12 s cluster transition, and the 8 s grid fade), so a cold load is not caught mid-fade. No existing
  tool serves recorded payloads, hence one new module
  (`tools/design_gate/replay_source.py`); everything else reuses the renderer, the router and Pillow.
- `--old <reference-render-dir>`: after rendering, pair every new PNG with the old one of the same surface,
  checkpoint and variant and write `<surface>-<checkpoint>-<variant>.png` side by side (old left, new right,
  same height, a header line with surface, checkpoint and variant), plus `pairs.json` listing every pair and
  every old render without a new partner (with the reason). Sheets go to a directory outside the repository
  by default; nothing under it is committed.
- The private instance used for the acceptance run is a local directory (layout.json, strings.json, icons,
  look) transcribed from the previous implementation; it is never added to this repository.

**Amended by the maintainer's addendum (2026-12-09, also on #382); where the bullets above differ, this
wins:**

- *Every checkpoint, every view.* The comparison covers all 28 checkpoints of the reference run (measurements
  §D2), each on the wall in seven views (full, strip, front, right, back, left, panorama), the floor and the
  room: 252 sheets. The replay draws the room page too. By default it replays the reference manifest's own
  checkpoints in run order; rows that only sample a running transition are skipped.
- *Generic, shared pieces.* Two pieces go into small generic modules the sibling chains (#381 results pages,
  #383 phone and desks) can reuse:
  - the sheet builder: old dir, new dir, list of (surface, checkpoint, view), `pairs.json`,
    `tools/design_gate/sheets.py`;
  - the recording reader: `tools/design_gate/recording.py`.

  The External Display's own replay display lives with the surface (`surfaces/external_display/replay.py`).
  Where old and new have the same size, as they do with the original content, each pair also gets a
  pixel-diff ratio from the existing `tools/design_gate/reference_diff.py` (informational, not a gate).
- *Example states.* `states.toml` gets a wall, floor and room state for each of the 28 checkpoints, set up by
  the launcher with invented content, so the public design gate can render every sub-state too.

### 5.1a Content basis of the comparison (addendum)

The new side is rendered with the original event's content, not with the example instance, so a content
difference can be told apart from a port loss.

- **Mechanism.** The content is an instance override in the private instance repository: its
  `content/external-display/layout.json` and `strings.json`, next to the icons it already has. The renderer's
  existing `--instance` flag reads it, so the public repository needs no new loading code. It only gets the
  mechanism's tests and the example-content goldens.
- **What stays private.** The private files, the reference renders and the sheets never enter this
  repository. The private files are committed in the private repository as their own commit.
- **Reading the sheets.** With the original content on both sides, every difference that remains is a port
  loss, unless the issue allows it: the data source, the token look (ADR 0023/0033), or venue wording in
  instance content.

### 5.2 Geometry model

`page-layout.js:segmentsM()` and the wall helpers map a physical wall's metres onto the pixels of the segment
the previous pages mapped them onto, instead of `segment_px / px_per_m` plus a shift: the previous
behaviour is "a wall's metres width spans its last segment" (front 8.23 m over the 1635 px front segment,
the strip carries no metres). `layout.py:page_geometry()` already ships `width_m` and the segment widths, so
this is a page-side change plus a layout field test; the Python side (`group_wall_anchor_deg`,
`master_timer_pos`) already equals the previous server (measurements §E: a wall's x = 0 at its first segment,
`s x px_per_m`), so it stays. The one schema gap is an optional explicit segment height (measurements E-12).

### 5.3 Behaviour fixes

Each drawn difference of the measurements becomes one test-first task: the test reproduces the previous
behaviour on the example geometry and fails on today's code; the fix restores the previous code path. Items
that are deliberate (newer-original fixes kept by default, port-only additions, token look effects) are not
implemented; they collect on the gate list at the top of the plan.

The fixes fall into three groups:

- **Pages:** the metres-to-segment mapping (§5.2); the transition grid fade keyed on the cue table instead of
  the reference instance's label key (measurements C-3); the page headline at the goodbye cue (A-9).
- **Display server (`render.py`, `display.py`, `room_source.py`, `app.py`):** the theme layout of the previous
  server (E-1), poster-slot skipping (E-3), poster shown after release with placeholder titles scrubbed
  (E-4), the quote flag (E-5), the speaker highlight (E-6), the 1b timer start (E-7), the parts of the feedback
  wall the intents already allow (fold by label, summed weight, 80-character cap, 3-term minimum for a
  heading, poster gaps for every group; E-8), the seat-QR gate (C-4), an optional explicit segment height
  (E-12).
- **Outside the display surface** (gate list, not implemented here): the leftover-term assignment and the
  live term input of the theme block (E-2), similarity links and the room-wide theme round of the feedback
  wall (E-8), desk-pressed room modes, reset and Wi-Fi source (E-9 to E-11). None of them is visible in a
  reference render except E-2 and E-8, and both need data the view intents do not carry today; the
  maintainer decides whether to widen the scope or open follow-up issues.

### 5.4 Example instance content (public, invented)

- `layout.json`: five segments of the same structure as the reference room (a narrow strip plus a front
  segment that together are one 1920 px wide projector output, 1000 px high; two long walls 1050 px high; a
  back wall of 1920 x 1000 px), invented metres at 250 px/m, the front wall's metres spanning its front
  segment only (as in the reference room); cue table equal to the previous cue table (milestones `login` =
  cue 0b, `grid_hidden` = 2, `feedback` = 8, `goodbye` = 9; timers at cues 1, 1b, 3, 5); the goodbye headline
  at cue 9 comes from the `goodbye` milestone (§5.3).
- `strings.json`: invented words for every key the previous wall reads (`room.<key>` + sentence + icon for
  the three transitions, `wallHint.arrive` and the other hint lines, goodbye headings).
- `fixtures/one-day.json`: extended so cues 5–9 carry a theme group with a poster at every table and the
  goodbye items, enough for the public goldens to pin cue 9's theme group with poster. (The plan narrows two
  points: the example strings stay as they are, because the reference shows no hint at cue 0; table 03 keeps
  finishing without a poster, which a test pins; see the plan's gate list G12.)
- `states.toml` and the launcher (addendum): a wall, floor and room state for each of the 28 checkpoints. The
  sub-states are set up with invented content that changes what the reference changes:
  - the speaker at 1b;
  - the term count through the exchange at 3;
  - the elapsed sort time at 5-nach-12;
  - posters only from 6-fertig;
  - the speaker queue from 8-queue;
  - feedback keywords from 8-graph.

### 5.5 Tests

- Level 1 (pure functions, node): variant viewports, the metres-to-segment mapping, grid-on-for-cue, hint
  per cue, goodbye hint at cue 9, timer box positions on the reference-shaped example geometry.
- Golden JSON (`tests/golden/external_display/`): wall state per cue from the extended fixture scenario,
  layout geometry of the new example layout, cue/room-mode table.
- Render wiring (`tests/test_design_gate_render_wiring.py`): every variant opens at its declared viewport;
  replay serves the recorded bodies unchanged; the sheet composer pairs by surface/checkpoint/variant.
- Every new test names the mutant it kills (plan, per task).

### 5.6 Error handling

- Replay: a checkpoint missing from the recording, or a recording without a wall-state poll for it, is an
  error (exit 2 with the checkpoint name), never an empty page.
- Sheets: an old render without a new partner is listed in `pairs.json` with a reason, never silently
  dropped; the sheet run exits non-zero when any old wall/floor render has no partner.
- Geometry: a layout whose physical wall has no segment, or whose metres are missing, already raises
  `LayoutError`; the new mapping adds no silent fallback.

## 6. Acceptance (from the issue and the addendum)

1. One side-by-side sheet per checkpoint and view: 28 checkpoints × (7 wall views + floor + room) = 252
   sheets. They are made with the replay mode and the original content from the private instance, attached
   to issue #382, never committed. Every element of the old render is present in the new one, checked per
   checkpoint and view against measurements §D2. Any remaining difference that the issue does not allow is a
   port loss.
2. Golden tests updated; full suite green.
3. Then the sign-off #82.

## 7. Out of scope

- Reverting the token look to the reference colours or faces (intended change, ADR 0023/0033).
- Re-introducing anything the previous implementation itself removed (travelling quote ring, steps band).
- The phone and desk surfaces (#383) and the results pages (#381).

## 8. File ownership and shared files (addendum)

**This chain owns:**
- `surfaces/external_display/**`;
- `tests/golden/external_display/**`;
- `tools/design_gate/render_external_display.py`;
- the external display's test files.

**Shared with the sibling chains** (listed in the plan's "Shared files" section with the minimal change each):
- `tools/design_gate/sheets.py` (new, generic);
- `tools/design_gate/recording.py` (new, generic);
- `tools/design_gate/viewport.py` (view sizes added);
- `tools/design_gate/reference_diff.py` (used, unchanged);
- the instance loading (used, unchanged);
- the example instance's external-display layout;
- `surfaces/design/tokens.yaml` (unchanged).

**Rule:** rebase onto newest main before review; if a sibling merged the same helper first, reuse it instead
of adding a second one.
