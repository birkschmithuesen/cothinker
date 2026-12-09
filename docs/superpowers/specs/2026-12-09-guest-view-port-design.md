# Guest view: 1:1 port of the original results pages (issue #381) — design

State 2026-12-09, base `main` at `844a1303`. Measurements:
`docs/superpowers/specs/2026-12-09-guest-view-port-measurements.md` (cited as M§n). The
previous implementation is private, read-only reference material, cited as
`original:<file>:<line>` (file names in M, header).

## 1. Goal

The guest view shows exactly what the previous implementation's public results pages showed,
at every checkpoint of the original workshop, on phone and desktop: the landing page, the
overview (empty, one table, all tables with posters pending, all tables with posters), the
switch from landing to overview at the feedback cue, the prologue page per table, the thought
map per table, and the feedback recording page the seat phone links to.

Only three things change (issue #381, "What"):

- (a) **data source**: the release block's records (view intents) instead of the run folder;
  the record is extended with what the old pages showed and it does not carry yet (the full
  prologue with speaker roles, the term graph, the language);
- (b) **look**: colour, type and spacing from `surfaces/design/tokens.yaml` (ADR 0023,
  ADR 0033, AGENTS.md rule 11), no literal;
- (c) **wording**: venue and event words move to instance content.

Everything else is ported as it is: page structure, text keys, flow, URLs, scripts. Any other
difference is on the gate list (§12) and is not built without the maintainer's yes.

## 2. Single source of truth per concern

| concern | source | consequence |
|---|---|---|
| behaviour and structure | the original pages at `2da3bf02` (`original:conference_app.py:401-563`, `results_graph.py`, `results.js`, `results-graph.js`, `landing-index.html`, `feedback.html`, `feedback_rec.py`) | markup, class names, ids, link targets, script logic ported line by line; a test pins each rule |
| look | `surfaces/design/tokens.yaml` via the surface's generated `tokens.css` copy | the port's CSS reads `var(--ct-*)` only; an instance changes the look in its own `look/tokens.yaml` |
| wording | instance content `content/guest-view/strings.json` (per language), over a neutral default `surfaces/guest_view/strings.json`; landing page `content/guest-view/landing.json` | no user-visible word in Python or JS; the example instance carries invented wording; the original event's wording lives only in the private instance repository |
| data | `release:<nn>` intents (block `release`, kind `artefact`), and `phase:bar` (room runtime) | the guest view never reads a file of the run folder and never imports a block (ADR 0006, ADR 0007, `tests/test_import_boundaries.py`) |

## 3. Approaches considered

**A. Server-rendered port in `surfaces/guest_view`, fed by release records (chosen).** The page
functions of the original are ported into the surface; a duck-typed room reader (same pattern as
`surfaces/external_display/room_source.py`) hands it the `phase:bar` intent and every table's
`release:<nn>` intent; the release block's record carries the whole public snapshot (prologue,
poster, graph, language). It keeps the original's key property: what is public is a frozen
snapshot taken at release time, not the live state of a table.

**B. Read the live table boards** (`write-text:scene_state`, `poster:<nn>`, `words-confirmed`,
`graph:wall-themes`) and decide "released" in the surface. Rejected: the issue names the release
block as the data source, and a later revision or a withdrawal would leak into or disappear from
the public page without an explicit release (the original only ever published `freigabe.json`).

**C. A separate process reading persisted files** (the original's shape). Rejected: that is the
run-folder coupling the issue replaces (change a).

## 4. Units

### 4.1 `blocks/release` — record v2 (owned by #381)

`build_release(...)` gains keyword arguments and validation; the record becomes:

```json
{"released_at": 1, "withdrawn_at": null, "version": 3, "table": "01", "language": "en",
 "quote": null,
 "prologue": {"narration": "…", "lines": [{"role": "WEAVER", "text": "…", "verbatim": [[0, 9]]}],
              "ending": "…"},
 "poster": {"artefact": "poster-01.png", "title": "…", "w": 768, "h": 1088, "version": 3},
 "graph": {"terms": [{"id": "t:…", "label": "…", "weight": 2, "persons": ["P1"]}],
           "themes": [{"id": "th0", "name": "…", "term_ids": ["t:…"]}],
           "persons": ["P1", "P3"]}}
```

- `prologue` is the shape `write-text` already renders (`prologue_check.render()`, M§8). A
  malformed prologue (port of `original:conference_app.py:148-156`, `:200-205`) releases nothing:
  the action is ignored, like a missing `freigabe.json` was "no entry".
- `graph` is built by `blocks/release/public_graph.py`, a port of the data part of
  `original:results_graph.py:46-149`: labels cleaned and capped at 48 characters, a label holding
  a `P<n>` placeholder dropped, deduplicated by casefold, at most 60 terms, theme members joined by
  term id or by casefolded label, a theme without a name dropped, seats kept only when they match
  `^P[1-5]$` (no name, role or quote ever reaches the record). The input is the raw
  `words-confirmed` list and the raw `graph:wall-themes` round, as the action payload carries them.
- `language` is the table's language (`^[A-Za-z]{2,3}$`, else absent, `original:conference_app.py:209-211`).
- `build_withdrawal` nulls `quote`, `prologue` and `graph` (the public parts), keeps the rest.
- The block config gains nothing: the same `release:control` action, `kind` `accept`/`reject`,
  now with `prologue`, `graph` (`{"words": [...], "themes": {...}}`), `language` in its payload.
  A second `accept` for the same table replaces the record (how the poster joins later, as the
  original attached the poster record to the release by version).

`blocks/release/public_graph.py` is a new module inside the release block, not an import of
`blocks/graph/results.py`: a block never imports another block
(`tests/test_import_boundaries.py::test_no_cross_block_imports_under_blocks_templates_surfaces`).
`blocks/graph/results.py` stays as it is: its `graph:results` intent is not emitted in the
workshop format (M§8), so extending it would add an unused path. This is the "results-graph part
of `blocks/graph`" ownership left untouched on purpose.

The record shape is a data-model decision: it gets its own ADR (§11).

### 4.2 `surfaces/guest_view` — the pages (owned by #381)

| file | responsibility | port of |
|---|---|---|
| `strings.py` | wording for one language: default `strings.json` merged with the instance's `content/guest-view/strings.json`, re-read on every request, the last good copy kept when the instance file is broken | `original:conference_app.py:86-116`, `:731-740` |
| `strings.json` | neutral default wording, `en` and `de`, every key the pages read; no venue or event word | `original:app_strings.json` keys minus venue values |
| `entries.py` | `entries(intents)`: released, not withdrawn, well-formed records -> entries ordered by table; `phase_reached(phase_bar, from_id)` | `original:conference_app.py:192-222`, `:401-408`, `:688-697` |
| `pages.py` | `render_results_page`, `render_results_slide`, `render_results_prologue_page`, `render_entry`, `render_text`, `render_results_graph_page`, `_wrap_verbatim`, `_results_head` | `original:conference_app.py:247-331`, `:411-563` |
| `graph_svg.py` | layout and inline SVG of one thought map; seat colours and hues as classes | `original:results_graph.py:152-431` |
| `landing.py` | the landing page from `content/guest-view/landing.json` | `original:landing-index.html:1-49` |
| `app.py` | `GuestViewSurface` (kinds `artefact`, `status`), `create_router(source, ...)` with the routes of §4.4 | `original:conference_app.py:813-912` |
| `room_source.py` | `room_intents(room)`: the room's `phase:bar` and every table's `release:<nn>`, read duck-typed from a running workshop room | pattern of `surfaces/external_display/room_source.py:97-136` |
| `fixture.py` | a fixture file (JSON list of intents + poster files) as a source, for the design gate, tests and the sheets | — |
| `__main__.py` | `python -m surfaces.guest_view --fixture FILE [--phase ID] [--port N] [--language L]`: the router on its own, fed by a fixture | — |
| `build_states.py` | writes `static/states/*.html` from the example fixture (design gate files); a test asserts the committed files equal a fresh build | — |
| `static/guest_view.css` | `original:results.css` + the parts of `original:app.css` the pages use, every colour, font, size and spacing from tokens | `results.css:1-569`, `app.css:165-242` |
| `static/results.js`, `static/results-graph.js` | the two scripts, logic unchanged (comments in English, no names) | `results.js:5-146`, `results-graph.js:5-110` |

Removed (no dual structure): the grid and overlay (`app.py:75-134`, `static/guest_view.js`), the
five old state pages, their goldens (M§9).

### 4.3 `surfaces/feedback_recorder` — the feedback page (owned by #381)

A new surface package of its own, not inside `surfaces/inscribe_workshop/` (owned by #383) and not
inside `surfaces/guest_view/` (read-only by design, `test_guest_view.py:87-92` forbids any write
verb there). The original was also a separate small service with its own page
(`original:feedback_rec.py:12-14`).

| file | responsibility | port of |
|---|---|---|
| `store.py` | `FeedbackStore.save(table, seat, content_type, body, at_ms)`: one lock around "pick a free name, write atomically, append one index line" | `original:feedback_rec.py:54-122` |
| `tokens.py` | `token_ok(query, room_token, secret)`: room token, or the phone's per-table token bound to `table` | `:125-128`, `:158-169` |
| `app.py` | `create_router(run_dir, *, token, secret)` as in plan Task 12: `GET /feedback/` (page), `GET /feedback/{asset}`, `POST /feedback/upload`; every refusal a plain 404 | `:131-205` |
| `__main__.py` | `python -m surfaces.feedback_recorder --run DIR --port N` (token and secret from the environment, never logged) | `:208-247` |
| `static/feedback.html`, `feedback.js`, `feedback.css` | the page, the recorder script (wake lock, MediaRecorder, upload, retry), the look from tokens | `original:feedback.html:1-142` |
| `strings.json` | the page's words (`en`; the original page was English only) | `feedback.html:27-33`, `:41`, `:68-133` |
| `tokens.css` | generated copy (`python -m surfaces.design.build --out-dir surfaces/feedback_recorder`) | — |

The per-table token is the same HMAC as `surfaces/inscribe_workshop/links.py:23-27`. The original
duplicated it on purpose so the recorder does not depend on the hub; the port does the same and a
test pins the two functions to equal output.

The script moves out of the inline `<script>`/`<style>` into files: the CSP of the deployment
(`script-src 'self'`, `style-src 'self'`, as the results pages had,
`original:conference_app.py:664-669`) forbids inline code. This is structure, not behaviour; the
DOM ids, texts and flow stay.

### 4.4 Routes (1:1 paths)

Guest view router (public, no token, as the original `--public-results` routes):

| path | answer | original |
|---|---|---|
| `GET /` | 302 to `/results/` when the phase rule holds (§6), else the landing page; 404 without landing content | `:850-860` |
| `GET /results` | 301 to `/results/` | `:863-864` |
| `GET /results/`, `/results/index.html` | overview | `:867-869` |
| `GET /results/tisch/NN` | 301 to `/results/tisch/NN/` | `:876-877` |
| `GET /results/tisch/NN/`, `…/index.html` | prologue page; 404 when the table is not released | `:870-879` |
| `GET /results/tisch/NN/graph`, `…/graph/`, `…/graph/index.html` | thought map; same 404 rule | `:880-889` |
| `GET /results/tisch/NN.txt` | the prologue as text, `Content-Disposition: attachment; filename="prolog-tisch-NN.txt"` | `:890-892`, `:943-952` |
| `GET /results/plakat/tisch-NN-vV-titled.png` | the poster of a released table, only its current version | `:893-905` |
| `GET /results/<static>` | `guest_view.css`, `results.js`, `results-graph.js`, `tokens.css`, fonts, by allow-list | `:906-911` |
| `GET /<photo>` | the landing photo from instance content: exactly the file name `landing.json` names, nothing else | the landing page's own relative image (`landing-index.html:46`) |
| any other method | 404 | `:798-811` |

Headers as the original (`html_headers`, `plain_headers`, `landing_headers`, `:664-703`): CSP
`default-src 'self'`, `no-store`, `nosniff`, `noindex, nofollow`, `no-referrer`. The frame-ancestors
value is a router argument (instance deployment setting), default `'none'`.

The poster file name keeps the original pattern (`SERVED_IMAGE_NAME_RE`, `:71`); the new poster
always carries its title strip (M§8), so it is always the `-titled` name and the slide never repeats
the title in its caption (`:459`).

Feedback router: `GET /feedback/?t=&table=&seat=` and `POST /feedback/upload?t=&table=&seat=`,
token check before any route (`original:feedback_rec.py:171-203`).

### 4.5 Where the routers run

The guest view router needs the running room's intents, so in production it is mounted in the
workshop web app next to the external display (`surfaces/inscribe_workshop/app.py:165-167` does the
same for the wall): one `app.include_router(create_guest_router(...))` line with
`source=lambda: room_intents(room)` and `poster_source=room._poster_for`. That file belongs to #383
(D6), so #381 delivers the router and asks #383 in an issue comment to add the line (§13). The
feedback recorder needs no room: it runs as its own process, as the original did, and the
deployment's front proxy routes `/feedback/` to it (private deployment configuration, ADR 0020).

Standalone (`python -m surfaces.guest_view --fixture`) serves the same router from a fixture; the
design gate, the tests and the comparison sheets use it.

## 5. Data flow

```
write-text:scene_state ─┐
poster:<nn> ────────────┤   (table board)                     release:<nn> ──┐
words-confirmed ────────┼──> release:control accept ──> release block ──────┤
graph:wall-themes ──────┘       (sender: §5.2)          (record v2)          │
                                                                             ├─> guest view router
phase:bar (room board) ──────────────────────────────────────────────────────┘
```

### 5.1 What the guest view reads

`entries(intents)`: for each table the latest `release:<nn>` record; a withdrawn record, a record
without a well-formed `prologue`, or a `table` not matching `^\d{2}$` is no entry (the original's
"public" test, `:192-205`). Entries are sorted by table number (`:401-408`).

### 5.2 Who sends the release action (gap on main)

Nothing on main sends `release:control` (M§8). The original released automatically when the
prologue was ready (hub `--release-mode auto`), and attached the poster when it came. The port
needs the same: when a table's `write-text:scene_state` turns `ready`, the room dispatches
`release:control` `accept` into that table's runtime with the payload built from the table board
(prologue, language, `words-confirmed`, `graph:wall-themes`, `poster:<nn>` if present), and does
so again when `poster:<nn>` arrives. That code reads the table boards and lives where the room's
tables live: `surfaces/inscribe_workshop/room.py` (#383, D6). #381 defines the payload contract
(ADR, §11) and pins it with a fixture (`blocks/release/tests/fixtures/accept-payload.json`, a
table board and the action payload it yields) that #383's sender can test against. #381 ships no
helper for the sender: a surface may not import a block, so a helper in `blocks/release` could not
be called from the room.

Two prerequisites outside #381's files, listed as hand-off (§13) and gate (§12 G1):

- the room sends the action (hand-off to #383);
- the release block is active in phases `6`, `7`, `8` and `9`, not only `9`
  (`templates/inscribe/template.toml:198`), so a release at cue 6 is not dropped by the host's
  active filter. This is an edit of the workshop half of the template (shared file, not
  append-only): gate G1.

Until both land, the guest view works from fixtures (tests, design gate, sheets) and shows the
empty overview in a live room.

### 5.3 Themes

Themes come from `graph:wall-themes`. On main no production code injects the themes model call
(M§8), so a live room has no themes yet; that waits on #344. The thought map draws themes when the
record has them and draws terms, hub edges and seats without them (the original's "untethered
terms to the hub" path, `original:results_graph.py:249-251`, `:398-400`). The sheets use themes
from the reference run's data, so the comparison is not affected.

## 6. Landing → overview switch

`GET /` redirects to `/results/` iff (1) the `phase:bar` payload's `current` is at or after
`results_from_phase` (default `"8"`, a router argument like the original's `results_from_cue`) in
the payload's own ordered `phases` list, and (2) at least one entry exists. Otherwise it serves
the landing page. Without a `phase:bar` intent the rule is false (the original: no cue pointer →
landing, `:688-697`). Phase `"8"` is the original cue index 10 (M§6). A move back to phase `0`
shows the landing again.

The original also checked "not gone" (retention). Retention is not ported (gate G3), so the
condition is dropped with it.

## 7. Look (change b)

The original palette is the token default palette (M§2), so the mapping is direct:

| original | token |
|---|---|
| `--bg` | `--ct-surface` |
| `--card-bg` | `--ct-sheet` |
| `--border` | `--ct-rule` |
| `--text` | `--ct-ink` |
| `--muted` | `--ct-muted` |
| `--accent` | `--ct-accent` |
| body font Archivo | `--ct-font-sans` (Archivo) |
| heading font Unbounded 800 | `--ct-font-sans` at weight 800 (no heading-face token; gate G9) |
| font sizes (`0.72em` … `2.2rem`) | nearest of `--ct-size-xs..xxl` (14/18/20/26/30/40 px) |
| spacing, radii | nearest of `--ct-space-*`, `--ct-radius-*` |
| placeholder gradient `#4a3f86` (`results.css:126`) | `color-mix()` of `--ct-accent` and `--ct-surface` |
| dot `#5d5480` (`:310`) | `color-mix()` of `--ct-accent` and `--ct-rule` |
| map frame `#1d1930` (`:468`), pill fill `#221d36` (`:532`, `:542`) | `--ct-grid` / `--ct-accent-tint` |
| theme hues `tg-c0..c5` (`:494-499`) | `--ct-accent`, `--ct-ok`, `--ct-signal`, `--ct-warn`, `--ct-transition-3`, `--ct-muted` |
| seat colours P1..P5 (`original:results_graph.py:158`) | classes `tg-seat-1..5` -> `--ct-signal`, `--ct-muted`, `--ct-accent`, `--ct-ok`, `--ct-warn` (the same seat->token order the wall uses, `surfaces/external_display/static/login-line.js:15`) |
| feedback page: system font, white page, `#555`, `#c33` | `--ct-font-sans`, `--ct-surface`, `--ct-muted`, `--ct-danger` |
| landing page inline style (`landing-index.html:8-32`) | the same rules in `guest_view.css`, token values |

`color-mix()` over tokens introduces no literal; the existing look tests accept it (they forbid
hex, `rgb()`, `hsl()` and named colours). Layout widths in `vw`, `svh`, `rem` that are not type or
spacing (`--rg-w`, `max-width: 40rem`) stay as in the original: the token rule covers colour, type
and spacing, and `test_guest_view_css.py:47-51` checks exactly font-size, padding, margin, gap and
border-radius.

These are look differences by design (change b); on the sheets they are marked "differs (look)".

## 8. Wording (change c)

Keys (from `original:app_strings.json`): `table`, `story_heading`, `back`, `poster_pending`,
`save`, `txt_heading`, `txt_poster_title`, `txt_footer`, `results_kicker`, `results_title`,
`results_intro`, `results_open`, `results_back`, `results_prev`, `results_next`, `results_empty`,
`results_graph`, `results_graph_intro`, `results_graph_empty`, `results_graph_hint`,
`results_prologue`, `results_footer`.

- `surfaces/guest_view/strings.json`: neutral `en` + `de` defaults; generic labels as the original
  ("All posters", "Read the prologue", "Thought map", …); venue keys (`results_kicker`,
  `results_footer`, `txt_footer`) empty; `table` = `"Table {nn}"` / `"Tisch {nn}"`;
  `story_heading` = `"Prologue"` / `"Prolog"`.
- `instances/example-workshop/content/guest-view/strings.json` and `landing.json`: invented event
  wording (no real venue, person or date), no photo.
- The private instance repository: `content/guest-view/strings.json` with the original `en` and
  `de` values of `2da3bf02` (including `en.table` = the event name and `en.story_heading` = the
  laboratory name), `landing.json` with the original landing text, footer names and the photo file.
- Lookup: instance value for the page language, else default for that language, else default `en`
  (the original's `lookup_string` fallback, `original:conference_app.py:93-116`).

The feedback page's words are not venue wording; they stay as surface defaults
(`surfaces/feedback_recorder/strings.json`), overridable by `content/feedback-recorder/strings.json`.

## 9. States, fixtures and the design gate

`surfaces/guest_view/states.toml` (design gate, `tools/design_gate/reference_diff.load_states`)
gets one state per distinct page state:

| state id | page | fixture |
|---|---|---|
| `landing` | `/` before the switch | phase `5`, no release |
| `overview-empty` | `/results/` | no release |
| `overview-one` | `/results/` | one table released with poster |
| `overview-pending` | `/results/` | three tables released, no poster (cue `6`) |
| `overview-all` | `/results/` | three tables with posters |
| `root-overview` | `/` after the switch | phase `8`, three tables (redirect followed) |
| `prologue-pending` | `/results/tisch/01/` | table 01 released, no poster |
| `prologue` | `/results/tisch/01/` | with poster |
| `graph` | `/results/tisch/01/graph/` | terms, themes, seats |
| `graph-no-themes` | same | terms and seats, no themes (the live state on main, §5.3) |
| `graph-empty` | same | no terms |

and `surfaces/feedback_recorder/states.toml` one state `feedback`.

Example fixture: `surfaces/guest_view/fixtures/example.json` (invented tables 01-03, prologues
with roles from the example instance's roster, terms, themes; the existing three example posters).
Static state files are written by `python -m surfaces.guest_view.build_states` with relative asset
links so `file://` rendering works; a drift test keeps them equal to a fresh build.

## 10. Testing

- Unit, per rule (each test goes red when only its rule is removed): record v2 validation and
  graph filter (`blocks/release/tests`), entries and phase rule, every page element of M§2-M§7,
  each route and its 404/redirect, strings fallback and instance override, store and token rules.
- Fixture render test per issue state (issue acceptance): every `states.toml` entry renders
  through the router from fixture data and carries its defining elements.
- Browser (playwright chromium, skipped cleanly when absent, the pattern of
  `test_guest_view_css.py:87-106`): carousel arrows/dots/keys move the current slide; a side
  slide click centres it; the thought map pans and resets; the feedback page shows Done after
  Speak with a faked `MediaRecorder`.
- Look: no colour/font/size literal in any new stylesheet (`test_guest_view_css.py:29-51` pattern,
  `surfaces/design/tests/test_no_hardcoded_colors.py`).
- Full suite once at the end (`python3 -m pytest -q`); `stt/` untouched.

## 11. ADRs

Read: `docs/adr/README.md`, ADR 0006, 0007, 0019, 0020, 0021, 0023, 0033. No accepted ADR covers
the release record. Two decisions need a new ADR each, in their own pull request (AGENTS.md
rule 3), before the implementation PR is marked ready:

- **ADR "Release record v2"**: the public snapshot shape of §4.1, the action payload, the
  "second accept replaces" rule, the public graph filter (only labels, theme names, anonymous
  seats). Excludes approach B (§3).
- **ADR "Guest view and feedback paths"**, amending ADR 0020: adds `/` (landing or redirect),
  `/results/` (public results) and `/feedback/` (feedback recorder) to the fixed path table.
  **Conflict named:** ADR 0020 §4 requires a token on every path; the results pages were public
  in the original and stay public in the port (no guest has a token). The ADR states this
  exception; the maintainer decides (gate G6).

Numbers: the next free numbers at the time of writing are 0034 and 0035 (0030 is claimed by an
open PR); re-check before committing, the sibling chains may claim numbers too.

## 12. Gate list (deliberate differences, need the maintainer's yes; not built)

| id | difference | why it comes up | default without a yes |
|---|---|---|---|
| G1 | the release block listed in phases `6`, `7`, `8` (today only `9`) | the original released at cue 6; without it no table is public before cue 9 | not changed; live room shows the empty overview until cue 9 (and only once #383 sends the action) |
| G2 | attaching sheets that show a person's name or the event photo (landing at checkpoints `0`-`7`) to the public issue | D7 | those sheets stay in the private deliverables folder |
| G3 | retention (`until_wipe`, `until:<date>`, `export`) and the 410 "gone" page not ported | the show ran `until_wipe`, the gone page never appears in any checkpoint | not ported |
| G4 | static export of the results tree (`original:conference_app.py:590-616`) not ported | not a page state | not ported |
| G5 | the token-scoped closing page (`/app/<token>/`, list page, standalone page, `entries.json` polling, `original:conference_app.py:340-389`, `:914-941`) not ported; today's grid/overlay port of it is removed | not one of the issue's pages; the issue's overview replaces it | removed |
| G6 | results paths public without a token (ADR 0020 §4) | the original was public | ADR proposed, not merged without a yes |
| G7 | URL segments `tisch/` and `plakat/` kept in German (AGENTS.md rule 8 says English) | 1:1 URLs | kept 1:1 |
| G8 | inline `<style>` of the landing page and inline `<script>`/`<style>` of the feedback page moved to files (the landing page links `/results/tokens.css` and `/results/guest_view.css`) | look from tokens (change b) and CSP `'self'` | moved (structure only); listed so it is seen |
| G9 | a heading-face token so an instance can restore the original heading face | the token set has no heading face; headings use `--ct-font-sans` 800 | no new token |

## 13. Hand-offs to sibling chains (issue comments; agents never assign each other work)

- **#383** (owns `surfaces/inscribe_workshop/**`): (1) mount the guest view router in
  `surfaces/inscribe_workshop/app.py` (one `include_router` line, §4.5); (2) the room's auto
  release (§5.2), sending the ADR's payload. Comment on #383 with the router signature and the
  payload fixture path.
- **#382** (owns the external display): nothing; the guest view reads no display intent.
- Shared files touched append-only: `instances/example-workshop/**` (new `content/guest-view/`,
  new `[blocks.release] target`), `surfaces/design/tests/test_no_hardcoded_colors.py` (one tuple
  entry), `docs/adr/` (two new files, one README row each), the reference rig's comparison code in
  the private repository (`shoot_new.py --part guest` is #381's; `compose_comparison.py` gets a new
  function, no edits to existing ones).

## 14. Sheets (acceptance, D5/D7)

1. Re-run the reference rig once with `<out>/run/` kept (all 12 cues, 28 checkpoints).
2. Convert that run's `tisch-NN/freigabe.json`, `plakate/*` and the wall's term/theme files into a
   guest view fixture per checkpoint (private converter next to `shoot_new.py`; the fixture format
   is the public `fixture.py` format). Phase per checkpoint: `0b-*` -> `0b`, `1b-*` -> `1b`,
   `3-*` -> `3`, `5-*` -> `5`, `6-fertig` -> `6`, `8-*` -> `8`, others their own id; releases as
   the run had them at that checkpoint.
3. Shoot the new pages with the private instance's `content/guest-view/` at 390x844 dsf 2 full
   page and 1440x900 dsf 1 full page (`shoot_new.py --part guest`, extended).
4. Compose one sheet per checkpoint x page x viewport (old | new), sharing a sheet between
   checkpoints only when their old renders are byte-identical and the sheet names every checkpoint.
5. Fallback if the re-run fails: the 2026-12-07 PNGs, with the content difference named per sheet.

The PR body carries the comparison table skeleton of the plan (checkpoint x page x viewport,
verdict same / differs (look) / differs / missing / not ported + reason).
