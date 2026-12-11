# External display 1:1 — measurements (issue #382)

What this file is: every difference between the previous wall/floor/room pages and the port under
`surfaces/external_display/` that changes what is drawn, with file:line on both sides, the wall geometry
question, and the element inventory of the reference renders per cue and wall segment. The previous
implementation is private, read-only reference material; it is cited as `original:<path>:<line>` (state
2da3bf02, the commit the reference renders were made from) and, where it matters, as
`original-main:<path>:<line>` (its newer state 00b3f6f0). Port lines are at base 844a1303.

Method: `git diff --no-index -w` per file pair (original vs port and original-main vs port), function-name
lists compared both ways, a read of the Python server side, the reference run's manifest (render URL,
viewport, PNG size per render) and its behaviour log (the DOM probe of every wall segment and the floor at
every checkpoint, and every polled JSON body), a render of today's port with
`python3 -m tools.design_gate.render_external_display <dir> --wait-ms 3000` (example instance), and a dump
of the port's `wall_state()`/`cue()` for the states `wall-2`, `wall-5`, `wall-9`. Anything not checked is
marked `ANNAHME:` with what to verify.

Categories used below: **(a)** data source changed (allowed), **(b)** look from tokens (allowed),
**(c)** geometry or wording read from instance content (allowed if the same content gives the same
picture), **(d)** unintended divergence. "newer" = the port's hunk equals the 00b3f6f0 hunk.

## 0. Which original state is "the previous implementation", per file

Default: 2da3bf02 for every file, because the reference renders were made from it (the reference run's
manifest records `git_commit` 2da3bf02, `git_dirty` false). Between 2da3bf02 and 00b3f6f0, 25 wall/floor/room
files changed. Hunks of 00b3f6f0 that the port already carries stay (the smaller, reversible default); each
one that changes the picture is listed in §A and goes on the plan's gate list.

| file | reference state | reason |
|---|---|---|
| every `workshop/static/wall*.js`, `wall.html`, `wall-theme.css` | 2da3bf02 | renders; the port carries three 00b3f6f0 hunks (A-1, A-2, A-5/A-6), kept by default |
| `floor*.js`, `floor.html`, `room*.js`, `room.html`, `login-line.js`, `person-symbol.js`, `motion-*`, `timer.js` | 2da3bf02 | renders; see §C for hunks that follow 00b3f6f0 |
| server side (`workshop/wall.py`, `wall_layout.py`, `hub.py`, …) | 2da3bf02 | the recorded `wand.json` bodies of the reference run come from it |

## 1. The wall geometry question

**What the previous wall used.** One canvas of five projector segments in ring order, hand-typed at
`original:workshop/static/wall-config.js:29-35`:

| segment | width px | height px |
|---|---:|---:|
| strip | 284 | 1000 |
| front | 1635 | 1000 |
| right | 3710 | 1050 |
| back | 1920 | 1000 |
| left | 3500 | 1050 |

`REFERENCE_W` = 11049, `REFERENCE_H` = 1050 (`original:workshop/static/wall-config.js:38-39`); the 1000 px
walls are top-aligned, the 50 px below them stay black (`TOP_ALIGN_WALLS`, `:36`). The default canvas is
that size at 1:1 pixels, never scaled to the browser window (`original:workshop/static/wall.js:59-71`:
`W = sizeParam("w", WALL_CROP ? WALL_CROP.width : REFERENCE_W)`, same for `H`). `?wall=<segment>` renders one
segment at its own native size (`:53-57`, `:84-91`). Strip + front = 1919 px: the front projector's 16:9
output.

Metres per wall (`original:workshop/static/wall-config.js:95-100`): front 8.23 x 4.29, right 15.90 x 4.50,
back 8.23 x 4.29, left 15.00 x 4.50. The helpers map a wall's metres onto the **segment's** pixels
(`sScale = segment_px / width_m`, `original:workshop/static/wall-separators.js`, `phaseTimerBoxes`,
`wifiQrBoxes`, `doorStairBoxes`): back, right, left 233.3 px/m; front 1635 / 8.23 = **198.66 px/m** (the
whole front wall's metres over the 1635 px segment; the strip has no metres entry). Vertical scale on
front/back: 1000 / 4.29 = 233.1 px/m.

**The reference renders.** Viewports from the reference run's manifest, every one at device scale 1:

| variant | URL | viewport / PNG |
|---|---|---|
| full | `/wall` | 1920 x 1080 window: the top-left of the 11049 x 1050 canvas, i.e. strip + front |
| strip, front, right, back, left | `/wall?wall=<segment>` | 284 x 1000, 1635 x 1000, 3710 x 1050, 1920 x 1000, 3500 x 1050 |
| panorama | `/wall` (full page) | 11049 x 2100 (canvas in the top 1050 px) |
| floor | `/floor` | 3710 x 2015 |
| room | `/room` | 1920 x 1080 |

The card's assumption "right 3710x1050, back 1920x1000, left 3500x1050" is confirmed by both the manifest and
`original:workshop/static/wall-config.js:32-34`.

**What the new wall uses (the 4500 x 400 band).** The pages take every segment from `/wall/layout.json`
(`surfaces/external_display/static/page-layout.js:5-12`, `wall-config.js:4-11`), which serves
`Layout.page_geometry()` (`surfaces/external_display/layout.py:402-437`) of the instance's
`content/external-display/layout.json`, or the generic default (`layout.py:453-469`: four 800 px walls,
`reference_h_px` 400 at `:455`). The design gate renders the example instance by default
(`tools/design_gate/render_external_display.py:29`), whose layout is `px_per_m` 100, `reference_h_px` 400,
segments strip 100, front 700, right 1500, back 800, left 1400 (sum 4500), all 400 px high
(`instances/example-workshop/content/external-display/layout.json`). The viewport is the whole canvas
(`tools/design_gate/viewport.py:27-28`: `sum(walls_px)` x `reference_h_px`), so one window shows the whole
4500 x 400 ring. The canvas code itself is the same as the original (`surfaces/external_display/static/wall.js:39-48`
vs `original:workshop/static/wall.js:48-71`).

**Consequences.**

1. *Transition titles (cues 2, 4, 7).* The overlay is identical code on both sides:
   `position: fixed; inset: 0`, word `fontSize: "min(16vw, 20vh)"`, sentence `min(4vw, 4vh)`
   (`original:workshop/static/wall.js:4549-4577` vs `surfaces/external_display/static/wall.js:3176-3190`).
   It fills the browser window: 1920 x 1080 for the old "full" render (word height min(307, 216) = 216 px),
   4500 x 400 for the new render (min(720, 80) = 80 px). That is the "title shrinks to a strip". Not a code
   divergence; a window/geometry divergence.
2. *Everything else looks small* because the example room is 400 px high where the reference room is
   1050 px; all font sizes are "at REFERENCE_H" and scale with `H / REFERENCE_H` (e.g.
   `surfaces/external_display/static/wall.js:84`), so they are correct relative to the canvas, but the whole
   canvas is a fifth of the reference height when shown side by side.
3. *The geometry model diverges for a wall made of two segments* (strip + front). The port derives a
   segment's metres from one room-wide `px_per_m` (`surfaces/external_display/static/page-layout.js:21-33`,
   `segmentsM()`: `width: SEGMENT_PX[p.segment] / PX_PER_M`, `shiftM: p.shift_m`) and subtracts the strip as
   a shift; the original spans the whole wall's metres over the last segment with no shift. Effects with the
   reference geometry (measured from the original code and the reference run's DOM probe, which records the
   front timer at x = 631.661 px, y = 244.755 px at cue 5):

   | element | original (px) | port with the same layout values (px) |
   |---|---|---|
   | front master timer x (`s` 1.75) | 284 + 1.75 x 198.66 = 631.6 | 284 + (1.75 − 1.2173) x 233.3 = 408.3 |
   | front Wi-Fi QR centre x / side | 1101.5 / 238.4 | 960.0 / 279.7 |
   | goodbye QR plates centre x / side / pitch | 681.3, 939.6 / 238.4 / 258.3 | 466.6, 769.9 / 279.7 / 303.3 |
   | front start-grid pitch per metre | 198.66 | 233.3 (and shifted by the strip, `surfaces/external_display/static/room-grid.js:185` vs `original:workshop/static/room-grid.js:257`) |
   | front legend inset | 1.8 x 198.66 = 357.6 | 1.8 x 233.3 = 419.9 (`original:workshop/static/wall.js:794-798` vs `surfaces/external_display/static/wall.js:515-519`) |

   Port lines: `surfaces/external_display/static/wall-config.js:14-55`. Back, right and left are unchanged
   (shift 0 and 233.3 px/m on both sides). Category (d).
4. The Python side places groups and the timer with `offset_px(first segment) + s x px_per_m`
   (`surfaces/external_display/layout.py:329-334`, `:372-377`); see §B for the original server side.

## A. `wall.js` (`original:workshop/static/wall.js` vs `surfaces/external_display/static/wall.js`)

The port keeps every function of the original (the two name lists are equal both ways). Removed top-level
exports: `GRID_OFF_FROM_CUE_INDEX`, `FEEDBACK_CUE_INDEX` (replaced by layout milestones, A-7); removed helper:
`cueWallHint`/`CUE_WALL_HINT` in `wall-hint-timer.js` (replaced by the cue's hint from the layout, A-9).

| # | original | port | what changes | cat |
|---|---|---|---|---|
| A-1 | `:143-147` term font growth `max(0, weight − 2)`, `TERM_GROWTH_FACTOR` 1.0 (`original:workshop/static/wall-config.js:444`) | `:83-85`, `wall-config.js:58-62` `max(0, weight − 1)`, factor 3.0 (`wall-config.js:174`) | a term with 2 mentions +6 px (reference 0), 3 mentions +12 px (reference 2), cap 36 px (reference 12); node boxes for the overlap pass grow too | (d), newer (`original-main:workshop/static/wall.js:144`, `original-main:workshop/static/wall-config.js:131-135`) |
| A-2 | `:2815-2840` repel ends after the clamps | `:1891-1926` an extra `resolveOverlaps` + `horizontalSweep` over all term/theme boxes; `horizontalSweep`, `horizontalPush`, `wrapHorizontalPush` new in `wall-repel.js` | term and theme-label positions at cues 5 and 8 can differ | (d), newer (`original-main:workshop/static/wall.js:2846-2880`) |
| A-3 | `:559` hint font shrinks to the minimum, then stays one clipped line | `:364-365` `fitHintElement()` wraps onto two lines with side padding when the minimum still overflows; `box-sizing: border-box` | only for a hint wider than the wall at the minimum font | (d), port-only |
| A-4 | `:1263` one goodbye QR per box, two boxes | `:892-893` `.slice(0, GOODBYE_QR_ITEMS.length)`; `wall-config.js:48-55` no box without an end wall | none for two items | (c), port-only |
| A-5 | `:3348-3352` pending wall applied at once after a glide | `:2282-2288` applied in `setTimeout(…, 0)` | timing only | (d), newer (`original-main:workshop/static/wall.js:3409`) |
| A-6 | `:3132` mic-seat poll always | `:2105-2107` not in the demo replay | demo only | (d), newer (`original-main:workshop/static/wall.js:3183`) |
| A-7 | `:305-311` grid off from cue index 4, feedback look from 10 | `:166-171`, `:2301-2303` from `state.cue_milestones` (`grid_hidden`, `feedback`) | same iff the layout's milestones sit at 4 and 10; the example's do (dump: `cue_milestones` = grid_hidden 4, feedback 10, goodbye 11, login 1) | (c) |
| A-8 | `:3420-3422` Q0 window `cueIndex <= 1` | `:2311-2314`, `wall-hint-timer.js:38-41` `login` milestone; without one the window never opens | same iff `login` = 1 | (c) |
| A-9 | `:573` `cueWallHint(index)`, table `["", login, roleFinding, introduce, "", interview, interview, sort, prologue, prologue, feedback, goodbye]` | `:374-387` hint from `/wall/cue.json` `hint` (`surfaces/external_display/display.py:150-162`), from the layout's cue table | the example layout's cue 9 hint is `feedback`; the original's index 11 is `goodbye`. Dump for `wall-9`: `cue.json` = `{index: 11, hint: "feedback"}`; the reference render at cue 9 shows the goodbye line | (c), content wrong in the example |
| A-10 | `:1052-1054` timer key `vorstellen` | `:737-739` `introduce` | key rename on both sides (`surfaces/external_display/render.py:73`, `:350`, `:365`, `:383`); durations equal (role finding 3 min, introduce 6, interview `PHASE_MAX_S/60` = 18, sort 17) | (a) |
| A-11 | `:794-798`, `:239-242` legend inset and wall grid read the metres tables | `:515-519`, `:131-134` | see §1 consequence 3 | (d) |

Allowed (no task): data source `/wall/wand.json` → `/wall/state.json` (`:4640` vs `:3241`, other endpoints
unchanged); fonts via `--heading-font`/`--label-font` (`:912`, `:919`, `:1414`, `:4570`, `:4574` vs `:626`,
`:633`, `:970`, `:3185`, `:3189`); `#FFFFFF` → `LABEL_COLOR` (`:874`, `:1535`, `:1545` vs `:588`, `:1022`,
`:1032`); test-grid line colour (`:4367-4368` vs `:3057`, `:3065-3066`). All category (b).

Code-identical apart from the above (checked function by function): transition overlay, master timer
(`updatePhaseTimer`, `buildPhaseTimer`, `masterTimerText`, `paintPhaseTimerRing`), theme scopes and anchors,
posters (`posterSize`, `placePoster`, `updatePosters`, `seedFeedbackPosters`), goodbye and Wi-Fi QR, feedback
graph, persons, mic badges, login lines, legend, separators and black bars, `?wall=` crops, quotes (removed in
both), sky and grid repaint.

No visual effect: about 300 of the 324 hunks are comment-only (internal references, names, cue-sheet
notes) or name-only; the inline `wallDebug` accessors are unchanged.

## B. Wall helpers (`original:workshop/static/<file>` vs `surfaces/external_display/static/<file>`)

Code-identical apart from comments: `wall-hint-timer.js` (except A-8/A-9), `wall-hint-fit.js` (except A-3),
`wall-legend.js`, `wall-repel.js` (except A-2), `wall-separators.js`, `wall-sky.js`, `wall-wifi.js`,
`timer.js`, `motion-patterns.js`, `motion-tokens.js`, `motion-tokens.css`, `motion-values.js` (every
`MOTION_MS` value equal: glide 2500, room 8000, poster 2000, termAppear 1200, clusterTransition 12000, …).

| # | original | port | what changes | cat |
|---|---|---|---|---|
| B-1 | `wall-config.js:29-35` `WALLS` literal | `wall-config.js:6` from `page-layout.js` | segment table from the layout | (c) |
| B-2 | `wall-config.js:50-70` timer walls 8.23 x 4.29, positions front s 1.75 t 1.05, back s 1.7575 t 1.05; ring 0.14 m, digits 0.22 m, max 0.30 m | `wall-config.js:15-28` metres from `segmentsM()`, `s − shiftM` | front timer x, §1 | (d) |
| B-3 | `wall-config.js:89-92` Wi-Fi plates front centre 4.115; back centre 4.115, centreT 0.675, size 0.9 | `wall-config.js:32-37` centre `width_m/2 − shiftM`; second end wall in layout order gets `hint_t_m + 0.075`, 0.9 | front plate x/size, §1; which wall gets the small plate now depends on `timer.walls` order (ANNAHME: the layout lists front first) | (d) |
| B-4 | `wall-config.js:116-131` goodbye pair from s 1.4, gap 0.1, plate 1.2 m; two hard-coded URLs | `wall-config.js:42-64` same numbers minus `shiftM`; URLs from `layout.goodbye_items` | plate x/size, §1; URLs (c) | (d)/(c) |
| B-5 | `wall-config.js:95-100` `WALL_SIZES_M` four walls | `wall-config.js:38` one entry per physical wall keyed by its last segment, with `shiftM` | front grid pitch, legend inset | (d) |
| B-6 | `wall-config.js:139-143` door back 3.515–4.715, stairs left 0–1.35 | `wall-config.js:66-71` from the layout, shifted by `shift_m` | equal iff the layout carries those values with shift 0 | (c) |
| B-7 | `wall-config.js:301-302` timer digits `0.22 x 1000 / 4.29` = 51.28 px | `wall-config.js:125` `0.22 x PX_PER_M` = 51.33 px at 233.3 | +0.05 px, no visible effect | (c) |
| B-8 | `wall-config.js:371` `WIFI_QR_WIDTH_PX` `round(0.6 x 233.3)` = 140 | `wall-config.js:143` `round(0.6 x PX_PER_M)` | same at 233.3 | (c) |
| B-9 | `wall-config.js:336-338` `HINT_T_M` 0.6 | `wall-config.js:135` `LAYOUT.hint_t_m` | same at 0.6 | (c) |
| B-10 | `wall-config.js:444` `TERM_GROWTH_FACTOR` 1.0 | `wall-config.js:174` 3.0 | A-1 | (d), newer |
| B-11 | `person-symbol.js:51-52` recolour `#000` | `person-symbol.js:37-38` regex `#0+` | none for icons that use `#000` (ANNAHME: check the instance icon set for other all-zero hex values) | (d), port-only |
| B-12 | `wall.html:41-47` four graph-layout library scripts | removed | the original `wall.js` never calls them | no visual effect |
| B-13 | `wall.html:32-35` preload of the 800-weight heading face; `wall-theme.css:52-68` four `@font-face` blocks | `tokens.css` first | heading face is now the token sans face (Archivo, shipped at 400/500/600); weight 800 on hint, timer digits, theme labels is synthesised | (b) |

Every `WALL_CONFIG` default other than `TERM_GROWTH_FACTOR` is identical (POLL_MS 2000, TERM_FONT_PX 22,
GROUP_FONT_PX 34, THEME_LABEL_FONT_PX 36, HINT_FONT_PX 45, PHASE_MAX_S 1080, POSTER_HALF_U 0.0175,
LEGEND_FRONT_S_M 1.8, WALL_GRID_WIDTH_PX 4, WALL_GRID_ALPHA 0.4, SKY_BRIGHTNESS 0.7, …).
`WORKSHOP_STEPS` is still a hand-typed list in both (not drawn in either).

Token look (b), listed so the sheets can be read: ground `#000000` → `--ct-surface` `#12101A`; ring `#C9A227`
→ `--ct-warn` `#f2c14e`; label `#FFFFFF` → `--ct-ink` `#F1EEFA`; Q8 hint colour now equals the normal hint
colour; edges `#858585` → `--ct-muted`; shared term `#D62828` → `--ct-signal`; shared edge `#1D4E9C` →
`--ct-accent`; feedback term `#E0A050` → `--ct-ok`; sky `#6fa8ff` → `--ct-accent` `#A99BF5`; role colours
`["#c0623b", "#7d8f99", "#8a5a7c", "#5f7d5a", "#b5793f"]` → signal, muted, accent, ok, warn
(`original:workshop/static/login-line.js:41` vs `surfaces/external_display/static/login-line.js:15`);
symbol black/white → surface/ink (`original:workshop/static/person-symbol.js:15-16` vs
`surfaces/external_display/static/person-symbol.js:4-5`). Cited lines: `original:workshop/static/wall-theme.css:77-200`
vs `surfaces/external_display/static/wall-theme.css:3-62`.

`original:workshop/static/wall-testgrid.js` has no port: it draws a calibration overlay and is loaded only by
the previous demo build, not by `wall.html` or `wall.js` (ANNAHME: confirm the previous wall server's static
file list does not name it). Not reachable in production; no task.

## C. Floor and room pages (`original:workshop/static/<file>` vs `surfaces/external_display/static/<file>`)

For all twelve pairs 2da3bf02 and 00b3f6f0 are code-identical apart from comments, except the
`window.FLOOR_DEMO_STATIC` guard in front of the five floor polls (`original:workshop/static/floor.js:679`,
`:884`, `:904`, `:972`, `:1022`; newer state adds it; port `floor.js:488`, `:636`, `:653`, `:699`, `:725`
carries it, demo build only, no visual effect).

**The previous floor geometry** (`original:workshop/static/floor-config.js`): canvas 3710 x 2015 px (`:22-23`),
233.3 px/m (`:37`), room 15.90 x 8.64 m (`:38-39`), 8 tables (`:43`), default layout the fixed venue spots
(`:582-587`), spots in metres 1 (2.40, 2.00), 2 (6.23, 2.62), 3 (10.07, 2.00), 4 (13.90, 2.61), 5 (13.90, 6.64),
6 (10.07, 6.01), 7 (6.23, 6.64), 8 (2.40, 6.03) (`:416-427`): two rows of four, top row left to right, bottom
row right to left. End wall 8.23 m, left wall 15.00 m (`:110-111`, `:120`), group wall anchors `:167-176`.
Constants identical in the port: chair circle radius 0.65 m, marker centre radius 1.35 m, marker disc 0.5 m,
QR plate 0.5 m, light pool radius 2.1 m, chair ring alpha 0.55 / 4 px, chair mark 45 x 45 cm, brightness 0.6,
feather 6 cm, big ring half-axes 4.9 x 3.3 m, band 1.0 m, inner fill 0.14 (cue 7) and 0.38 (cue 8/9), grid
pitch 0.75 m, 4 px (`original:workshop/static/floor-config.js:233-339` vs
`surfaces/external_display/static/floor-config.js:89-139`). Room image: 1050 + 3710 + 1050 = 5810 wide,
4114 high (`original:workshop/static/room-config.js:33-36` vs `surfaces/external_display/static/room-config.js:9-14`,
same expressions from the layout).

| # | original | port | what changes | cat |
|---|---|---|---|---|
| C-1 | `floor-config.js:22-23`, `:37-43`, `:416-433` canvas, scale, 8 spots | `floor-config.js:10-18`, `:175-181`, `:283-289` from the layout (`floor.width_m`, `depth_m`, `table_positions_m`); the previous named preset is now `?layout=fixed` | table count and spots from content | (c) |
| C-2 | `floor-config.js:54`, `:563-573` ring order 1,2,3,4,8,7,6,5 for 8 tables | `floor-config.js:273-281` order 1..N | only `?layout=grid` / `?layout=optimized` (not the default) | (d), non-default |
| C-3 | `floor.js:50`, `:712-713` grid fade keyed on the label keys `room.timeTravel` / `backPresent` | `floor.js:50`, `:712-713` the same literals | with an instance whose transitions carry other keys (the example: `room.crossing`, `room.return`) the cue-2 grid fade never starts; the grid is cut by the state latch instead of fading over the 8 s room motion. Same literal in `surfaces/external_display/static/wall.js:3160` (fallback path without a phase bar) | (d) |
| C-4 | `floor.js:492` seat QR shown while the seat-QR gate is open (the previous desk opened it with the room start; recorded `seat_qr_gate.json` `{"state": "open"}` from checkpoint 0b-open on) | `floor.js:336`, `:642-653`; `surfaces/external_display/app.py:196-198` serves `/wall/seat_qr_gate.json`, `/wall/control.json`, `/wall/room-look.json` as `{}` | the floor never shows a seat QR at cue 0b (old: QR at every not-logged-in seat, seatMode `qr` x5 at 0b-open) | (d) |
| C-5 | `floor.js:732` reads `reset_at` | `floor.js:481` reads it; nothing in the port emits it | one-way latches never reset after a room reset; not visible at any reference checkpoint | (d), not in the renders |
| C-6 | `floor-markers.js:256-257` icon recolour `#000` | `floor-markers.js:164-165` `#0+` | none for `#000` icons | (d), port-only, invisible |
| C-7 | `room-config.js:55-58` literal `strip` / `back` | `room-config.js:66-67` `PHYSICAL.front.first_segment`, `PHYSICAL.back.first_segment` | same for the reference geometry | (c) |
| C-8 | `room-grid.js:14`, `:152-157` 233.3 px/m, 8.23 / 15.00 / 15.90 / 8.64 m | `room-grid.js:7`, `:87-90` from the layout | same numbers from content | (c) |
| C-9 | `room-grid.js:257` `x = x0 + sM * sScale` | `room-grid.js:184-185` `x0 + (sM − shiftM) * sScale` | part of §1 consequence 3 | (d) |
| C-10 | line widths 4 px literals (chair ring, floor grid, wall grid) | same literals | equal at 233.3 px/m; heavier relative to the room at the example's 100 px/m | (c), equal at reference scale |

Token look (b), for reading the sheets: floor and room background `#000` → `--ct-surface` `#12101A`
(`original:workshop/static/floor.html:8` vs `surfaces/external_display/static/floor.html:8`,
`original:workshop/static/room.html:7-8` vs `surfaces/external_display/static/room.html:8-9`); the operator
blackout overlay likewise (`original:workshop/static/floor.js:795` vs `surfaces/external_display/static/floor.js:566`);
light pool `rgba(255,214,160,…)` → `warn` (`original:workshop/static/floor-markers.js:449-450` vs
`surfaces/external_display/static/floor-markers.js:319-322`); chair mark `rgb(255,236,210)` → `ink`
(`original:workshop/static/floor-config.js:297` vs `surfaces/external_display/static/floor-config.js:125`); big ring
`#FFD9A0` / `#E0A050` → `ink` / `warn` (`:327-328` vs `:135-136`); mic badge white disc with dark green glyph →
`surface` disc with `ok` glyph (polarity flipped, `original:workshop/static/floor-markers.js:375-377` vs
`surfaces/external_display/static/floor-markers.js:260-262`); QR plate light/dark polarity kept with new hues.

Code-identical: draw order and every drawing function of `floor.js` (`drawMarkersLook`, `drawBigRing`, light
pool, chair ring, chair marks, markers, QR pass, login lines, retract animation;
`original:workshop/static/floor.js:150-1093` vs `surfaces/external_display/static/floor.js` same functions),
`floor-qrcode.js`, `floor-layout.js` (the port adds a console warning only), `room.js`, `room-look-apply.js`.

New files without an original: `page-layout.js` (fetches `/wall/layout.json` once), `token-colors.js`
(resolved `--ct-*` values for canvas code), `projection.html` / `projection.js` (a meeting's timer or graph,
`/wall?view=timer|graph`).

Observations from the old and new floor renders, explained:

- *Login lines from every seat (old) versus some seats (new):* code identical
  (`original:workshop/static/floor.js:510-557` vs `surfaces/external_display/static/floor.js:342-381`). The design-gate
  launcher invents three tables with 3, 2 and 1 connected seats (`surfaces/external_display/__main__.py:47`,
  `table_intents`). Data, not code.
- *Table count:* 8 in the reference instance, 6 in the example layout. Content.
- *Five chair marks visible at cues 5 and 6 in the new render, absent in the old render:* `drawChairMark` is
  called for every seat at every cue before the feedback circle in both
  (`original:workshop/static/floor.js:480-485` vs `surfaces/external_display/static/floor.js:326-331`), and the
  recorded `room-look.json` is `{}` at every checkpoint. ANNAHME: the cause is not in the drawing code; verify on
  the replay sheet of checkpoint `5-nach-12` (same recorded input on both sides). If the new page still draws the
  marks there and the old one did not, compare the two pages' canvas state at that checkpoint before changing
  code.

## E. Python side (`original:workshop/wall.py` and friends vs `surfaces/external_display/*.py`)

The previous server wrote one `wand.json` per pass (`original:workshop/wall.py:1762-2119`, output
`:2064-2071`); the port computes the same dict from view intents (`surfaces/external_display/render.py:890-1024`)
and serves it as `/wall/state.json`. The newer original state differs from 2da3bf02 only in comments in the
compared files (ANNAHME: a full code-only diff of every server file in that state was not done).

**Previous cue table** (`original:workshop/wall.py:482-496`, `:513-521`; applied `:1845-1846`, `:2034-2035`,
`:2061-2071`): 12 cues `0, 0b, 1, 1b, 2, 3, 4, 5, 6, 7, 8, 9` at indexes 0–11.

| index | cue | hint key (server) | headline (page table, A-9) | step | timer key | other |
|---|---|---|---|---|---|---|
| 0 | 0 | — | "" | — | — | |
| 1 | 0b | login | login | — | — | start latch; seat QR gate opens |
| 2 | 1 | roleFinding | roleFinding | 0 | role_finding (3 min) | |
| 3 | 1b | introduce | introduce | 0 | introduce (6 min) | |
| 4 | 2 | introduce | "" | 0 | — | grid hidden from here; transition `#4A3ABF` |
| 5 | 3 | interview | interview | 0 | interview (1080 s) | |
| 6 | 4 | interview | interview | 0 | — | transition `#8A2F4F` |
| 7 | 5 | sort | sort | 1 | sort (17 min) | |
| 8 | 6 | prologue | prologue | 2 | — | |
| 9 | 7 | prologue | prologue | 3 | — | transition `#C98A3E`; floor feedback circle |
| 10 | 8 | feedback | feedback | 3 | feedback (no duration, no timer) | feedback mode |
| 11 | 9 | feedback | **goodbye** | 3 | — | `goodbye` |

Room modes (`original:workshop/hub.py:591-600`): welcome `#444444` (manual only), the three transitions with the
colours above, raised by the previous desk at cues 2, 4, 7 (`original:workshop/static/gp-desk.js:411`,
`:463-468`). Port: colour tokens `transition-1/2/3` carry the same hexes (`surfaces/design/tokens.yaml:43-45`); the
example layout's cue table names them (`instances/example-workshop/content/external-display/layout.json`, cues
"2", "4", "7"); the example's hint keys, steps and timer cues equal the table above. The cue-2 label key is
instance content: the reference instance's key is `room.timeTravel`, the example's `room.crossing`.

| # | field | original | port | drawn difference | cat |
|---|---|---|---|---|---|
| E-1 | group themes and their layout | round per table, applied at cue 5; `_layout_applied` (`original:workshop/wall.py:2432-2451`) moves every themed term to `wall_theme_layout.layout_scope` (`original:workshop/wall_theme_layout.py:79-130`: anchors on an ellipse at −90 + 360·k/n degrees, 0.55 of the cloud half-axes; members on a golden-angle fan below the anchor; contrast pairs as the widest pair); anchors from that layout (`original:workshop/wall.py:2453-2469`) | `render.py:762-800`: anchor = mean of the members' positions; terms are not moved; no `layout_scope` in the port | theme headings and themed terms at cues 5–7 sit elsewhere | (d) |
| E-2 | leftover terms of a theme round | joined to the theme of the nearest hub vector (`original:workshop/wall.py:2410-2430`) | the block puts every leftover in theme 0 (`blocks/contrast_pairs/__init__.py:158`) | term-to-theme assignment | (d), outside the display surface |
| E-3 | poster slot | with the deployed poster-slot flag, slots whose spot lies in the poster box are skipped (`original:workshop/wall.py:1689-1699`, `original:workshop/wall_layout.py:241-252`): slots 2, 7, 15 (port `layout.py` gives the same three with `in_poster_box(*slot_offset(i))`, command run) | `render.py:573-578` first free slot | every group's 3rd term on sits one slot earlier; terms can sit on the poster | (d) |
| E-4 | poster rules | `poster_for_group` (`original:workshop/wall.py:1146-1179`): only after release, title dropped when it contains a person placeholder, scrub pass `:624-665` | `render.py:100-112` any offered artefact; title as given | timing of the poster (after composition instead of after release); placeholder titles not scrubbed. ANNAHME: whether the offered height includes the title band | (d) |
| E-5 | group `quote` flag | from the released quote (`original:workshop/wall.py:2503`) | `False` (`render.py:717`) | only the page's "empty group" test (`surfaces/external_display/static/wall.js:1749`, `original:workshop/static/wall.js:2597`) | (d), low |
| E-6 | speaker highlight | `speaking.json` → `groups[].speaking_person` (`original:workshop/wall.py:668-686`, `:2524`) | read from `table:<nn>.speaking` (`render.py:910-912`, `:733`) but `room_source.py:20-21` never sets it | no lit person at 1b-speak-P1..P5, 3, 5 (old: one lit person per checkpoint, 8 at cue 3) | (d) |
| E-7 | master timer start at cue 1b | `phase_key = vorstellen` from the table's flag (`original:workshop/wall.py:1101-1102`): the 6 min count starts at the Go into 1b | `room_source.py:93` writes `introduce: False`, so `phase_key` stays `role_finding` (`render.py:384`) and t0 stays the start of cue 1 | the 1b countdown is about 3 min low | (d) |
| E-8 | feedback wall (cue 8) | `_feedback_terms` (`original:workshop/wall.py:2298-2343`): terms folded across tables by normalised label into one node, weight = summed mentions, label cut at 80 characters (`:174`), placeholders dropped; room-wide theme round with no heading below 3 terms (`:176`, `:2283-2290`), contrasts from it; poster boxes of all groups (`:2387`); term links from embedding similarity (`original:workshop/wall_feedback_layout.py:64-66`, `:333`) | `render.py:802-874`: one node per (table, keyword); weight = tables naming it; links between the same word at two tables; themes borrowed from table themes by matching words; `contrasts: []`; poster boxes only for groups with a poster (`:848`) | node set, weights, headings, contrasts, link set, poster gaps differ | (d); similarity links and the room-wide round need data the intents do not carry |
| E-9 | room modes pressed on the desk | the wall read the hub's one `room_mode.json` | no producer of `room:mode` reaches the display; cue-table transitions work | manual transitions (and `welcome`) never reach the wall; not in the reference renders | (d), not in the renders |
| E-10 | reset | `wall_reset.json` edge clears the run, `reset_at` to the pages (`original:workshop/wall.py:1818-1821`, `:2096-2106`) | `WallState.reset()` (`render.py:529`) never called; no `reset_at` | not in the reference renders | (d), not in the renders |
| E-11 | Wi-Fi QR | `wall.wifi` from two environment variables | nothing sets `wall.wifi` | none in the reference renders (no Wi-Fi QR is drawn there) | (d), not in the renders |
| E-12 | page wall heights | page table 1000 / 1050 px | `height_m * px_per_m` (`layout.py:411-415`): 4.29 m and 4.50 m at 233.3 give 1000.857 and 1049.85 px | the reference geometry cannot be reproduced exactly; needs an optional explicit segment height | (c), schema gap |
| E-13 | floor depth | 8.64 m page constant | `layout.py:424-430` defaults to the front wall width when absent | content must state it | (c) |
| E-14 | `room_mode` inside `state.json` | not present | `render.py:1023` without colours | none (the page polls `/wall/room_mode.json`, which has them, `display.py:184-186`) | no visual effect |
| E-15 | timer t0 after a process restart | restored from the previous file (`original:workshop/wall.py:1533-1547`) | in memory | not in the renders | (d), not in the renders |

Same in both (checked): group base fields, persons (grace 15 s, fixed seats), terms output shape, links
(always empty with fixed anchors), workshop step, wall hint, room state latch, timer durations and positions
(same formula; `PHASE_MAX_S` 1080), goodbye flag, `room_cue_index`, floor `/floor/seats.json` shape (pinned by
golden `floor_seats`), login-line visibility, geometry formulas (`original:workshop/wall_layout.py:329-635` vs
`surfaces/external_display/layout.py:189-444`: px per metre, segments, a wall's x = 0 at its first segment,
exclusion zones, group anchors, min gap, hint line, chair circle, timer anchors).

Numbers a private `layout.json` needs to reproduce the reference geometry (numbers only): `px_per_m` 233.3,
`reference_h_px` 1050, `walls_px` 284, 1635, 3710, 1920, 3500 (front = strip + front); `walls_m` front 8.23 x 4.29,
right 15.90 x 4.50, back 8.23 x 4.29 (door 3.515–4.715), left 15.00 x 4.50 (stairs 0–1.35, usable to 14.55);
groups 1 front 6.0, 2 right 5.47, 3 right 9.77, 4 right 14.07, 5 back 6.4725, 6 left 3.766, 7 left 7.573,
8 left 11.379; hint 0.60; group circle radius 0.50, disc 0.17, centre 2.35, seat angles −90, −18, 54, 126, 198;
timers front s 1.75 t 1.05, back s 1.7575 t 1.05; floor 15.90 x 8.64 with the eight spots of §C; explicit segment
heights 1000/1000/1050/1000/1050 (E-12).

What the current tests pin (one line each):

- `tests/golden/external_display/cue_and_room_mode.*`: per phase cue index, hint, step, timer key, flags, room-mode
  label; its input layout puts the third transition on cue "6" and spells the 1b timer key `vorstellen` (both
  differ from the previous table and the example).
- `feedback_layout.*`: the feedback force layout for given positions, terms and themes.
- `floor_seats.*`: the floor poll from `seats:<nn>` intents.
- `layout_geometry.*`: layout maths for a small invented room.
- `wall_state_start|interview|feedback.*`: wall state from intents at three moments; no themes, posters,
  quotes or feedback keywords in their inputs.
- `surfaces/external_display/tests/`: entry points; default room spots; hint fit; asset and font routes; no hex
  colour outside the token files; token values; graph label spacing.

## D. Element inventory of the reference renders, per cue and segment, and today's port

This section groups checkpoints by cue and compares them with today's port; §D2 below lists all 28 checkpoints one by one in every view and is the checklist of the acceptance run.

Source for the old side: the DOM probe of the reference run at each checkpoint (wall panorama and each
segment, floor), and the PNGs. Counts are for the reference instance (8 tables of 5 seats). Segment column
lists where the element is: S strip, F front, R right, B back, L left. "Port today" is today's render of the
example instance (3 invented tables, 4500 x 400) plus the `wall_state()` dump; "same data" sheets are made by
the plan's replay mode.

| checkpoint | old wall: elements (segments) | old floor | port today | gap |
|---|---|---|---|---|
| 0 | metre grid on every wall, sky band, no persons, no hint, no timer | 8 seat rings, an object marker per seat (role colour), light cone per table, grid | grid, sky, empty rings | none in code; size (§1) |
| 0b-open | hint "scan / connect" line on each segment (F R B L and the full frame); 8 groups with empty seats | QR at every seat (seatMode qr x5 for table 01) | hint, seat circles | size |
| 0b-login, 0b | 40 persons (F 5, R 15, B 5, L 15), object symbol per person, mic badge on all five of table 01 at 0b; login line from seat to person | object markers replace the QR, mic symbol, login lines to the wall | persons as small rings; floor login lines only from some seats | floor login lines (§C); size |
| 1 | as 0b + master timer on F and B (one each), hint "introduce each other" | as 0b | timer F+B, hint | size |
| 1b, 1b-speak-P1..P5 | as 1 + exactly one lit person per checkpoint; timer counts the 6 min from the Go into 1b | as 0b | no lit person in the live path (E-6); 1b timer t0 at cue 1 (E-7) | E-6, E-7; size |
| 2 | transition overlay over the window: icon, word, sentence; colour `#4A3ABF`; no hint; no timer; persons faintly visible | unchanged (no colour field, no word) | overlay in the 4500 x 400 window, word 80 px, example word | window (§1-1); word = instance content |
| 3 … 3-terms | timer F+B, hint "interview", one lit person per table (8), terms grow from each speaking person, up to 80 person edges, no cross-group edges; poster slots 2, 7, 15 left free | unchanged | timer, hint, terms; no lit person (E-6); slots not skipped (E-3) | E-3, E-6; size |
| 0b-open (floor) | — | QR at every not-logged-in seat | no QR: gate served as `{}` (C-4) | C-4 |
| 4 | overlay `#8A2F4F`, word, sentence, icon; terms stay (128 nodes) | unchanged | overlay in the band | window |
| 5, 5-nach-12 | timer F+B (x 631.7 / 6039.0, y 244.8), hint "Discuss: who … how", 40 theme anchors (5 per table) placed by the theme layout, theme-member edges, legend on F and B | ring and markers; no chair marks (§C, ANNAHME) | timer F+B, themes with anchors at the member mean (E-1), legend | E-1; front timer x (§1-3); size |
| 8-graph (detail) | feedback terms folded across tables, 4 theme headings, 7 similarity links | — | per-table keyword nodes, same-word links, no contrasts (E-8) | E-8 |
| 6, 6-fertig | hint "once upon a future"; at 6-fertig 8 posters replace the group dot (F 1, B 1, R/L 3 each); no timer | unchanged | posters only for the tables the fixture gives one (2 of 3) | fixture coverage |
| 7 | overlay `#C98A3E`, word, sentence; posters stay | big feedback circle appears; seat markers gone | overlay in the band, floor circle | window |
| 8, 8-graph | no groups, no persons; 8 posters frozen; feedback graph: 16 terms, 4 theme anchors, 7 feedback links; no hint on the wall; sky brightens | big circle | posters, feedback terms | size |
| 9 | as 8-graph + two goodbye QR plates (newsletter, results) on F, hint "Goodbye" | big circle, no QR | QR on F, hint shows the feedback line (A-9) | hint key (A-9) |

## D2. Every checkpoint, every view (maintainer's addendum, 2026-12-09)

"Every cue" means every checkpoint of the reference run: the 12 cues plus their sub-states. That is 28 checkpoints: the transitions (2, 4, 7), the introduction per speaker (1b-speak-P1…P5), the exchange (3-ask, 3-picked, 3-answer, 3-listen, 3-terms), the later sort (5-nach-12), the finished posters (6-fertig), the speaker queue (8-queue) and the feedback graph (8-graph).

**What the reference run recorded:**
- **Renders:** every checkpoint on the wall in seven views (full, strip, front, right, back, left, panorama: 196 PNGs), the floor (28, 3710 x 2015) and the room (28, 1920 x 1080). That makes 252 views to compare.
- **Polls:** every checkpoint carries all seven poll sources in `behaviour.jsonl`: wall state, cue, room mode, seats, control, seat-QR gate, room look.
- **Mid-transition samples:** fifteen more rows (`5-turn1-live` … `5-turn6-live`, `8-turn1-live` … `8-turn9-live`) carry only a wall state. They were taken while a transition ran; they are not checkpoints and have no render.

Inventory per checkpoint, from the reference run's DOM probes (counts only; text is instance content and not repeated here). The wall views are the whole page and each segment crop.

| Abbreviation | Meaning | Scope |
|---|---|---|
| `p<n>` | persons in the view | per crop |
| `lit<n>` | of them lit as speaking | per crop |
| `T<n>` | master timers | per crop |
| `P<n>` | posters | per crop |
| `Q<n>` | goodbye QR plates | per crop |
| `H` | hint line shown | page-wide (repeated in every crop) |
| `OV` | transition overlay | page-wide |
| `FB` | feedback wall active | page-wide |
| `A<n>` | theme anchors | whole page only |
| `e<n>` | graph edges | whole page only |

Floor: table 01's five seat modes (`qr`, `marker`, or none drawn: `None`), the seat-QR gate, the big ring, the feedback circle. Room: whether the room page draws the transition overlay.

| # | checkpoint | cue idx | mode | wall (whole) | strip | front | right | back | left | floor | room |
|---|---|---:|---|---|---|---|---|---|---|---|---|
| 1 | 0 | None | work | empty | empty | empty | empty | empty | empty | seats01 marker x5, gate closed, ring | no overlay |
| 2 | 0b-open | 1 | work | H | H | H | H | H | H | seats01 qr x5, gate open, ring | no overlay |
| 3 | 0b-login | 1 | work | p40 H | H | p5 H | p15 H | p5 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 4 | 0b | 1 | work | p40 H | H | p5 H | p15 H | p5 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 5 | 1 | 2 | work | p40 T2 H | H | p5 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 6 | 1b | 3 | work | p40 T2 H | H | p5 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 7 | 1b-speak-P1 | 3 | work | p40 lit1 T2 H | H | p5 lit1 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 8 | 1b-speak-P2 | 3 | work | p40 lit1 T2 H | H | p5 lit1 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 9 | 1b-speak-P3 | 3 | work | p40 lit1 T2 H | H | p5 lit1 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 10 | 1b-speak-P4 | 3 | work | p40 lit1 T2 H | H | p5 lit1 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 11 | 1b-speak-P5 | 3 | work | p40 lit1 T2 H | H | p5 lit1 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 12 | 2 | 4 | #4A3ABF | p40 OV | OV | p5 OV | p15 OV | p5 OV | p15 OV | seats01 marker x5, gate open, ring | no overlay |
| 13 | 3 | 5 | work | p40 lit8 T2 H | H | p5 lit1 T1 H | p15 lit3 H | p5 lit1 T1 H | p15 lit3 H | seats01 marker x5, gate open, ring | no overlay |
| 14 | 3-ask | 5 | work | p40 lit8 T2 H e16 | H | p5 lit1 T1 H | p15 lit3 H | p5 lit1 T1 H | p15 lit3 H | seats01 marker x5, gate open, ring | no overlay |
| 15 | 3-picked | 5 | work | p40 lit8 T2 H e16 | H | p5 lit1 T1 H | p15 lit3 H | p5 lit1 T1 H | p15 lit3 H | seats01 marker x5, gate open, ring | no overlay |
| 16 | 3-answer | 5 | work | p40 lit8 T2 H e32 | H | p5 lit1 T1 H | p15 lit3 H | p5 lit1 T1 H | p15 lit3 H | seats01 marker x5, gate open, ring | no overlay |
| 17 | 3-listen | 5 | work | p40 lit8 T2 H e64 | H | p5 lit1 T1 H | p15 lit3 H | p5 lit1 T1 H | p15 lit3 H | seats01 marker x5, gate open, ring | no overlay |
| 18 | 3-terms | 5 | work | p40 lit8 T2 H e80 | H | p5 lit1 T1 H | p15 lit3 H | p5 lit1 T1 H | p15 lit3 H | seats01 marker x5, gate open, ring | no overlay |
| 19 | 4 | 6 | #8A2F4F | p40 lit8 OV e80 | OV | p5 lit1 OV | p15 lit3 OV | p5 lit1 OV | p15 lit3 OV | seats01 marker x5, gate open, ring | no overlay |
| 20 | 5 | 7 | work | p40 T2 H A40 e160 | H | p5 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 21 | 5-nach-12 | 7 | work | p40 T2 H A40 e208 | H | p5 T1 H | p15 H | p5 T1 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 22 | 6 | 8 | work | p40 H A40 e208 | H | p5 H | p15 H | p5 H | p15 H | seats01 marker x5, gate open, ring | no overlay |
| 23 | 6-fertig | 8 | work | p40 H P8 A40 e208 | H | p5 H P1 | p15 H P3 | p5 H P1 | p15 H P3 | seats01 marker x5, gate open, ring | no overlay |
| 24 | 7 | 9 | #C98A3E | p40 P8 OV A40 e208 | OV | p5 P1 OV | p15 P3 OV | p5 P1 OV | p15 P3 OV | seats01 None x5, gate open, ring, circle | no overlay |
| 25 | 8 | 10 | work | P8 FB | FB | P1 FB | P3 FB | P1 FB | P3 FB | seats01 None x5, gate open, ring, circle | no overlay |
| 26 | 8-queue | 10 | work | P8 FB | FB | P1 FB | P3 FB | P1 FB | P3 FB | seats01 None x5, gate open, ring, circle | no overlay |
| 27 | 8-graph | 10 | work | P8 FB A4 e19 | FB | P1 FB | P3 FB | P1 FB | P3 FB | seats01 None x5, gate open, ring, circle | no overlay |
| 28 | 9 | 11 | work | H P8 Q2 FB A4 e19 | H FB | H P1 Q2 FB | H P3 FB | H P1 FB | H P3 FB | seats01 None x5, gate open, ring, circle | no overlay |

**What the sub-states change, from the recorded wall states:**
- **1b-speak-P1 … P5:** exactly one lit person: table 01's speaker, on the front segment. The master timer and phase key are the introduction key (spelled `vorstellen` in the recording, `introduce` in the port, A-10) from 1b on.
- **3 → 3-ask → 3-picked → 3-answer → 3-listen → 3-terms:** eight lit persons (one per table) throughout. The term count grows 0 → 16 → 16 → 32 → 64 → 80 (two terms per table per step), and so do the person edges (16 → 80).
- **5 → 5-nach-12:** terms 80 → 102, edges 160 → 208. Forty theme anchors (five per table) at both. The timer runs twelve minutes later.
- **6 → 6-fertig:** the eight posters appear: one each on front and back, three each on right and left.
- **8 → 8-queue → 8-graph:**
  - the speaker queue appears at 8-queue;
  - the feedback graph (4 anchors, 19 edges) appears at 8-graph;
  - posters frozen;
  - no person and no group from 8 on.
- **9:** as 8-graph plus the goodbye flag, the hint line and the two goodbye plates on the front segment.
- **Room page:** at no checkpoint does the room page draw a transition overlay (the reference manifest's room DOM facts: overlay absent at all 28). The new room must not draw one either.

**Content basis of the comparison.** The new side is rendered from the same recorded payloads and with the original event's content: layout, words and icons, supplied as an instance override in the private instance repository, never here. So a difference that remains on a sheet is a port loss, unless the issue allows it: the data source, the token look, or venue wording in instance content. Today the private instance repository has the object icons and the object-to-icon map. It has no `external-display/layout.json` and no `external-display/strings.json`; loaded as it is, it gets the generic 100 px/m default room. Both files are listed in the plan as a private task.

**Example states.** `surfaces/external_display/states.toml` declares one wall and one floor state per cue today (12 + 12) and no room state. None of the sub-states above has an example state.

Issue items, each located:

| issue item | cause | where |
|---|---|---|
| titles shrink to a strip at cues 2, 4, 7 | the comparison window was the whole 4500 x 400 ring; the overlay sizes to the window | §1-1; plan: comparison variants + example geometry |
| timer missing at cue 5 | not missing today: `wall-5` renders a timer on F and B (dump: `master_timer_phase_key` `sort`); at 400 px height its digits are 20 px high and read as missing next to the old 51 px digits; the front timer's x diverges (§1-3) | §1-3, B-2 |
| theme group with poster missing at cue 9 | today's render shows theme groups and posters at cue 9 for the tables the example fixture gives a poster; the earlier comparison predates the fixture scenario. With the reference data (replay) every table has one | §D row 9; plan: replay + fixture coverage |
| cue 2 title text differs | the title word, sentence and icon come from instance strings keyed by the cue table's `label_key`; the comparison ran the example's words against the reference instance's | §1, A-9; content, not code |
| QR/goodbye cue | QR plates present, but placed by the shifted geometry (§1-3) and the cue 9 hint line is the feedback line instead of "Goodbye" | B-4, A-9 |
| metre grid still visible at cues 5 and 9 in today's render (found here, not in the issue) | the grid fades over the 8 s room motion on a cold load (`surfaces/external_display/static/wall.js:209-223`, code-identical to the original); the gate waited 3 s | not a divergence; plan: settle wait |
