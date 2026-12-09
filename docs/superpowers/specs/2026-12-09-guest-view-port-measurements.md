# Guest view port (issue #381): measurements

State 2026-12-09, base `main` at `844a1303`. Numbers and `file:line` only; anything not
checked by a command or a file read is marked `ANNAHME:` with what to verify.

Two trees are cited:

- **new**: this repository, paths relative to the repository root.
- **original**: the previous implementation (private, read-only reference material) at the
  commit the reference renders were made from (`2da3bf02`, "show state as tested live"), cited
  as `original:<file>:<line>`. File names: `conference_app.py` (results server),
  `results_graph.py` (thought map data and SVG layout), `results.css`, `results.js`
  (carousel), `results-graph.js` (pan/zoom), `app.css` (shared entry styles),
  `app_strings.json` (wording, `en` + `de`), `landing-index.html` (the static landing page),
  `feedback_rec.py` + `feedback.html` (the feedback recording service and page).

Reference renders (kept outside the repository, never committed): the reference rig's results
and feedback surfaces at all 28 checkpoints. Phone 390x844, device scale factor 2, full page
(every phone PNG is 780 px wide). Desktop 1440 px wide, device scale factor 1; the desktop PNG
heights are 900, 959, 998, 1048, 1185, 1720 and 1814, so desktop pages were shot full page too.
`ANNAHME:` the rig's manifest says `full_page: true` for the desktop results pages of this run;
verify in the re-run's `manifest.json` (plan task 14).

## 1. Checkpoint x page matrix (old renders)

Distinct states, identified by md5 of the PNG (first 8 hex, phone / desktop):

| id | state | phone | desktop |
|---|---|---|---|
| L | landing page (event intro) | `8f1e2deb` | `3b10b990` |
| E | overview, nothing released | `43a816e4` | `6a6d11f3` |
| P | overview, all 8 tables released, posters pending (placeholder slides) | `dd8ddaf5` | `28b88254` |
| A | overview, all 8 tables with posters | `11f56caf` | `ef311129` |
| R | table 01 prologue, poster pending | `d1dcc86a` | `b5345a25` |
| RP | table 01 prologue with poster (title as heading) | `60593399` | `e94f169b` |
| G | table 01 thought map, kicker = table label only | `bb38964c` | `5336ef0e` |
| GT | table 01 thought map, kicker = table label + poster title | `435b4214` | `4e3d4afd` |
| F | feedback recording page (phone only) | `702b32f8` | — |
| 404 | page not served (no released entry, `original:conference_app.py:873-875`, `:883-885`); the rig does not shoot it | — | — |

| checkpoint | `/` (landing) | `/results/` | `/results/tisch/01/` | `.../graph/` | `/feedback/` |
|---|---|---|---|---|---|
| 0, 0b-open, 0b-login, 0b | L | E | 404 | 404 | F |
| 1, 1b, 1b-speak-P1, P2, P3, P4, P5 | L | E | 404 | 404 | F |
| 2, 3, 3-ask, 3-picked, 3-answer, 3-listen, 3-terms | L | E | 404 | 404 | F |
| 4, 5, 5-nach-12 | L | E | 404 | 404 | F |
| 6 | L | P | R | G | F |
| 6-fertig, 7 | L | A | RP | GT | F |
| 8, 8-graph, 8-queue, 9 | A (= overview) | A | RP | GT | F |

Checked facts behind the matrix (md5 over all 28 checkpoints):

- `landing-*` is byte-identical from `0` to `7` (including `6`, `6-fertig`, `7`); from `8` on it is
  byte-identical to `index-*` of `6-fertig` (the root redirects to the overview).
- `index-*` is identical from `0` to `5-nach-12` (E), differs at `6` (P), and is identical from
  `6-fertig` to `9` (A).
- The feedback page (`seat1-phone` of the feedback surface) is byte-identical at all 28 checkpoints.
- Brief premise "index at 6 = one table" is **refuted**: the `6` overview shows eight dots and a
  placeholder slide per table (all eight tables released, no poster yet). The rig never shows a
  one-table overview; the one-table state of the issue (item 3) has no old render.
- The prologue page at `6` (R) differs from `6-fertig` (RP) by the poster (placeholder vs image)
  and the heading (table label vs poster title); the thought map at `6` (G) differs from GT only
  in the kicker.
- Tables 09 and 10 never had a release (eight tables in the rig, eight dots).

Later changes in the original repository's newest state (only `conference_app.py`,
`feedback_rec.py` and `app_strings.json` of the cited files differ from `2da3bf02`, 33+/15-): an
identifier scrub (environment variable names, format/timezone from the instance loader) and one
visible change: `app_strings.json` `en.table` changed from the event's name to `"Table {nn}"`.
The port follows `2da3bf02` (the renders); the instance content for the sheets uses the
`2da3bf02` value.

## 2. Landing page (L)

Served by `original:conference_app.py:850-860` (`_root`): the static file
`original:landing-index.html` until the redirect rule holds (§6).

| # | element | original | new today |
|---|---|---|---|
| 1 | kicker: event and date | `original:landing-index.html:36` | missing (no route serves `/`; `surfaces/guest_view/app.py` has no HTTP layer) |
| 2 | h1 event title | `:37` | missing |
| 3 | sub-heading: laboratory name, day, time (three lines) | `:38` | missing |
| 4 | four intro paragraphs (what CoThinker is, what to bring) | `:41-44` | missing |
| 5 | figure: room photo with alt text | `:46` | missing |
| 6 | footer: organisation and two person names, one per line | `:47` | missing |

All six are venue/event wording or a photo of the event: instance content only (issue change c).
Look: inline `<style>` with its own hex palette and font faces (`:8-32`); the palette values equal
today's default tokens (`surfaces/design/tokens.yaml:28-35`: surface, sheet, rule, ink, muted,
accent). In the old render the photo is a broken image (its alt text is drawn in the frame) and
the font files did not load (system font); both are rig artefacts of the reference run.

## 3. Overview `/results/` (E, P, A)

`original:conference_app.py:468-500` (`render_results_page`), slides `:439-465`, order by table
number `:401-408`; script `original:results.js:5-146`.

| # | element | original | new today |
|---|---|---|---|
| 1 | kicker `results_kicker` | `:486` | missing |
| 2 | h1 `results_title` | `:487` | different: German literal `CLOSING_TITLE` (`surfaces/guest_view/app.py:38`, `:118`) |
| 3 | intro `results_intro` | `:488` | different: German literal `CLOSING_TASK` (`app.py:39`, `:119`) |
| 4 | track `ul#rg-track`, one `li.rg-slide` per table, link to `tisch/NN/` | `:491-492`, `:444-446` | different: grid of `article.app-entry`, no link, tap opens an overlay (`app.py:75-105`, `static/guest_view.js:12-30`) |
| 5 | poster image (the served, titled file) | `:447-453` | present as `img.app-poster-img` (`app.py:87-89`) |
| 6 | placeholder slide: table label + `story_heading` when no poster | `:454-457` | different: empty placeholder div (`app.py:90-91`) |
| 7 | caption: table label, title only if the image carries none, CTA `results_open` ("Read the prologue") | `:458-462` | different: table label + title, no CTA (`app.py:93-96`) |
| 8 | nav (only with more than one entry): prev arrow, one dot per table, next arrow | `:475-482` | missing |
| 9 | `results_empty` ("No prologue has been released yet."), hidden when there are entries | `:494` | different: `EMPTY_HTML` "Nothing has been released yet." without header/footer (`app.py:44-48`, `:113-114`) |
| 10 | footer `results_footer` | `:496` | missing |
| 11 | carousel script: scroll-snap, arrows, dots, arrow keys, a tapped side poster centres first, start on `#t-NN` | `original:results.js:5-146` | missing; `surfaces/guest_view/tests/test_guest_view_css.py:53-59` forbids `scroll-snap` |

Today's grid and overlay port the token-scoped closing page of the original
(`original:conference_app.py:340-366`, `render_list_page`), not the public results pages
(`surfaces/guest_view/app.py:20-24`, docstring). Premise 5 confirmed.

## 4. Prologue page `/results/tisch/NN/` (R, RP)

`original:conference_app.py:503-527` around `render_entry` `:270-316`.

| # | element | original | new today |
|---|---|---|---|
| 1 | top nav: "← All posters" (`../../#t-NN`), "Thought map →" (`graph/`) | `:514-515` | missing (no page) |
| 2 | kicker "table label · `story_heading`" | `:517` | missing |
| 3 | h1: poster title, else table label | `:508`, `:518`, `:418-422` | missing |
| 4 | poster figure, or placeholder `poster_pending` | `:288-296` | in the overlay only (`app.py:86-92`) |
| 5 | per-entry kicker, lab heading, caption: rendered, hidden by CSS | `:297-303`, `original:results.css:413-417` | different: visible in the overlay (`app.py:93-99`) |
| 6 | narration | `:304` | different: one string `table["prologue"]` (`app.py:100`) |
| 7 | one line per speaker: `ROLE:` + text, verbatim ranges wrapped | `:305-308`, `:247-267` | missing (no roles in the data) |
| 8 | ending (`"…"` when the draft has an ending mark) | `:309` | missing |
| 9 | quote | — (not on the public page) | extra: `blockquote.app-quote` (`app.py:101`) |
| 10 | save link to `NN.txt` (`save`; `en` value is empty, so invisible in the render; `de` "Als Text speichern") | `:310-311`, text route `:943-952`, body `:319-331` | missing |
| 11 | back button, hidden in single mode | `:312-313`, `original:app.css:173-175` | different: visible overlay close button (`app.py:102`) |
| 12 | bottom nav "← All posters" | `:523` | missing |
| 13 | footer | `:524` | missing |
| 14 | `body.rg-titled` when the image carries its title | `:510` | missing |

## 5. Thought map `/results/tisch/NN/graph/` (G, GT)

`original:conference_app.py:530-563`, data `original:results_graph.py:94-149`, layout
`:273-344`, SVG `:378-431`, script `original:results-graph.js:5-110`.

| # | element | original | new today |
|---|---|---|---|
| 1 | top nav: "← Prologue" (`../`), "All posters" (`../../../#t-NN`) | `:549-550` | missing (no page) |
| 2 | kicker: table label, or "table label · poster title" | `:537-539`, `:552` | missing |
| 3 | h1 `results_graph` ("Thought map"), intro `results_graph_intro` | `:553-554` | missing |
| 4 | inline SVG: theme pills (six cycled hues `tg-c0..5`), terms (font by weight), term→theme edges, untethered terms→hub dot | `original:results_graph.py:378-431` | missing |
| 5 | seat symbols P1..P5 on an outer ring (role colour disc + object icon), edges to their terms | `:356-375`, `:326-336` | missing |
| 6 | hint `results_graph_hint` under the frame | `:544` | missing |
| 7 | empty text `results_graph_empty` when the table has no terms | `:545-546` | missing |
| 8 | footer | `:559` | missing |
| 9 | pan (drag), zoom (pinch, wheel), double-tap reset, tap-to-focus | `original:results-graph.js:5-110` | missing |

Literal colours in the original graph: seat colours `original:results_graph.py:158`
(`ROLE_COLORS`, written as SVG `fill`/`stroke` attributes `:360`, `:406`), hues
`original:results.css:494-499`, frame/pill fills `:468`, `:532`, `:542`, dot `:310`, placeholder
gradient `:126`.

## 6. Landing → overview switch

| | original | new |
|---|---|---|
| rule | `/` redirects (302) to `/results/` when cue index `>= 10` AND not gone AND at least one shown table; else the landing file (`original:conference_app.py:850-860`, `RESULTS_FROM_CUE = 10` `:684`) | no route |
| phase source | the hub's `cue_pointer.json` `index` (`:688-697`) | `phase:bar` intent, payload `{"current", "phases": [{"id", "titles"}]}` (`shared/session_runtime.py:226-228`), room runtime |
| cue 10 | the 11th cue of `0, 0b, 1, 1b, 2, 3, 4, 5, 6, 7, 8, 9` = cue `8` (Feedback) | phase id `"8"` (`templates/inscribe/template.toml:187-193`), 11th of the workshop phases (`:110-200`) |

Premise 3 confirmed. A reset to phase `0` shows the landing again in both (same rule).

## 7. Feedback page `/feedback/` (F)

| # | element | original | new today |
|---|---|---|---|
| 1 | "Table NN · Seat K" | `original:feedback.html:27`, `:41` | missing |
| 2 | Speak / Done buttons (one visible at a time) | `:28-29`, `:100-129` | missing |
| 3 | status line (Recording…, Uploading…, Saved., errors) | `:30`, `:69`, `:83-106`, `:133` | missing |
| 4 | "Saved (n)" counter | `:31`, `:68` | missing |
| 5 | Retry upload button (hidden until a failed upload) | `:32`, `:93-97`, `:137` | missing |
| 6 | screen wake lock (wakeLock, else a 1 px looping canvas video) | `:33`, `:43-65` | missing |
| 7 | upload `POST /feedback/upload?t&table&seat`, body = audio, one file per upload + one index line, under one lock | `original:feedback_rec.py:95-122`, `:181-203` | missing |
| 8 | token: the room token, or the phone's own per-table token (HMAC of the hub secret over `tisch-NN`) bound to `table` | `:125-128`, `:158-169` | the phone's token is the same HMAC (`surfaces/inscribe_workshop/links.py:23-27`) |
| 9 | a separate process, own port; the front proxy routes `/feedback/` to it | `:1-30`, `:205-220` | — |

The seat phone links to it: `surfaces/inscribe_workshop/static/table.js:4006-4007`
(`/feedback/?t=…&table=NN&seat=K`). `grep -rn "/feedback/"` over `*.py *.js *.html` finds only
that line: no route serves it today.
Look: system font, light page, `#555` and `#c33` literals (`original:feedback.html:12-24`).

## 8. Data each element needs, and its source on main

| data | original source | source on main | status |
|---|---|---|---|
| which tables are public, withdrawn | `tisch-NN/freigabe.json` (`original:conference_app.py:192-222`) | `release:<nn>` intents of the release block, kind `artefact` (`blocks/release/__init__.py:79-81`) | present; but see "trigger" |
| release trigger | the hub in `--release-mode auto` wrote `freigabe.json` when the prologue was ready (rig: `prologue_path` real) | only an `action` on `release:control` releases (`blocks/release/__init__.py:61-78`); `grep -rn "release:control\|RELEASE_INTENT_ID"` finds only the block and its tests | **no sender on main** |
| release block active in cues 6-8 | hub, always | the block is listed only in phase `9` (`templates/inscribe/template.toml:198`); the host routes events to active blocks only (`shared/blocks.py:168-185`, `shared/session_runtime.py:225`) | **inactive in 6-8** |
| structured prologue (narration, lines with role + verbatim ranges, ending) | `freigabe.json` `prologue` (`:200-205`) | upstream: `write-text:scene_state` payload `prologue` = `prologue_check.render()` `{"narration", "lines": [{"role","text","verbatim"}], "ending"}` (`blocks/write_text/prologue/prologue_check.py:461-472`, `scene.py:180-183`, `blocks/write_text/__init__.py:16-17`, `:92-96`). The release record holds one string (`blocks/release/logic.py:22-26`) | premise 1: exists upstream, not in the release record |
| page language per entry | `freigabe.json` `language` (`:209-211`) | `build_gewinner` carries `language` (`prologue_orchestrator.py:404-406`); not in the release record | missing in the record |
| poster (served image, title, size, version) | `plakate/tisch-NN.json` (`:159-189`) | `poster:<nn>` payload `{"artefact","title","w","h","version"}` (`blocks/poster/poster.py:406-411`); the title strip is composed onto the image (`poster.py:20-24`), i.e. always "titled"; bytes: `Table.poster_bytes()` (`surfaces/inscribe_workshop/app.py:189`) | present |
| terms of one table (label, weight, seats) | `wand.json` terms, fallback `tisch-NN/begriffe.json` (`original:results_graph.py:98-137`) | `words-confirmed` intent of `capture-terms` (`blocks/capture_terms/__init__.py:156`, shape read in `surfaces/external_display/room_source.py:63-80`); `build_results_graph` (`blocks/graph/results.py:42-70`) is used only by the graph block's `mode = "results"` (`blocks/graph/__init__.py:145-162`), which the workshop template does not set (`templates/inscribe/template.toml:35-38`) | present as `words-confirmed`; `graph:results` not emitted in the workshop format |
| themes (name, member terms) | `wand.json` group themes / `wand-themen.json` (`:99-105`) | `graph:wall-themes` (`blocks/contrast_pairs/__init__.py:151-161`, payload `wall_themes.py:75-78`); `results.py` returns `themes: []` (`:70`). The model call is injectable only; `grep -rn "themes_call"` outside `blocks/contrast_pairs/` finds no production caller | premise 2: shape exists, **no live source on main**; waits on #344 (`ANNAHME:` #344 wires the themes call; verify on the issue) |
| seats on the map (P1..P5 only) | term `persons`/`person` filtered by `^P[1-5]$` (`original:results_graph.py:38-39`, `:74-78`) | `words-confirmed` `persons` (`room_source.py:68-70`) | present |
| seat object icons | `static/icons/icon-object-K.svg` | instance content `external-display/icons/` (`surfaces/external_display/app.py:20`, `:85-89`); the example instance ships none (`instances/example-workshop/content/` = `cue-sheet.json`, `external-display/{layout,strings}.json`, `roles.en.json`) | instance content |
| current phase | `cue_pointer.json` | `phase:bar` (§6) | present |
| wording | `app_strings.json` (`results_*`, `table`, `story_heading`, `save`, `back`, `poster_pending`, `txt_*`) | German literals in `surfaces/guest_view/app.py:38-48`, `:72`; no guest-view content in any instance | missing |
| landing content | `landing-index.html` | none | missing |

## 9. Tests and goldens that the port touches (premise 4)

| file | what it pins today | effect of the 1:1 port |
|---|---|---|
| `surfaces/guest_view/tests/test_guest_view_css.py:53-59` | index is a grid; `scroll-snap` forbidden | contradicts the carousel: replaced |
| `test_guest_view_css.py:62-106` (card width cap, back button touch target, header/grid one column, heading and first card share a left edge, rendered) | grid and overlay layout | target the grid/overlay: replaced |
| `test_guest_view_css.py:121-143` (story column, story type scale incl. `.app-quote`, back button styled, overlay scrolls) | overlay story | replaced by the prologue-page rules |
| `test_guest_view_css.py:109-118` (long titles wrap, poster never cropped) | card title, poster image | rule kept, retargeted to `.rg-cap-title` / `.rg-img` |
| `test_guest_view_css.py:29-51` | tokens exist, no colour/font/size literals | kept, extended to the new stylesheet |
| `surfaces/guest_view/tests/test_guest_view.py:40-92` | released-only, withdrawal, goldens, no action endpoint | kept in rule, goldens regenerated |
| `test_guest_view.py:95-110` | exact static file list, five states | updated to the new list |
| `surfaces/guest_view/tests/test_state_pages.py:25-49` | five state pages, token link order | updated count, rule kept |
| `surfaces/guest_view/tests/test_poster_fixtures.py:44-61` | three example posters | kept (example fixture posters) |
| `blocks/release/tests/test_release.py:33-130`, `tests/golden/release/*` | record shape v1 | extended (new keys), goldens regenerated |
| `surfaces/design/tests/test_no_hardcoded_colors.py:46-47` | generated `tokens.css` copies | one new copy appended for the feedback recorder |

`blocks/graph/results.py` keeps its tests (`tests/test_graph_one_day.py`, `tests/golden/graph/`)
unchanged: the port does not use `graph:results` (§8, design §5.3).

## 10. Today's new renders

`surfaces/guest_view/states.toml:12` lists `empty, index, story-01, story-02, story-03`; the
existing new renders are viewport shots at 390x844 and 1280x800 (not full page, not 1440, not
dsf 2). The comparison tool shoots these five fixtures at 390x844 and 1440x900, viewport only
(reference rig `shoot_new.py --part guest`, `part_guest`).
