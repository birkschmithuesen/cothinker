# Quote wall (issue #380) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A kiosk station where a group picks a question, types a crew name, speaks about three minutes, and one verbatim quote of their own words appears as a poster on a wall layout and in a public JSON feed, with per-item post-moderation by staff.

**Architecture:** Three blocks (`quote-pick`, `quote-station`, a generalised `release`) run in one `SessionRuntime` inside a new host process (`gateway/quote_wall_host.py`). The host owns the audio socket, the STT sessions, a per-instance SQLite results store and the speaking-time quota, and mounts routers the chains ship (feed, curation, upload). Pages (station, curation, the `room_display` layout `quote-wall`) talk only through models under `surfaces/contract/` (ADR 0019).

**Tech Stack:** Python 3.11, stdlib `sqlite3`/`json`/`asyncio`, FastAPI + Pydantic (+ `CORSMiddleware`, `StaticFiles`), browser ES modules with IndexedDB/WebSocket/`fetch` (no library), pytest, Playwright (Chromium), `ffmpeg` for decoding test clips.

**Spec:** `docs/superpowers/specs/2026-12-09-quote-wall-design.md` (cited as `S§n` / `S:Qn`).
**Measurements:** `docs/superpowers/specs/2026-12-09-quote-wall-measurements.md` (cited as `M:Pn`).

## Global Constraints

- Issue #380 is the only task description; anything more is "not built, follow-up" (S§2).
- Interfaces are those of S§4, exactly. A chain that needs a change stops and writes `FRAGE: ...` in its PR; it never changes an interface alone.
- Every PR says `Part of #380`; only chain F says `Closes #380`. One PR per chain, opened as draft, marked ready when green.
- Commits: `git commit -s` (DCO); no internal ids, no `Co-Authored-By:` naming a real mailbox (AGENTS.md rule 5).
- English only. Example data uses invented names only (`Blue Herons`, `example.org`, questions about "this place"). Never a real deployment, client, place, person, host name or absolute filesystem path.
- Look only from design tokens (ADR 0023): no colour, font or size literal in any new CSS; every such value is `var(--...)` from the generated `tokens.css` (or `0`, `auto`, `inherit`, `100%`).
- A block imports only `shared/` and its own package; `surfaces/` and `templates/` import no `blocks.*` and no `gateway` (`tests/test_import_boundaries.py:93-120`). No `*.py` under `templates/`.
- Audio is never written to disk server-side. No route, block or helper opens a file for PCM.
- Test command for every chain: `python3 -m pytest -q` (full suite) before marking a PR ready; each task names its targeted test file. A change under `stt/` also runs `cd stt && python -m pytest -q` (no chain here touches `stt/`).
- Tests assert one rule each; every task lists the single-rule mutants its tests kill.
- Chromium tests: `pytest.importorskip("playwright.sync_api")`, launch failure -> `pytest.skip("chromium unavailable: ...")` (pattern `surfaces/inscribe_production/tests/conftest.py:40-51`); server threads via `surfaces.contract.check._ServerThread` / `_StaticServerThread`.

## Conventions of this plan

- Every code block that becomes or changes a file starts with a location line
  `# <repo path>`. Suffixes: `(append)` = add at the end of the file;
  `(insert after: <exact existing line>)`; `(replace: <exact existing line or block>)`.
  In JavaScript, CSS and HTML blocks the same line is wrapped in that
  language's comment: `// # <path>`, `/* # <path> */`, `<!-- # <path> -->`.
  The location line is never part of the file content (in a Python file it
  may stay as the first comment line of a new file).
- New Python files start with the project header:
  `# CoThinker — <path>: <purpose>` / `# Copyright (C) 2026 the CoThinker contributors` /
  AGPL-3.0 lines as in `shared/text_match.py:1-6`. The code blocks below show
  only the first line of that header to keep the plan short; copy the other
  five lines verbatim from `shared/text_match.py:2-6` (with the contributors line).
- `Run:` commands are run from the repository root. `Expected:` names the
  pytest summary fragment that must appear.
- Every chain's Task 0 is the same gate (written out in each chain so the
  section is self-contained).

## Chains

| chain | title | owned files (summary; full list below) | depends on | PR line | acceptance commands |
|---|---|---|---|---|---|
| ADR | ADR 0034 published items; PR opens on day 1, status `proposed`, nothing waits for its merge (R3) | `docs/adr/0034-*.md`, `docs/adr/README.md` | - | `Part of #380` | `python3 scripts/check_adr_immutable.py`; `python3 -m pytest -q` |
| A | `quote_pick` block | `blocks/quote_pick/**` | - | `Part of #380` | `python3 -m pytest -q blocks/quote_pick`; `python3 -m pytest -q` |
| B | results store, public feed, retention | `shared/results_store.py`, `shared/retention.py`, `surfaces/quote_wall/feed.py`, `surfaces/contract/quote_feed.py`, their tests | - | `Part of #380` | `python3 -m pytest -q tests/test_results_store.py tests/test_retention.py surfaces/quote_wall/tests/test_feed.py tests/contract/surface/test_quote_feed_contract.py`; `python3 -m pytest -q` |
| C | curation + `release` generalisation | `blocks/release/**`, `surfaces/quote_wall/curation.py`, curation static files, `surfaces/contract/quote_curation.py`, their tests | B (Task C4 only) | `Part of #380` | `python3 -m pytest -q blocks/release surfaces/quote_wall/tests/test_curation.py surfaces/quote_wall/tests/test_curation_chromium.py`; `python3 -m pytest -q` |
| D | offline buffer, chunk upload, late transcription | `surfaces/quote_wall/{chunks,late,upload}.py`, `static/offline-buffer.js`, `surfaces/contract/station_upload.py`, their tests | - | `Part of #380` | `python3 -m pytest -q surfaces/quote_wall/tests/test_chunks.py surfaces/quote_wall/tests/test_late.py surfaces/quote_wall/tests/test_upload.py surfaces/quote_wall/tests/test_offline_buffer_chromium.py`; `python3 -m pytest -q` |
| E | speaking-time quota | `shared/speaking_quota.py`, `tests/test_speaking_quota.py` | - | `Part of #380` | `python3 -m pytest -q tests/test_speaking_quota.py`; `python3 -m pytest -q` |
| H | station flow block + contract models | `blocks/quote_station/**`, `surfaces/contract/quote_wall.py`, `surfaces/contract/models.py` (additive), `surfaces/contract/fixtures/quote_wall/**`, `surfaces/contract/fixtures/__init__.py`, regenerated spec files | - | `Part of #380` | `python3 -m pytest -q blocks/quote_station tests/test_quote_wall_contract_models.py tests/test_surface_contract_spec.py`; `python3 -m pytest -q` |
| W | `room_display` layout `quote-wall` | `surfaces/room_display/{index.html,app.js,style.css,texts.js,quote-wall.js}`, `surfaces/room_display/tests/test_room_display_quote_wall.py` | H | `Part of #380` | `python3 -m pytest -q surfaces/room_display`; `python3 -m pytest -q` |
| S | station reference page | `surfaces/quote_wall/static/{station.html,station.js,station.css,station-texts.js,keyboard.js}`, `surfaces/quote_wall/README.md`, `surfaces/quote_wall/tests/test_station_chromium.py` | D, H | `Part of #380` | `python3 -m pytest -q surfaces/quote_wall/tests/test_station_chromium.py`; `python3 -m pytest -q` |
| F | host, template, acceptance | `gateway/quote_wall_*.py`, `gateway/block_host_wiring.py` (one function), `templates/quote-wall/**`, `templates/README.md`, `surfaces/contract/generate_spec.py`, `surfaces/contract/quote-wall.openapi.json`, `surfaces/contract/README.md`, `instances/README.md`, `docs/self-hosting.md`, `tests/test_components_have_tests.py`, `.github/workflows/tests.yml` (only if R3), `tests/test_quote_wall_*.py` | A, B, C, D, E, H, W, S | `Closes #380` | `python3 -m pytest -q tests/test_quote_wall_host.py tests/test_quote_wall_template.py tests/test_quote_wall_quota.py tests/test_quote_wall_retention.py tests/test_quote_wall_cors.py tests/test_quote_wall_e2e.py tests/test_quote_wall_offline_chromium.py`; `python3 -m pytest -q` |
| G | private instance repository (generic description) | nothing in this repository | F | - (private repo) | `python3 -m shared.instance check <instance dir>`; `python3 -m gateway.quote_wall_host check <instance dir>` |

Parallelism: ADR, A, B, C (Tasks C1-C3), D, E, H start on day 1. W starts when
H is merged; S when D and H are merged; C4 when B is merged; F when all of
A, B, C, D, E, H, W, S are merged; G when F is merged.

## File ownership table

Every file any chain creates or edits; exactly one owner, except the hotspots
marked **HS** (see next section).

| file | owner | action |
|---|---|---|
| `docs/adr/0034-published-items-post-moderation.md` | ADR | create |
| `docs/adr/README.md` | ADR | edit (one row) |
| `blocks/quote_pick/__init__.py` | A | create |
| `blocks/quote_pick/pick.py` | A | create |
| `blocks/quote_pick/reply.py` | A | create |
| `blocks/quote_pick/prompts/pick.en.md` | A | create |
| `blocks/quote_pick/prompts/pick.de.md` | A | create |
| `blocks/quote_pick/README.md` | A | create |
| `blocks/quote_pick/tests/test_quote_pick.py` | A | create |
| `blocks/quote_pick/tests/test_quote_pick_block.py` | A | create |
| `shared/results_store.py` | B | create |
| `shared/retention.py` | B | create |
| `surfaces/contract/quote_feed.py` | B | create |
| `surfaces/quote_wall/feed.py` | B | create |
| `surfaces/quote_wall/__init__.py` | **HS** B, C, D, S | create, byte-identical |
| `surfaces/quote_wall/tests/test_feed.py` | B | create |
| `tests/test_results_store.py` | B | create |
| `tests/test_retention.py` | B | create |
| `tests/contract/surface/test_quote_feed_contract.py` | B | create |
| `blocks/release/logic.py` | C | edit (append) |
| `blocks/release/__init__.py` | C | edit |
| `blocks/release/README.md` | C | edit |
| `blocks/release/tests/test_release_items.py` | C | create |
| `surfaces/contract/quote_curation.py` | C | create |
| `surfaces/quote_wall/curation.py` | C | create |
| `surfaces/quote_wall/static/curation.html` | C | create |
| `surfaces/quote_wall/static/curation.js` | C | create |
| `surfaces/quote_wall/static/curation.css` | C | create |
| `surfaces/quote_wall/static/curation-texts.js` | C | create |
| `surfaces/quote_wall/static/tokens.css` | **HS** C, S | generate, byte-identical |
| `surfaces/design/tests/test_no_hardcoded_colors.py` | C | edit (one entry in `GENERATED_SURFACE_COPIES`) |
| `surfaces/quote_wall/tests/test_curation.py` | C | create |
| `surfaces/quote_wall/tests/test_curation_chromium.py` | C | create |
| `surfaces/quote_wall/chunks.py` | D | create |
| `surfaces/quote_wall/late.py` | D | create |
| `surfaces/quote_wall/upload.py` | D | create |
| `surfaces/quote_wall/static/offline-buffer.js` | D | create |
| `surfaces/contract/station_upload.py` | D | create |
| `surfaces/quote_wall/tests/test_chunks.py` | D | create |
| `surfaces/quote_wall/tests/test_late.py` | D | create |
| `surfaces/quote_wall/tests/test_upload.py` | D | create |
| `surfaces/quote_wall/tests/offline_harness.html` | D | create |
| `surfaces/quote_wall/tests/test_offline_buffer_chromium.py` | D | create |
| `shared/speaking_quota.py` | E | create |
| `tests/test_speaking_quota.py` | E | create |
| `blocks/quote_station/__init__.py` | H | create |
| `blocks/quote_station/flow.py` | H | create |
| `blocks/quote_station/README.md` | H | create |
| `blocks/quote_station/tests/test_flow.py` | H | create |
| `blocks/quote_station/tests/test_quote_station_block.py` | H | create |
| `surfaces/contract/quote_wall.py` | H | create |
| `surfaces/contract/models.py` | **HS** H only | edit (additive) |
| `surfaces/contract/fixtures/quote_wall/__init__.py` | H | create |
| `surfaces/contract/fixtures/__init__.py` | H | edit (one branch) |
| `surfaces/contract/openapi.json` | **HS** H, then F | regenerate |
| `surfaces/contract/asyncapi.yaml` | **HS** H, then F | regenerate |
| `tests/test_quote_wall_contract_models.py` | H | create |
| `surfaces/room_display/index.html` | W | edit |
| `surfaces/room_display/app.js` | W | edit |
| `surfaces/room_display/quote-wall.js` | W | create |
| `surfaces/room_display/style.css` | W | edit (append) |
| `surfaces/room_display/texts.js` | W | edit |
| `surfaces/room_display/README.md` | W | edit (append) |
| `surfaces/room_display/tests/test_room_display_quote_wall.py` | W | create |
| `surfaces/quote_wall/static/station.html` | S | create |
| `surfaces/quote_wall/static/station.js` | S | create |
| `surfaces/quote_wall/static/station.css` | S | create |
| `surfaces/quote_wall/static/station-texts.js` | S | create |
| `surfaces/quote_wall/static/keyboard.js` | S | create |
| `surfaces/quote_wall/README.md` | S | create |
| `surfaces/quote_wall/tests/test_station_chromium.py` | S | create |
| `gateway/quote_wall_config.py` | F | create |
| `gateway/quote_wall_fixture_engine.py` | F | create |
| `gateway/quote_wall_host.py` | F | create |
| `gateway/block_host_wiring.py` | F | edit (`InfomaniakLlm.__init__`/`complete`, `default_llm_for`) |
| `templates/quote-wall/template.toml` | F | create |
| `templates/quote-wall/README.md` | F | create |
| `templates/README.md` | F | edit (one row) |
| `tests/test_components_have_tests.py` | F | edit (one allow-list entry) |
| `surfaces/contract/generate_spec.py` | F | edit |
| `surfaces/contract/quote-wall.openapi.json` | F | generate |
| `surfaces/contract/README.md` | F | edit |
| `instances/README.md` | F | edit (append) |
| `docs/self-hosting.md` | F | edit (append) |
| `.github/workflows/tests.yml` | F | edit only if Task F0 finds no `ffmpeg` |
| `tests/test_quote_wall_config.py` | F | create |
| `tests/test_quote_wall_fixture_engine.py` | F | create |
| `tests/test_quote_wall_host.py` | F | create |
| `tests/test_quote_wall_llm_wiring.py` | F | create |
| `tests/test_quote_wall_template.py` | F | create |
| `tests/test_quote_wall_quota.py` | F | create |
| `tests/test_quote_wall_retention.py` | F | create |
| `tests/test_quote_wall_e2e.py` | F | create |
| `tests/test_quote_wall_offline_chromium.py` | F | create |
| `tests/test_quote_wall_cors.py` | F | create (R2) |
| `tests/quote_wall_harness.py` | F | create (shared test helpers, not a test file) |
| `instances/example-quote-wall/instance.toml` | F | create |
| `tests/test_quote_wall_contract_models.py` | F | edit (append one test in F7, after H is merged) |
| `surfaces/contract/openapi.json`, `surfaces/contract/asyncapi.yaml` | F | regenerate in F7 (hotspot, after H) |

## Hotspots and merge order

| hotspot | rule |
|---|---|
| `surfaces/contract/models.py` | Only H edits it, additively (one field, one union member). |
| `surfaces/contract/openapi.json`, `asyncapi.yaml` | Never hand-edited. H regenerates in its PR, F regenerates in its PR. Before review: `git fetch origin`, `git rebase origin/main`, `python3 -m surfaces.contract.generate_spec`, commit the result. |
| `surfaces/quote_wall/__init__.py` | Exactly this content, byte for byte, in every chain that creates it (B, C, D, S); a second identical add merges cleanly: see the block right below. |
| `surfaces/quote_wall/static/tokens.css` | Generated only: `python -m surfaces.design.build --out-dir surfaces/quote_wall/static`. C and S each run it; identical output merges cleanly. If the outputs differ after a rebase, regenerate and commit. |
| `docs/adr/README.md` | Only the ADR chain. |

```python
# surfaces/quote_wall/__init__.py
# CoThinker — surfaces/quote_wall/: the quote wall's routers and reference pages (issue #380)
```

Merge order: H before W and S; D before S; B before C4; every one of A, B, C,
D, E, H, W, S before F; F before G. The ADR PR is not on this path (R3, review
round 1): it opens on day 1 with status `proposed`, B and C name
"ADR 0034 (proposed, PR #<n>)" in their PR body and do not wait for its merge;
the maintainer accepts and merges it whenever they give the go (AGENTS.md
rule 4). No chain links the ADR file before it is on `main`. Every chain rebases
onto the newest `origin/main` before asking for review ("additive only").

## Single sources of truth

| concern | source | standard tool |
|---|---|---|
| look | `surfaces/design/tokens.yaml` -> generated `tokens.css` | `surfaces.design.build` |
| words | `station-texts.js` (S), `curation-texts.js` (C), `room_display/texts.js` (W) | - |
| questions, criteria | `quote-station` / `quote-pick` block config, template default + `[blocks.<id>]` override | `shared.templates.merged_block_config` |
| wire shapes | `surfaces/contract/*.py` Pydantic models -> generated OpenAPI/AsyncAPI | FastAPI, Pydantic |
| block payloads | S§4.1-4.3 (copied into each block README) | - |
| verbatim rule | `shared/text_match.is_verbatim` | - |
| published items, transcripts | `results.sqlite3` via `shared/results_store.py` | stdlib `sqlite3` |
| quota | `quota.json` via `shared/speaking_quota.py` | stdlib `json`, `os.replace` |
| host config keys | `gateway/quote_wall_config.py` | stdlib `tomllib` |
| offline buffer | `surfaces/quote_wall/static/offline-buffer.js` | IndexedDB |

---

## Chain ADR — ADR 0034: published items with an active flag

Branch `380-quote-wall-adr-0034`. PR title "ADR 0034: published items with an
active flag in a per-instance store (post-moderation)", body `Part of #380`.
Depends on nothing. Open it on day 1, status `proposed`. Its merge needs the
maintainer's explicit go (AGENTS.md rule 4) and blocks no chain: B and C cite
it as "ADR 0034 (proposed, PR #<n>)" and merge without waiting (R3).

### Task ADR0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** `ls docs/adr` and `gh pr list -R birkschmithuesen/cothinker --state open --search "ADR in:title"`. Expected: no file and no open PR uses number `0034`. If one does, take the next free number and use it everywhere in this chain and in the PR bodies of B and C; write the number into the PR body.

### Task ADR1: write the ADR

**Files:**
- Create: `docs/adr/0034-published-items-post-moderation.md`
- Modify: `docs/adr/README.md` (one row after the `0033` row)

- [ ] **Step 1: Write the ADR**

```markdown
# docs/adr/0034-published-items-post-moderation.md
# ADR 0034: Published items with an active flag in a per-instance store (post-moderation)

- **Status:** proposed
- **Date:** 2026-12-09

## Context

Source: issue #380 (quote wall), building blocks 2 and 3.

The `release` block publishes a result per table as an in-memory record with
`released_at`/`withdrawn_at` and the fields `quote`/`prologue`
(`blocks/release/logic.py`). Nothing survives a restart, and the shape only
fits one workshop format. Issue #380 needs quotes that go live at once, stay
live across restarts, appear in a public feed, and can be deactivated and
re-activated one by one by staff.

## Decision

A published result is a **published item** `{id, kind, active, published_at,
changed_at, payload}`. The `release` block gains a mode `items` in which it
publishes every picked quote at once (post-moderation, no pre-approval queue),
keeps the items in one SQLite file per instance data directory
(`shared/results_store.py`), and toggles `active` on a `release:item` user
action. The existing per-table mode stays the default and keeps its shape. A
read-only public feed lists only active items, with a `schema_version`, and
answers cross-origin requests only for origins the instance lists.

## Consequences

- Published items survive restarts; deactivation reaches every reader of the
  store (wall, feed) without a second copy of the state.
- The instance data directory now holds personal data (transcripts, crew
  names); its deletion date is instance configuration (`delete_after`).
- The feed schema is a public API: an incompatible change raises
  `schema_version`.

## Rejected options

- A pre-approval queue: the issue asks for post-moderation; quotes go live at once.
- A second, parallel "publish" block next to `release`: two notions of "published".
- JSON state files per item (`StateStore`): no query for "active, newest
  first" and no safe concurrent reader for the feed.
- Rewriting the per-table shape into items: breaks InScribe and the guest view
  for no gain.
```

- [ ] **Step 2: Add the index row**

```markdown
# docs/adr/README.md (insert after: | [0033](0033-dark-default-look-light-theme.md) | The dark look is the default, the light look is a theme | proposed |)
| [0034](0034-published-items-post-moderation.md) | Published items with an active flag in a per-instance store (post-moderation) | proposed |
```

- [ ] **Step 3: Run the ADR checks**

Run: `python3 scripts/check_adr_immutable.py`
Expected: exit code 0.
Run: `python3 -m pytest -q`
Expected: `passed`, no `failed`.

- [ ] **Step 4: Commit**

```bash
git add docs/adr/0034-published-items-post-moderation.md docs/adr/README.md
git commit -s -m "docs(adr): 0034 published items with an active flag (post-moderation)"
```

Mutants: none (documentation only).

---

## Chain A — `quote_pick` block

Branch `380-quote-wall-a-quote-pick`. PR body: what the block does, why
(issue #380 block 1), `Part of #380`. Depends on nothing.

Interface (S§4.1): consumes `block_output` with `contribution_ready`; returns
`block_output` `{"from": "quote-pick", "quote_picked": {...}}` or
`{"from": "quote-pick", "quote_none": {...}}`. Config: `criteria` (list of
non-empty strings, required), `min_words` (default 5), `max_words` (default
25), `max_sentences` (default 2). Trace events: `quote_pick_dropped`
(`reason` = `not_verbatim` | `not_whole_sentence` | `too_short` | `too_long`),
`quote_pick_model_failed`, `quote_pick_fallback`.

### Task A0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify the premises this chain uses still hold: `shared/text_match.py` still exports `is_verbatim(quote, text, min_len)` and `normalise(s)` (M:P1); `shared/llm.py` `LlmPort.complete(system, user, *, timeout_s=60)` (M:P14); `blocks/quote_pick/` does not exist. On a mismatch: stop, write `FRAGE: <what differs>` in the PR.

### Task A1: sentence units, verification, fallback, ranking (pure)

**Files:**
- Create: `blocks/quote_pick/pick.py`
- Test: `blocks/quote_pick/tests/test_quote_pick.py`

**Interfaces:**
- Consumes: `shared.text_match.is_verbatim`, `shared.text_match.normalise`.
- Produces: `MIN_WORDS = 5`, `MAX_WORDS = 25`, `MAX_SENTENCES = 2`; `Unit(start, end, first, last, text)` with `.words`; `sentence_spans(text) -> list[tuple[int, int]]`; `units(text, *, min_words, max_words, max_sentences) -> list[Unit]`; `verify(candidate, transcript, *, min_words, max_words, max_sentences) -> Unit | str`; `fallback(transcript, *, min_words, max_words, max_sentences) -> Unit | None`; `rank(valid: Sequence[tuple[Unit, int]]) -> Unit | None`.

- [ ] **Step 1: Write the failing tests**

```python
# blocks/quote_pick/tests/test_quote_pick.py
# CoThinker — tests for blocks/quote_pick/pick.py (issue #380)
"""python3 -m pytest -q blocks/quote_pick/tests/test_quote_pick.py

One rule per test. The verbatim test is the mutation-killing test the issue
asks for: a paraphrase must be dropped, and dropped *as* not verbatim."""
from __future__ import annotations

from blocks.quote_pick.pick import Unit, fallback, rank, sentence_spans, units, verify

LAKE = "We met here every summer as children. The lake should stay open for everyone."


def words(n: int) -> str:
    """A sentence of exactly n words."""
    return " ".join(["word"] * (n - 1) + ["end."])


def test_sentences_are_split_after_end_punctuation():
    assert [LAKE[a:b] for a, b in sentence_spans(LAKE)] == [
        "We met here every summer as children.", "The lake should stay open for everyone."]


def test_paraphrase_is_dropped_as_not_verbatim():
    assert verify("The lake must stay open to everybody.", LAKE) == "not_verbatim"


def test_verbatim_fragment_is_dropped_as_not_whole_sentence():
    assert verify("should stay open for everyone.", LAKE) == "not_whole_sentence"


def test_whole_sentence_is_accepted_with_its_exact_span():
    unit = verify("The lake should stay open for everyone.", LAKE)
    assert (unit.start, unit.end, unit.first, unit.last) == (38, 77, 1, 1)


def test_two_adjacent_sentences_form_one_unit():
    unit = verify(LAKE, LAKE)
    assert (unit.first, unit.last) == (0, 1)


def test_three_sentences_are_not_one_unit():
    text = "One two three four five. Six seven eight nine ten. Eleven twelve thirteen fourteen fifteen."
    assert verify(text, text) == "not_whole_sentence"


def test_verification_ignores_typographic_quotes_and_case():
    assert isinstance(verify("“the LAKE should stay open for everyone.”", LAKE), Unit)


def test_four_words_are_too_short():
    text = f"{words(4)} {words(9)}"
    assert verify(words(4), text) == "too_short"


def test_five_words_are_enough():
    text = f"{words(5)} {words(30)}"
    assert isinstance(verify(words(5), text), Unit)


def test_twenty_five_words_are_allowed():
    text = f"{words(25)} {words(30)}"
    assert isinstance(verify(words(25), text), Unit)


def test_twenty_six_words_are_too_long():
    text = f"{words(26)} {words(30)}"
    assert verify(words(26), text) == "too_long"


def test_units_keep_only_units_within_bounds():
    text = f"{words(4)} {words(26)}"
    assert units(text) == []


def test_fallback_picks_the_longest_unit_within_bounds():
    a, b, c = words(22), words(8), words(12)
    unit = fallback(f"{a} {b} {c}")
    assert unit.text == a


def test_fallback_breaks_a_length_tie_by_the_earlier_unit():
    a, b = words(9), words(9)
    text = f"{a} {words(30)} {b}"
    assert fallback(text).start == 0


def test_fallback_without_any_unit_in_bounds_is_none():
    assert fallback(words(3)) is None


def test_rank_prefers_higher_relevance_over_length():
    short, long_ = Unit(0, 10, 0, 0, words(6)), Unit(11, 40, 1, 1, words(20))
    assert rank([(long_, 3), (short, 5)]) is short


def test_rank_breaks_a_relevance_tie_by_length():
    short, long_ = Unit(0, 10, 0, 0, words(6)), Unit(11, 40, 1, 1, words(20))
    assert rank([(short, 4), (long_, 4)]) is long_


def test_rank_of_nothing_is_none():
    assert rank([]) is None
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q blocks/quote_pick/tests/test_quote_pick.py`
Expected: `ModuleNotFoundError: No module named 'blocks.quote_pick'` (collection error).

- [ ] **Step 3: Implement**

```python
# blocks/quote_pick/pick.py
# CoThinker — blocks/quote_pick/pick.py: sentence units, verbatim check, fallback, ranking
"""Pure rules of the quote pick (issue #380, design spec Q2-Q5).

A *unit* is one sentence of the transcript or two adjacent sentences. A model
candidate counts only when it is verbatim in the transcript
(`shared.text_match.is_verbatim`, the one shared check) AND equal, after the
same normalisation, to one unit -- two rules, two drop reasons. Word bounds
are inclusive and counted with `str.split()`."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Sequence, Union

from shared.text_match import is_verbatim, normalise

MIN_WORDS = 5
MAX_WORDS = 25
MAX_SENTENCES = 2
_SENTENCE = re.compile(r"\S.*?(?:[.!?…](?=\s|\Z)|\Z)", re.S)
_UNBOUNDED = 10 ** 6


@dataclass(frozen=True)
class Unit:
    start: int
    end: int
    first: int
    last: int
    text: str

    @property
    def words(self) -> int:
        return len(self.text.split())


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) character offsets of every sentence of `text`."""
    return [(m.start(), m.end()) for m in _SENTENCE.finditer(text)]


def units(text: str, *, min_words: int = MIN_WORDS, max_words: int = MAX_WORDS,
          max_sentences: int = MAX_SENTENCES) -> list[Unit]:
    """Every run of 1..max_sentences adjacent sentences within the word bounds,
    in transcript order."""
    spans = sentence_spans(text)
    out: list[Unit] = []
    for i in range(len(spans)):
        for j in range(i, min(i + max_sentences, len(spans))):
            start, end = spans[i][0], spans[j][1]
            unit = Unit(start, end, i, j, text[start:end])
            if min_words <= unit.words <= max_words:
                out.append(unit)
    return out


def verify(candidate: object, transcript: str, *, min_words: int = MIN_WORDS,
           max_words: int = MAX_WORDS, max_sentences: int = MAX_SENTENCES) -> Union[Unit, str]:
    """The unit `candidate` is, or the reason it is dropped:
    `not_verbatim`, `not_whole_sentence`, `too_short`, `too_long`."""
    if not isinstance(candidate, str) or not is_verbatim(candidate, transcript, min_len=1):
        return "not_verbatim"
    wanted = normalise(candidate).strip("\"'").strip()
    for unit in units(transcript, min_words=0, max_words=_UNBOUNDED, max_sentences=max_sentences):
        if normalise(unit.text) == wanted:
            if unit.words < min_words:
                return "too_short"
            if unit.words > max_words:
                return "too_long"
            return unit
    return "not_whole_sentence"


def fallback(transcript: str, *, min_words: int = MIN_WORDS, max_words: int = MAX_WORDS,
             max_sentences: int = MAX_SENTENCES) -> Optional[Unit]:
    """The longest unit within bounds; a tie goes to the earlier unit."""
    found = units(transcript, min_words=min_words, max_words=max_words, max_sentences=max_sentences)
    if not found:
        return None
    return max(found, key=lambda u: (u.words, -u.start))


def rank(valid: Sequence[tuple[Unit, int]]) -> Optional[Unit]:
    """Highest relevance first, then more words, then earlier in the transcript."""
    if not valid:
        return None
    return min(valid, key=lambda pair: (-pair[1], -pair[0].words, pair[0].start))[0]
```

Also create the package marker so the import resolves (the block class follows in A3):

```python
# blocks/quote_pick/__init__.py
# CoThinker — blocks/quote_pick/: propose one verbatim quote per contribution (issue #380)
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q blocks/quote_pick/tests/test_quote_pick.py`
Expected: `18 passed`.

- [ ] **Step 5: Commit**

```bash
git add blocks/quote_pick/__init__.py blocks/quote_pick/pick.py blocks/quote_pick/tests/test_quote_pick.py
git commit -s -m "feat(quote-pick): sentence units, verbatim and whole-sentence checks, fallback, ranking"
```

Mutants killed (each by the named test): verbatim check bypassed (`is_verbatim` -> `True`) / paraphrase accepted -> `test_paraphrase_is_dropped_as_not_verbatim`; whole-sentence check dropped (accept any verbatim substring) -> `test_verbatim_fragment_is_dropped_as_not_whole_sentence`; `min_words <= ` -> `<` -> `test_five_words_are_enough`; `< min_words` -> `<=` / bound 4 -> `test_four_words_are_too_short`; `<= max_words` -> `<` -> `test_twenty_five_words_are_allowed`; bound 26 -> `test_twenty_six_words_are_too_long`; fallback `max` -> `min` (shortest) -> `test_fallback_picks_the_longest_unit_within_bounds`; tie-break dropped -> `test_fallback_breaks_a_length_tie_by_the_earlier_unit`; `max_sentences` ignored -> `test_three_sentences_are_not_one_unit`; ranking by length first -> `test_rank_prefers_higher_relevance_over_length`; length tie-break dropped -> `test_rank_breaks_a_relevance_tie_by_length`.

### Task A2: the model reply and the prompt

**Files:**
- Create: `blocks/quote_pick/reply.py`, `blocks/quote_pick/prompts/pick.en.md`, `blocks/quote_pick/prompts/pick.de.md`
- Test: `blocks/quote_pick/tests/test_quote_pick.py` (append)

**Interfaces:**
- Produces: `REPLY_SCHEMA: dict` (strict JSON schema, used by F for the EU endpoint); `parse_reply(raw: str) -> list[tuple[str, int]]` (raises `ValueError`); `system_prompt(language: str, criteria: Sequence[str], *, min_words: int, max_words: int) -> str`; `user_prompt(question: str, transcript: str) -> str` (JSON).

- [ ] **Step 1: Write the failing tests**

```python
# blocks/quote_pick/tests/test_quote_pick.py (append)
import json

import pytest

from blocks.quote_pick.reply import REPLY_SCHEMA, parse_reply, system_prompt, user_prompt


def test_reply_is_parsed_into_text_and_relevance():
    raw = json.dumps({"candidates": [{"text": "A b c d e.", "relevance": 4}]})
    assert parse_reply(raw) == [("A b c d e.", 4)]


def test_reply_relevance_is_clamped_to_one_to_five():
    raw = json.dumps({"candidates": [{"text": "x", "relevance": 9}, {"text": "y", "relevance": 0}]})
    assert [r for _, r in parse_reply(raw)] == [5, 1]


def test_reply_without_a_candidates_list_is_an_error():
    with pytest.raises(ValueError):
        parse_reply(json.dumps({"quote": "x"}))


def test_every_configured_criterion_reaches_the_prompt():
    prompt = system_prompt("en", ["Speaks about the future", "Names a place"], min_words=5, max_words=25)
    assert "- Speaks about the future" in prompt and "- Names a place" in prompt


def test_prompt_states_the_configured_word_bounds():
    prompt = system_prompt("en", ["c"], min_words=6, max_words=20)
    assert "between 6 and 20 words" in prompt


def test_unknown_language_falls_back_to_the_english_prompt():
    assert system_prompt("fr", ["c"], min_words=5, max_words=25) == system_prompt("en", ["c"], min_words=5, max_words=25)


def test_user_prompt_carries_question_and_transcript():
    assert json.loads(user_prompt("Q?", "T.")) == {"question": "Q?", "transcript": "T."}


def test_reply_schema_requires_text_and_relevance():
    item = REPLY_SCHEMA["properties"]["candidates"]["items"]
    assert item["required"] == ["text", "relevance"]
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q blocks/quote_pick/tests/test_quote_pick.py`
Expected: collection error `No module named 'blocks.quote_pick.reply'`.

- [ ] **Step 3: Implement**

```python
# blocks/quote_pick/reply.py
# CoThinker — blocks/quote_pick/reply.py: prompt in, candidates out
"""The model's side of the quote pick: the prompt it gets and the reply shape
it must give. The criteria are configuration (template default, instance
override), never code; this module only formats them."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

PROMPTS = Path(__file__).resolve().parent / "prompts"

REPLY_SCHEMA = {
    "type": "object",
    "properties": {"candidates": {"type": "array", "items": {
        "type": "object",
        "properties": {"text": {"type": "string"},
                       "relevance": {"type": "integer", "minimum": 1, "maximum": 5}},
        "required": ["text", "relevance"],
        "additionalProperties": False}}},
    "required": ["candidates"],
    "additionalProperties": False,
}


def parse_reply(raw: str) -> list[tuple[str, int]]:
    data = json.loads(raw)
    candidates = data.get("candidates") if isinstance(data, dict) else None
    if not isinstance(candidates, list):
        raise ValueError("reply carries no candidates list")
    out: list[tuple[str, int]] = []
    for c in candidates:
        rel = c.get("relevance") if isinstance(c, dict) else None
        if isinstance(c, dict) and isinstance(c.get("text"), str) and isinstance(rel, int) \
                and not isinstance(rel, bool):
            out.append((c["text"], max(1, min(5, rel))))
    return out


def system_prompt(language: str, criteria: Sequence[str], *, min_words: int, max_words: int) -> str:
    path = PROMPTS / f"pick.{language}.md"
    if not path.is_file():
        path = PROMPTS / "pick.en.md"
    return path.read_text(encoding="utf-8").format(
        criteria="\n".join(f"- {c}" for c in criteria), min_words=min_words, max_words=max_words)


def user_prompt(question: str, transcript: str) -> str:
    return json.dumps({"question": question, "transcript": transcript}, ensure_ascii=False)
```

```markdown
# blocks/quote_pick/prompts/pick.en.md
You choose a quote for a poster from what a group said.

The group answered one question. The user message is JSON with the keys "question" and "transcript".

Propose up to five candidates. Every candidate must be copied character for character from the transcript: one whole sentence, or two sentences that follow each other, together between {min_words} and {max_words} words. Never shorten, merge, correct or rephrase. A candidate that is not an exact copy is thrown away.

Give each candidate a relevance from 1 (barely about the question) to 5 (answers it directly), judged by these criteria:
{criteria}

Answer with JSON only: an object with the key "candidates", a list of objects with the keys "text" (the copied sentence or sentences) and "relevance" (an integer from 1 to 5).
```

```markdown
# blocks/quote_pick/prompts/pick.de.md
Du wählst aus dem, was eine Gruppe gesagt hat, ein Zitat für ein Plakat.

Die Gruppe hat eine Frage beantwortet. Die Nutzernachricht ist JSON mit den Schlüsseln "question" und "transcript".

Schlage bis zu fünf Kandidaten vor. Jeder Kandidat muss Zeichen für Zeichen aus dem Transkript kopiert sein: ein ganzer Satz oder zwei aufeinanderfolgende Sätze, zusammen zwischen {min_words} und {max_words} Wörtern. Nie kürzen, zusammenfügen, korrigieren oder umformulieren. Ein Kandidat, der keine genaue Kopie ist, wird verworfen.

Gib jedem Kandidaten eine Relevanz von 1 (kaum zur Frage) bis 5 (beantwortet sie direkt), beurteilt nach diesen Kriterien:
{criteria}

Antworte nur mit JSON: ein Objekt mit dem Schlüssel "candidates", einer Liste von Objekten mit den Schlüsseln "text" (der kopierte Satz oder die Sätze) und "relevance" (eine ganze Zahl von 1 bis 5).
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q blocks/quote_pick/tests/test_quote_pick.py`
Expected: `26 passed`.

- [ ] **Step 5: Commit**

```bash
git add blocks/quote_pick/reply.py blocks/quote_pick/prompts blocks/quote_pick/tests/test_quote_pick.py
git commit -s -m "feat(quote-pick): prompt with configured criteria and a strict reply shape"
```

Mutants killed: criteria hard-coded / not rendered -> `test_every_configured_criterion_reaches_the_prompt`; bounds not passed -> `test_prompt_states_the_configured_word_bounds`; relevance unclamped -> `test_reply_relevance_is_clamped_to_one_to_five`; silent empty list on a malformed reply -> `test_reply_without_a_candidates_list_is_an_error`.

### Task A3: the block

**Files:**
- Modify: `blocks/quote_pick/__init__.py` (replace the one-line marker with the block)
- Create: `blocks/quote_pick/README.md`
- Test: `blocks/quote_pick/tests/test_quote_pick_block.py`

**Interfaces:**
- Consumes: `pick.verify`, `pick.fallback`, `pick.rank`, `reply.parse_reply`, `reply.system_prompt`, `reply.user_prompt`; `shared.blocks.BlockContext`, `BLOCK_API_VERSION`, `BlockError`; `shared.modules.CoreEvent`.
- Produces: `BLOCK_ID = "quote-pick"`, `QuotePickBlock`, `make_block()`; the events of S§4.1.

- [ ] **Step 1: Write the failing tests**

```python
# blocks/quote_pick/tests/test_quote_pick_block.py
# CoThinker — level-1 tests for the quote-pick block (issue #380)
"""python3 -m pytest -q blocks/quote_pick/tests/test_quote_pick_block.py"""
from __future__ import annotations

import json

import pytest

from blocks.quote_pick import QuotePickBlock
from shared.blocks import BlockContext, BlockError
from shared.modules import CoreEvent, StateStore

LAKE = "We met here every summer as children. The lake should stay open for everyone."
CONFIG = {"criteria": ["Speaks about the place"]}


class FakeLlm:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def complete(self, system, user, *, timeout_s=60):
        self.calls.append((system, user))
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def make(tmp_path, llm=None, config=CONFIG):
    traces = []
    ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"),
                       agent=None, llm=llm, language="en", clock=lambda: 1765280000.0,
                       emit=lambda i: None, artefact=lambda n, t: None,
                       trace=lambda event, fields: traces.append((event, dict(fields))))
    block = QuotePickBlock()
    block.start(ctx, config)
    return block, traces


def ready(transcript=LAKE):
    return CoreEvent("block_output", {"from": "quote-wall-host", "contribution_ready": {
        "contribution_id": "c-1", "question_id": "q1", "question": "What should this place keep?",
        "crew": "Blue Herons", "language": "en", "transcript": transcript, "late": False}})


def model(*cands):
    return json.dumps({"candidates": [{"text": t, "relevance": r} for t, r in cands]})


def out_of(events):
    (ev,) = events
    assert ev.kind == "block_output" and ev.payload["from"] == "quote-pick"
    return ev.payload


def test_a_valid_model_candidate_becomes_the_quote(tmp_path):
    block, _ = make(tmp_path, FakeLlm(model(("The lake should stay open for everyone.", 5))))
    picked = out_of(block.on_event(ready()))["quote_picked"]
    assert (picked["quote"], picked["span"], picked["source"]) == (
        "The lake should stay open for everyone.", {"start": 38, "end": 77}, "model")


def test_the_quote_carries_question_and_crew(tmp_path):
    block, _ = make(tmp_path)
    picked = out_of(block.on_event(ready()))["quote_picked"]
    assert (picked["question_id"], picked["crew"]) == ("q1", "Blue Herons")


def test_a_paraphrase_from_the_model_is_dropped_and_logged(tmp_path):
    block, traces = make(tmp_path, FakeLlm(model(("The lake must stay open to everybody.", 5))))
    block.on_event(ready())
    assert ("quote_pick_dropped", {"reason": "not_verbatim"}) in traces


def test_without_a_valid_candidate_the_fallback_picks(tmp_path):
    block, _ = make(tmp_path, FakeLlm(model(("The lake must stay open to everybody.", 5))))
    assert out_of(block.on_event(ready()))["quote_picked"]["source"] == "fallback"


def test_without_a_model_the_fallback_picks(tmp_path):
    block, _ = make(tmp_path, llm=None)
    assert out_of(block.on_event(ready()))["quote_picked"]["quote"] == LAKE


def test_a_failing_model_is_logged_and_falls_back(tmp_path):
    block, traces = make(tmp_path, FakeLlm(RuntimeError("down")))
    block.on_event(ready())
    assert ("quote_pick_model_failed", {}) in traces


def test_the_question_and_the_criteria_reach_the_model(tmp_path):
    llm = FakeLlm(model())
    block, _ = make(tmp_path, llm)
    block.on_event(ready())
    system, user = llm.calls[0]
    assert "- Speaks about the place" in system and json.loads(user)["question"] == "What should this place keep?"


def test_an_empty_transcript_gives_no_quote(tmp_path):
    block, _ = make(tmp_path)
    assert out_of(block.on_event(ready("  ")))["quote_none"]["reason"] == "empty_transcript"


def test_no_unit_in_bounds_gives_no_quote(tmp_path):
    block, _ = make(tmp_path)
    assert out_of(block.on_event(ready("Too short here.")))["quote_none"]["reason"] == "no_unit_in_bounds"


def test_other_events_are_ignored(tmp_path):
    block, _ = make(tmp_path)
    assert block.on_event(CoreEvent("utterance", {"text": LAKE})) == ()


def test_missing_criteria_refuse_to_start(tmp_path):
    with pytest.raises(BlockError):
        make(tmp_path, config={})
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q blocks/quote_pick/tests/test_quote_pick_block.py`
Expected: `ImportError: cannot import name 'QuotePickBlock'`.

- [ ] **Step 3: Implement**

```python
# blocks/quote_pick/__init__.py
# CoThinker — blocks/quote_pick/: propose one verbatim quote per contribution (issue #380)
"""Building block `quote-pick` (issue #380, block 1; design spec Q1-Q7).

On `block_output.contribution_ready` it asks the model (if the host handed
one in) for candidates, keeps only those that are verbatim whole units within
the word bounds, ranks them, and falls back to the longest unit without a
usable candidate. It answers with `quote_picked` or `quote_none`. The
criteria are block config: the template's default, overridden by the
instance's `[blocks.quote-pick] criteria`."""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.blocks import BLOCK_API_VERSION, BlockContext, BlockError
from shared.modules import CoreEvent

from .pick import MAX_SENTENCES, MAX_WORDS, MIN_WORDS, Unit, fallback, rank, verify
from .reply import parse_reply, system_prompt, user_prompt

BLOCK_ID = "quote-pick"


class QuotePickBlock:
    id = BLOCK_ID
    api_version = BLOCK_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[BlockContext] = None
        self._criteria: list[str] = []
        self._bounds: dict = {}

    def start(self, ctx: BlockContext, config: Mapping[str, object]) -> None:
        criteria = config.get("criteria")
        if not isinstance(criteria, list) or not criteria or not all(
                isinstance(c, str) and c.strip() for c in criteria):
            raise BlockError("quote-pick: `criteria` must be a non-empty list of non-empty strings")
        self._ctx = ctx
        self._criteria = [c.strip() for c in criteria]
        self._bounds = {"min_words": int(config.get("min_words", MIN_WORDS)),
                        "max_words": int(config.get("max_words", MAX_WORDS)),
                        "max_sentences": int(config.get("max_sentences", MAX_SENTENCES))}

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind != "block_output":
            return ()
        c = ev.payload.get("contribution_ready")
        if not isinstance(c, Mapping):
            return ()
        return (CoreEvent("block_output", {"from": BLOCK_ID, **self._pick(c)}),)

    def stop(self) -> None:
        pass

    def _trace(self, event: str, **fields) -> None:
        if self._ctx.trace is not None:
            self._ctx.trace(event, fields)

    def _pick(self, c: Mapping) -> dict:
        base = {"contribution_id": c.get("contribution_id"), "question_id": c.get("question_id")}
        transcript = (c.get("transcript") or "").strip()
        if not transcript:
            return {"quote_none": {**base, "reason": "empty_transcript"}}
        unit, source = self._from_model(c, transcript), "model"
        if unit is None:
            unit, source = fallback(transcript, **self._bounds), "fallback"
            self._trace("quote_pick_fallback")
        if unit is None:
            return {"quote_none": {**base, "reason": "no_unit_in_bounds"}}
        return {"quote_picked": {
            **base, "question": c.get("question"), "crew": c.get("crew"), "quote": unit.text,
            "span": {"start": unit.start, "end": unit.end}, "sentences": [unit.first, unit.last],
            "words": unit.words, "source": source}}

    def _from_model(self, c: Mapping, transcript: str) -> Optional[Unit]:
        llm = self._ctx.llm
        if llm is None:
            return None
        language = c.get("language") or self._ctx.language
        try:
            raw = llm.complete(
                system_prompt(language, self._criteria, min_words=self._bounds["min_words"],
                              max_words=self._bounds["max_words"]),
                user_prompt(c.get("question") or "", transcript))
            candidates = parse_reply(raw)
        except Exception:  # noqa: BLE001 -- a failing model must never cost the poster
            self._trace("quote_pick_model_failed")
            return None
        valid = []
        for text, relevance in candidates:
            result = verify(text, transcript, **self._bounds)
            if isinstance(result, str):
                self._trace("quote_pick_dropped", reason=result)
            else:
                valid.append((result, relevance))
        return rank(valid)


def make_block() -> QuotePickBlock:
    return QuotePickBlock()
```

```markdown
# blocks/quote_pick/README.md
# quote_pick

## What it does

Proposes one verbatim quote (one sentence or two adjacent sentences, 5-25 words) per spoken contribution, for a poster. A model proposes candidates; code keeps only verbatim whole units (`shared.text_match.is_verbatim`) and ranks them by relevance, then length. Without a model, or without a usable candidate: the longest unit within the bounds.

## API / entry points

Block `quote-pick` (`make_block()` in `__init__.py`). Consumes `block_output.contribution_ready`; answers `block_output.quote_picked` or `block_output.quote_none` (shapes: `docs/superpowers/specs/2026-12-09-quote-wall-design.md` §4.1). Config: `criteria` (required list of plain-language strings), `min_words` (5), `max_words` (25), `max_sentences` (2). Traces: `quote_pick_dropped` (`reason`), `quote_pick_model_failed`, `quote_pick_fallback`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block)

## Run its tests

```bash
python3 -m pytest -q blocks/quote_pick/tests
```

## Start here

`blocks/quote_pick/pick.py`
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q blocks/quote_pick`
Expected: `37 passed`.
Run: `python3 -m pytest -q tests/test_import_boundaries.py tests/test_components_have_tests.py`
Expected: `passed`, no `failed`.

- [ ] **Step 5: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add blocks/quote_pick
git commit -s -m "feat(quote-pick): the block, with model candidates, verification and fallback"
```

Mutants killed: model candidates used unverified -> `test_a_paraphrase_from_the_model_is_dropped_and_logged`; fallback skipped when no candidate survives -> `test_without_a_valid_candidate_the_fallback_picks`; exception escapes on model failure -> `test_a_failing_model_is_logged_and_falls_back`; criteria not passed to the model -> `test_the_question_and_the_criteria_reach_the_model`; question/crew not carried -> `test_the_quote_carries_question_and_crew`; empty transcript sent to fallback -> `test_an_empty_transcript_gives_no_quote`; criteria defaulted in code -> `test_missing_criteria_refuse_to_start`.

---

## Chain B — results store, public feed, retention

Branch `380-quote-wall-b-results-store`. PR body: `Part of #380`; names
"ADR 0034 (proposed, PR #<n>)" as the decision record and does not wait for
that PR's merge (R3). Depends on nothing.

Interfaces (S§4.4-4.6): `shared.results_store.ResultsStore`, `iso_utc`;
`shared.retention.is_due/purge/retention_loop`;
`surfaces.quote_wall.feed.create_feed_router/create_feed_app`,
`FEED_SCHEMA_VERSION = 1`; models `FeedQuote`, `QuoteFeed`.

### Task B0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify: `shared/results_store.py`, `shared/retention.py`, `surfaces/quote_wall/feed.py` do not exist; `fastapi.middleware.cors.CORSMiddleware` is importable (`surfaces/contract/app.py:21`); `httpx` is in `surfaces/contract/requirements-test.txt` (TestClient). If `surfaces/quote_wall/__init__.py` already exists on main, it must equal the hotspot content of this plan byte for byte. On a mismatch: `FRAGE` in the PR.

### Task B1: the results store

**Files:**
- Create: `shared/results_store.py`
- Test: `tests/test_results_store.py`

**Interfaces:**
- Produces: `SCHEMA_VERSION = 1`; `iso_utc(at_ms: int) -> str` (`"YYYY-MM-DDTHH:MM:SSZ"`); `ResultsStore(path)` with `add_contribution(*, contribution_id, question_id, crew, transcript, late, at_ms)`, `publish(item) -> dict`, `set_active(item_id, active, at_ms) -> dict | None`, `get(item_id) -> dict | None`, `items(*, kind=None, active_only=False) -> list[dict]`. Item dict: `{id, kind, active: bool, published_at: int, changed_at: int, payload: dict}`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_results_store.py
# CoThinker — tests for shared/results_store.py (issue #380)
"""python3 -m pytest -q tests/test_results_store.py"""
from __future__ import annotations

import sqlite3

from shared.results_store import ResultsStore, iso_utc


def item(n: int, *, kind: str = "quote", at: int = 1000) -> dict:
    return {"id": f"quote-c-{n}", "kind": kind, "active": True, "published_at": at,
            "changed_at": at, "payload": {"quote": f"Quote {n}.", "crew": "Blue Herons"}}


def test_a_published_item_reads_back_unchanged(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    assert store.get("quote-c-1") == item(1)


def test_items_survive_a_restart(tmp_path):
    ResultsStore(tmp_path / "results.sqlite3").publish(item(1))
    assert ResultsStore(tmp_path / "results.sqlite3").get("quote-c-1") == item(1)


def test_items_come_newest_first(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1, at=1000))
    store.publish(item(2, at=3000))
    store.publish(item(3, at=2000))
    assert [i["id"] for i in store.items()] == ["quote-c-2", "quote-c-3", "quote-c-1"]


def test_active_only_leaves_out_inactive_items(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    store.publish(item(2))
    store.set_active("quote-c-1", False, 2000)
    assert [i["id"] for i in store.items(active_only=True)] == ["quote-c-2"]


def test_kind_filters_items(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    store.publish(item(2, kind="table"))
    assert [i["id"] for i in store.items(kind="quote")] == ["quote-c-1"]


def test_set_active_records_the_change_time(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    changed = store.set_active("quote-c-1", False, 5000)
    assert (changed["active"], changed["changed_at"], changed["published_at"]) == (False, 5000, 1000)


def test_set_active_can_reactivate(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish(item(1))
    store.set_active("quote-c-1", False, 2000)
    assert store.set_active("quote-c-1", True, 3000)["active"] is True


def test_set_active_of_an_unknown_item_is_none(tmp_path):
    assert ResultsStore(tmp_path / "results.sqlite3").set_active("nope", False, 1) is None


def test_a_contribution_is_stored_with_its_transcript(tmp_path):
    path = tmp_path / "results.sqlite3"
    ResultsStore(path).add_contribution(contribution_id="c-1", question_id="q1", crew="Blue Herons",
                                        transcript="We met here.", late=True, at_ms=1000)
    with sqlite3.connect(path) as conn:
        row = conn.execute("SELECT question_id, crew, transcript, late, at_ms FROM contributions").fetchone()
    assert row == ("q1", "Blue Herons", "We met here.", 1, 1000)


def test_the_schema_version_is_recorded(tmp_path):
    path = tmp_path / "results.sqlite3"
    ResultsStore(path)
    with sqlite3.connect(path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1


def test_iso_utc_formats_epoch_milliseconds():
    assert iso_utc(1765280190000) == "2025-12-09T11:36:30Z"
```

(`1765280190000` ms is 2025-12-09 11:36:30 UTC; the value is a fixed example, not "today".)

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_results_store.py`
Expected: `ModuleNotFoundError: No module named 'shared.results_store'`.

- [ ] **Step 3: Implement**

```python
# shared/results_store.py
# CoThinker — shared/results_store.py: durable per-instance store of published items (issue #380)
"""One SQLite file per instance data dir (ADR 0034, design spec Q14).

`items` holds published items `{id, kind, active, published_at, changed_at,
payload}`; `contributions` holds each contribution's transcript and crew
name. One connection per call (thread-safe without a pool), WAL so the feed
can read while the release block writes. Never holds audio."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Mapping, Optional

SCHEMA_VERSION = 1
_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, active INTEGER NOT NULL,
    published_at INTEGER NOT NULL, changed_at INTEGER NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS contributions (
    contribution_id TEXT PRIMARY KEY, question_id TEXT NOT NULL, crew TEXT NOT NULL,
    transcript TEXT NOT NULL, late INTEGER NOT NULL, at_ms INTEGER NOT NULL);
"""
_COLUMNS = "id, kind, active, published_at, changed_at, payload"


def iso_utc(at_ms: int) -> str:
    return datetime.fromtimestamp(at_ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _item(row: tuple) -> dict:
    item_id, kind, active, published_at, changed_at, payload = row
    return {"id": item_id, "kind": kind, "active": bool(active), "published_at": published_at,
            "changed_at": changed_at, "payload": json.loads(payload)}


class ResultsStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=5.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            with conn:
                yield conn
        finally:
            conn.close()

    def add_contribution(self, *, contribution_id: str, question_id: str, crew: str,
                         transcript: str, late: bool, at_ms: int) -> None:
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO contributions VALUES (?, ?, ?, ?, ?, ?)",
                         (contribution_id, question_id, crew, transcript, int(late), at_ms))

    def publish(self, item: Mapping) -> dict:
        with self._connect() as conn:
            conn.execute(f"INSERT OR REPLACE INTO items ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?)",
                         (item["id"], item["kind"], int(bool(item["active"])), item["published_at"],
                          item["changed_at"], json.dumps(item["payload"], ensure_ascii=False)))
        return self.get(item["id"])

    def set_active(self, item_id: str, active: bool, at_ms: int) -> Optional[dict]:
        with self._connect() as conn:
            cur = conn.execute("UPDATE items SET active = ?, changed_at = ? WHERE id = ?",
                               (int(active), at_ms, item_id))
        return self.get(item_id) if cur.rowcount else None

    def get(self, item_id: str) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute(f"SELECT {_COLUMNS} FROM items WHERE id = ?", (item_id,)).fetchone()
        return _item(row) if row else None

    def items(self, *, kind: Optional[str] = None, active_only: bool = False) -> list[dict]:
        where, args = [], []
        if kind is not None:
            where.append("kind = ?")
            args.append(kind)
        if active_only:
            where.append("active = 1")
        sql = f"SELECT {_COLUMNS} FROM items"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY published_at DESC, id DESC"
        with self._connect() as conn:
            return [_item(r) for r in conn.execute(sql, args).fetchall()]
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_results_store.py`
Expected: `11 passed`.

- [ ] **Step 5: Commit**

```bash
git add shared/results_store.py tests/test_results_store.py
git commit -s -m "feat(results-store): durable per-instance SQLite store of published items"
```

Mutants killed: no persistence (in-memory dict) -> `test_items_survive_a_restart`; inactive items leak (`active_only` ignored) -> `test_active_only_leaves_out_inactive_items`; order ascending -> `test_items_come_newest_first`; `changed_at` not updated -> `test_set_active_records_the_change_time`; deactivation one-way -> `test_set_active_can_reactivate`; transcript not stored -> `test_a_contribution_is_stored_with_its_transcript`.

### Task B2: retention

**Files:**
- Create: `shared/retention.py`
- Test: `tests/test_retention.py`

**Interfaces:**
- Produces: `is_due(delete_after: date | None, today: date) -> bool`; `purge(data_dir: Path) -> int`; `async retention_loop(data_dir, delete_after, *, today, on_purged, interval_s=600.0, sleep=asyncio.sleep) -> None` (returns at once when `delete_after` is `None`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_retention.py
# CoThinker — tests for shared/retention.py: the delete_after job (issue #380)
"""python3 -m pytest -q tests/test_retention.py"""
from __future__ import annotations

import asyncio
from datetime import date

from shared.retention import is_due, purge, retention_loop

DAY = date(2030, 6, 30)


def fill(data_dir):
    (data_dir / "results.sqlite3").write_text("x")
    (data_dir / "station" / ".blocks").mkdir(parents=True)
    (data_dir / "station" / ".blocks" / "state.json").write_text("{}")


def test_not_due_the_day_before():
    assert is_due(DAY, date(2030, 6, 29)) is False


def test_due_on_the_day():
    assert is_due(DAY, DAY) is True


def test_due_after_the_day():
    assert is_due(DAY, date(2030, 7, 1)) is True


def test_never_due_without_a_date():
    assert is_due(None, date(2099, 1, 1)) is False


def test_purge_empties_the_data_dir_but_keeps_it(tmp_path):
    fill(tmp_path)
    purge(tmp_path)
    assert tmp_path.is_dir() and list(tmp_path.iterdir()) == []


def test_purge_counts_the_top_level_entries(tmp_path):
    fill(tmp_path)
    assert purge(tmp_path) == 2


def run_loop(data_dir, days, delete_after=DAY):
    """Drives the loop with a fake clock: each sleep moves to the next day."""
    calls, state = [], {"days": list(days)}

    async def sleep(_s):
        calls.append(sorted(p.name for p in data_dir.iterdir()))
        state["days"].pop(0)

    purged = []
    asyncio.run(retention_loop(data_dir, delete_after, today=lambda: state["days"][0],
                               on_purged=lambda: purged.append(True), sleep=sleep))
    return calls, purged


def test_the_loop_keeps_data_before_the_date(tmp_path):
    fill(tmp_path)
    calls, _ = run_loop(tmp_path, [date(2030, 6, 28), date(2030, 6, 29), DAY])
    assert calls == [["results.sqlite3", "station"], ["results.sqlite3", "station"]]


def test_the_loop_purges_on_the_date(tmp_path):
    fill(tmp_path)
    run_loop(tmp_path, [date(2030, 6, 29), DAY])
    assert list(tmp_path.iterdir()) == []


def test_the_loop_reports_the_purge_once(tmp_path):
    fill(tmp_path)
    _, purged = run_loop(tmp_path, [DAY])
    assert purged == [True]


def test_the_loop_without_a_date_never_purges(tmp_path):
    fill(tmp_path)
    run_loop(tmp_path, [date(2099, 1, 1)], delete_after=None)
    assert (tmp_path / "results.sqlite3").exists()
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_retention.py`
Expected: `ModuleNotFoundError: No module named 'shared.retention'`.

- [ ] **Step 3: Implement**

```python
# shared/retention.py
# CoThinker — shared/retention.py: delete all instance data on its delete_after date (issue #380)
"""The retention job (design spec Q23). `today` is the instance-local date the
host passes in; the job checks at once and then every `interval_s`, and on or
after `delete_after` deletes every entry inside the data dir, once."""
from __future__ import annotations

import asyncio
import shutil
from datetime import date
from pathlib import Path
from typing import Awaitable, Callable, Optional


def is_due(delete_after: Optional[date], today: date) -> bool:
    return delete_after is not None and today >= delete_after


def purge(data_dir: Path) -> int:
    count = 0
    for entry in Path(data_dir).iterdir():
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
        count += 1
    return count


async def retention_loop(data_dir: Path, delete_after: Optional[date], *,
                         today: Callable[[], date], on_purged: Callable[[], None],
                         interval_s: float = 600.0,
                         sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
    if delete_after is None:
        return
    while not is_due(delete_after, today()):
        await sleep(interval_s)
    purge(Path(data_dir))
    on_purged()
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_retention.py`
Expected: `10 passed`.

- [ ] **Step 5: Commit**

```bash
git add shared/retention.py tests/test_retention.py
git commit -s -m "feat(retention): delete all instance data on the delete_after date"
```

Mutants killed: `>=` -> `>` (deletes a day late) -> `test_due_on_the_day`; `>=` -> `>=` of the day before / `today + 1` (deletes early) -> `test_not_due_the_day_before` and `test_the_loop_keeps_data_before_the_date`; loop never purges -> `test_the_loop_purges_on_the_date`; `on_purged` not called or called per check -> `test_the_loop_reports_the_purge_once`; purge deletes the data dir itself -> `test_purge_empties_the_data_dir_but_keeps_it`; `None` treated as due -> `test_never_due_without_a_date`.

### Task B3: the public feed

**Files:**
- Create: `surfaces/contract/quote_feed.py`, `surfaces/quote_wall/__init__.py` (hotspot content, see "Hotspots"), `surfaces/quote_wall/feed.py`
- Test: `surfaces/quote_wall/tests/test_feed.py`

**Interfaces:**
- Consumes: `ResultsStore.items(kind="quote", active_only=True)`, `iso_utc` (B1).
- Produces: `FEED_SCHEMA_VERSION = 1`; `create_feed_router(store, *, clock=time.time) -> APIRouter` (`GET /v1/quotes`); `create_feed_app(store, cors_origins, *, clock=time.time) -> FastAPI`; models `FeedQuote{id, quote, question_id, question, crew, published_at}`, `QuoteFeed{schema_version: Literal[1], generated_at, quotes}`.

- [ ] **Step 1: Write the failing tests**

```python
# surfaces/quote_wall/tests/test_feed.py
# CoThinker — level-1 tests for the public quote feed (issue #380)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_feed.py"""
from __future__ import annotations

from fastapi.testclient import TestClient

from shared.results_store import ResultsStore
from surfaces.quote_wall.feed import create_feed_app

ALLOWED = "https://www.example.org"


def quote_item(n: int, at: int = 1765280190000) -> dict:
    return {"id": f"quote-c-{n}", "kind": "quote", "active": True, "published_at": at, "changed_at": at,
            "payload": {"quote": f"Quote number {n} stays here.", "question_id": "q1",
                        "question": "What should this place keep?", "crew": "Blue Herons",
                        "contribution_id": f"c-{n}", "span": {"start": 0, "end": 10}, "language": "en"}}


def client(tmp_path, origins=(ALLOWED,)):
    store = ResultsStore(tmp_path / "results.sqlite3")
    return store, TestClient(create_feed_app(store, list(origins), clock=lambda: 1765280200.0))


def test_the_feed_carries_its_schema_version(tmp_path):
    _, c = client(tmp_path)
    assert c.get("/v1/quotes").json()["schema_version"] == 1


def test_the_feed_lists_an_active_quote(tmp_path):
    store, c = client(tmp_path)
    store.publish(quote_item(1))
    assert c.get("/v1/quotes").json()["quotes"] == [{
        "id": "quote-c-1", "quote": "Quote number 1 stays here.", "question_id": "q1",
        "question": "What should this place keep?", "crew": "Blue Herons",
        "published_at": "2025-12-09T11:36:30Z"}]


def test_an_inactive_quote_is_not_in_the_feed(tmp_path):
    store, c = client(tmp_path)
    store.publish(quote_item(1))
    store.set_active("quote-c-1", False, 1765280195000)
    assert c.get("/v1/quotes").json()["quotes"] == []


def test_a_reactivated_quote_is_back_in_the_feed(tmp_path):
    store, c = client(tmp_path)
    store.publish(quote_item(1))
    store.set_active("quote-c-1", False, 1)
    store.set_active("quote-c-1", True, 2)
    assert [q["id"] for q in c.get("/v1/quotes").json()["quotes"]] == ["quote-c-1"]


def test_the_feed_is_newest_first(tmp_path):
    store, c = client(tmp_path)
    store.publish(quote_item(1, at=1000))
    store.publish(quote_item(2, at=2000))
    assert [q["id"] for q in c.get("/v1/quotes").json()["quotes"]] == ["quote-c-2", "quote-c-1"]


def test_the_feed_may_be_cached_for_two_seconds_only(tmp_path):
    _, c = client(tmp_path)
    assert c.get("/v1/quotes").headers["cache-control"] == "public, max-age=2"


def test_an_allowed_origin_gets_the_cors_header(tmp_path):
    _, c = client(tmp_path)
    r = c.get("/v1/quotes", headers={"Origin": ALLOWED})
    assert r.headers.get("access-control-allow-origin") == ALLOWED


def test_an_origin_not_on_the_list_gets_no_cors_header(tmp_path):
    _, c = client(tmp_path)
    r = c.get("/v1/quotes", headers={"Origin": "https://other.example.net"})
    assert "access-control-allow-origin" not in r.headers


def test_an_empty_allow_list_sends_no_cors_header(tmp_path):
    _, c = client(tmp_path, origins=())
    r = c.get("/v1/quotes", headers={"Origin": ALLOWED})
    assert "access-control-allow-origin" not in r.headers


def test_the_feed_is_read_only(tmp_path):
    _, c = client(tmp_path)
    assert c.post("/v1/quotes", json={}).status_code == 405
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_feed.py`
Expected: `ModuleNotFoundError: No module named 'surfaces.quote_wall'`.

- [ ] **Step 3: Implement**

```python
# surfaces/contract/quote_feed.py
# CoThinker — surfaces/contract/quote_feed.py: the public quote feed's wire models (issue #380)
"""Public, read-only JSON feed of active quotes for a website (ADR 0019 point 1).
`schema_version` rises only on an incompatible change; additive fields do not
raise it."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FeedQuote(BaseModel):
    id: str = Field(description="Stable id of the published quote.", examples=["quote-c-1765280000000-1"])
    quote: str = Field(description="The verbatim quote, one or two sentences.",
                       examples=["The lake should stay open for everyone."])
    question_id: str = Field(description="Id of the question the group answered.", examples=["q1"])
    question: str = Field(description="The question text.", examples=["What should this place keep?"])
    crew: str = Field(description="The crew name the group typed (a pseudonym).", examples=["Blue Herons"])
    published_at: str = Field(description="When it went live, ISO-8601 UTC.", examples=["2026-12-09T09:56:30Z"])


class QuoteFeed(BaseModel):
    schema_version: Literal[1] = Field(description="Feed schema version.", examples=[1])
    generated_at: str = Field(description="When this answer was made, ISO-8601 UTC.",
                              examples=["2026-12-09T10:00:00Z"])
    quotes: list[FeedQuote] = Field(description="Active quotes, newest first.")
```

```python
# surfaces/quote_wall/feed.py
# CoThinker — surfaces/quote_wall/feed.py: read-only JSON feed of active quotes (issue #380)
"""`GET /v1/quotes` (mounted at `/feed` by the host). Read from the store on
every request, so a deactivation shows in the next answer; `max-age=2`
bounds a website's cache (design spec Q15). CORS lives on this sub-app
only, with the instance's allow-list."""
from __future__ import annotations

import time
from typing import Callable, Sequence

from fastapi import APIRouter, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from shared.results_store import ResultsStore, iso_utc
from surfaces.contract.quote_feed import FeedQuote, QuoteFeed

FEED_SCHEMA_VERSION = 1
CACHE_CONTROL = "public, max-age=2"


def create_feed_router(store: ResultsStore, *, clock: Callable[[], float] = time.time) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/quotes", response_model=QuoteFeed, tags=["feed"])
    def get_quotes(response: Response) -> QuoteFeed:
        """Active quotes, newest first."""
        response.headers["Cache-Control"] = CACHE_CONTROL
        quotes = []
        for item in store.items(kind="quote", active_only=True):
            p = item["payload"]
            quotes.append(FeedQuote(id=item["id"], quote=p["quote"], question_id=p["question_id"],
                                    question=p["question"], crew=p["crew"],
                                    published_at=iso_utc(item["published_at"])))
        return QuoteFeed(schema_version=FEED_SCHEMA_VERSION,
                         generated_at=iso_utc(int(clock() * 1000)), quotes=quotes)

    return router


def create_feed_app(store: ResultsStore, cors_origins: Sequence[str], *,
                    clock: Callable[[], float] = time.time) -> FastAPI:
    app = FastAPI(title="CoThinker quote feed", version=str(FEED_SCHEMA_VERSION))
    if cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(cors_origins),
                           allow_methods=["GET"], allow_headers=[], allow_credentials=False)
    app.include_router(create_feed_router(store, clock=clock))
    return app
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_feed.py`
Expected: `10 passed`.

- [ ] **Step 5: Commit**

```bash
git add surfaces/quote_wall/__init__.py surfaces/quote_wall/feed.py surfaces/contract/quote_feed.py surfaces/quote_wall/tests/test_feed.py
git commit -s -m "feat(quote-feed): read-only JSON feed of active quotes with a CORS allow-list"
```

Mutants killed: inactive items leak into the feed -> `test_an_inactive_quote_is_not_in_the_feed`; CORS allow-list ignored (`allow_origins=["*"]`) -> `test_an_origin_not_on_the_list_gets_no_cors_header`; feed schema version dropped -> `test_the_feed_carries_its_schema_version`; long cache -> `test_the_feed_may_be_cached_for_two_seconds_only`; write method added -> `test_the_feed_is_read_only`.

### Task B4: level-2 contract test of the feed

**Files:**
- Test: `tests/contract/surface/test_quote_feed_contract.py`

**Interfaces:**
- Consumes: `create_feed_app`, `QuoteFeed` (B3).

- [ ] **Step 1: Write the test** (it passes at once: it pins the contract, ADR 0022 level 2)

```python
# tests/contract/surface/test_quote_feed_contract.py
# CoThinker — level-2 contract: the quote feed answers exactly its published model (issue #380)
"""python3 -m pytest -q tests/contract/surface/test_quote_feed_contract.py"""
from __future__ import annotations

from fastapi.testclient import TestClient

from shared.results_store import ResultsStore
from surfaces.contract.quote_feed import QuoteFeed
from surfaces.quote_wall.feed import create_feed_app


def test_every_feed_answer_validates_against_the_model(tmp_path):
    store = ResultsStore(tmp_path / "results.sqlite3")
    store.publish({"id": "quote-c-1", "kind": "quote", "active": True, "published_at": 1, "changed_at": 1,
                   "payload": {"quote": "Q.", "question_id": "q1", "question": "Q?", "crew": "C",
                               "contribution_id": "c-1", "span": {"start": 0, "end": 2}, "language": "en"}})
    body = TestClient(create_feed_app(store, [])).get("/v1/quotes").json()
    assert QuoteFeed.model_validate(body).model_dump() == body


def test_the_feed_schema_names_exactly_its_fields():
    assert set(QuoteFeed.model_json_schema()["properties"]) == {"schema_version", "generated_at", "quotes"}
```

- [ ] **Step 2: Run**

Run: `python3 -m pytest -q tests/contract/surface/test_quote_feed_contract.py`
Expected: `2 passed`.

- [ ] **Step 3: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add tests/contract/surface/test_quote_feed_contract.py
git commit -s -m "test(quote-feed): level-2 contract pins the feed to its model"
```

Mutants killed: a field renamed or added in the router but not in the model -> `test_every_feed_answer_validates_against_the_model`; a model field dropped silently -> `test_the_feed_schema_names_exactly_its_fields`.

---

## Chain E — speaking-time quota

Branch `380-quote-wall-e-quota`. PR body `Part of #380`. Depends on nothing.

Interface (S:Q22): `shared.speaking_quota.SpeakingQuota(path, budget_s, *,
warn_ratio=0.8, on_warn=..., on_exhausted=...)`, `.add(seconds) -> str`,
`.state() -> "open"|"warned"|"paused"`, `.may_start() -> bool`, `.used_s`,
`.budget_s`; `seconds_of_pcm(n_bytes) -> float`; `budget_from_hours(hours) -> float`.

### Task E0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify `shared/speaking_quota.py` does not exist and `shared/speechmatics.py` still defines `BYTES_PER_S = 32000` (M:§2). On a mismatch: `FRAGE` in the PR.

### Task E1: the quota counter

**Files:**
- Create: `shared/speaking_quota.py`
- Test: `tests/test_speaking_quota.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_speaking_quota.py
# CoThinker — tests for shared/speaking_quota.py (issue #380, block 5)
"""python3 -m pytest -q tests/test_speaking_quota.py

The issue's acceptance: with a 60 s test budget, the 80 % event fires once
and recording is refused at 100 %."""
from __future__ import annotations

import json

from shared.speaking_quota import SpeakingQuota, budget_from_hours, seconds_of_pcm


def quota(tmp_path, budget=60.0, warns=None, exhausted=None):
    return SpeakingQuota(tmp_path / "quota.json", budget,
                         on_warn=lambda used, b: (warns if warns is not None else []).append(used),
                         on_exhausted=lambda used, b: (exhausted if exhausted is not None else []).append(used))


def test_pcm_bytes_convert_to_seconds():
    assert seconds_of_pcm(32000) == 1.0


def test_hours_convert_to_a_budget_in_seconds():
    assert budget_from_hours(20) == 72000.0


def test_the_warning_fires_at_eighty_percent(tmp_path):
    warns = []
    q = quota(tmp_path, warns=warns)
    for _ in range(47):
        q.add(1.0)
    assert warns == []
    q.add(1.0)
    assert warns == [48.0]


def test_the_warning_fires_only_once(tmp_path):
    warns = []
    q = quota(tmp_path, warns=warns)
    for _ in range(59):
        q.add(1.0)
    assert len(warns) == 1


def test_recording_is_allowed_below_the_budget(tmp_path):
    q = quota(tmp_path)
    q.add(59.0)
    assert q.may_start() is True


def test_recording_is_refused_at_the_budget(tmp_path):
    q = quota(tmp_path)
    q.add(60.0)
    assert q.may_start() is False


def test_the_state_names_the_threshold_reached(tmp_path):
    q = quota(tmp_path)
    states = [q.state()]
    q.add(48.0)
    states.append(q.state())
    q.add(12.0)
    states.append(q.state())
    assert states == ["open", "warned", "paused"]


def test_exhaustion_is_reported_once(tmp_path):
    exhausted = []
    q = quota(tmp_path, exhausted=exhausted)
    q.add(60.0)
    q.add(5.0)
    assert exhausted == [60.0]


def test_the_counter_survives_a_restart(tmp_path):
    quota(tmp_path).add(30.0)
    assert quota(tmp_path).used_s == 30.0


def test_the_warning_is_not_repeated_after_a_restart(tmp_path):
    warns = []
    quota(tmp_path).add(50.0)
    quota(tmp_path, warns=warns).add(1.0)
    assert warns == []


def test_the_counter_file_holds_no_audio_only_numbers(tmp_path):
    quota(tmp_path).add(3.0)
    data = json.loads((tmp_path / "quota.json").read_text())
    assert data == {"version": 1, "used_s": 3.0, "warned": False, "exhausted": False}
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_speaking_quota.py`
Expected: `ModuleNotFoundError: No module named 'shared.speaking_quota'`.

- [ ] **Step 3: Implement**

```python
# shared/speaking_quota.py
# CoThinker — shared/speaking_quota.py: per-instance budget of streamed audio seconds (issue #380)
"""Counts actual streamed audio seconds (every newly received chunk, live or
uploaded late), not wall-clock. At `warn_ratio` of the budget `on_warn` is
called once in the lifetime of the counter file; at the budget
`on_exhausted` once and `may_start()` turns False (design spec Q22). The
file is rewritten atomically after every add; no maintained tool is used
because the state is one number and two flags."""
from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Callable

BYTES_PER_S = 32000          # s16le mono 16 kHz, as the in-process STT engine
FILE_VERSION = 1


def seconds_of_pcm(n_bytes: int) -> float:
    return n_bytes / BYTES_PER_S


def budget_from_hours(hours: float) -> float:
    return float(hours) * 3600.0


def _noop(used: float, budget: float) -> None:
    pass


class SpeakingQuota:
    def __init__(self, path: Path, budget_s: float, *, warn_ratio: float = 0.8,
                 on_warn: Callable[[float, float], None] = _noop,
                 on_exhausted: Callable[[float, float], None] = _noop) -> None:
        self.path = Path(path)
        self.budget_s = float(budget_s)
        self._warn_at = self.budget_s * warn_ratio
        self._on_warn, self._on_exhausted = on_warn, on_exhausted
        self._lock = threading.Lock()
        data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self._used = float(data.get("used_s", 0.0))
        self._warned = bool(data.get("warned", False))
        self._exhausted = bool(data.get("exhausted", False))

    @property
    def used_s(self) -> float:
        return self._used

    def state(self) -> str:
        if self._used >= self.budget_s:
            return "paused"
        return "warned" if self._used >= self._warn_at else "open"

    def may_start(self) -> bool:
        return self._used < self.budget_s

    def add(self, seconds: float) -> str:
        fire_warn = fire_exhausted = False
        with self._lock:
            self._used += float(seconds)
            if self._used >= self._warn_at and not self._warned:
                self._warned = fire_warn = True
            if self._used >= self.budget_s and not self._exhausted:
                self._exhausted = fire_exhausted = True
            self._save()
            used = self._used
        if fire_warn:
            self._on_warn(used, self.budget_s)
        if fire_exhausted:
            self._on_exhausted(used, self.budget_s)
        return self.state()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": FILE_VERSION, "used_s": self._used, "warned": self._warned,
                "exhausted": self._exhausted}
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".quota.", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, self.path)
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_speaking_quota.py`
Expected: `11 passed`.

- [ ] **Step 5: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add shared/speaking_quota.py tests/test_speaking_quota.py
git commit -s -m "feat(quota): per-instance budget of streamed audio seconds"
```

Mutants killed: 80 % event fired twice (flag not set) -> `test_the_warning_fires_only_once`; 80 % event never (threshold `>` 1.0 or wrong ratio) -> `test_the_warning_fires_at_eighty_percent`; 100 % not refused (`<=` in `may_start`) -> `test_recording_is_refused_at_the_budget`; refusal too early -> `test_recording_is_allowed_below_the_budget`; counter not persisted -> `test_the_counter_survives_a_restart`; warned flag not persisted -> `test_the_warning_is_not_repeated_after_a_restart`; wall-clock instead of audio seconds is excluded by the interface (`add(seconds)` is only called with `seconds_of_pcm`, tested in F's `test_quote_wall_quota.py`).

---

## Chain C — curation surface and the `release` generalisation

Branch `380-quote-wall-c-curation`. PR body `Part of #380`; names
"ADR 0034 (proposed, PR #<n>)" as its decision record, does not wait for that
PR's merge (R3), and states: "the per-table release shape
and its golden files are unchanged". Depends on B for Task C4 only; C1-C3 run
in parallel with everything.

Interfaces (S§4.1-4.3, S§4.7): `blocks.release.logic.build_item`,
`with_active`, `state_of`; release config `mode = "items"`, `store`,
`publish_from`; action `release:item`; intent `release:item:<id>`;
`surfaces.quote_wall.curation.create_curation_router`; models
`CurationItem`, `CurationList`, `ActiveChange`.

Token rule used by this chain's CSS test (written into the test file; the
same six lines appear in S and W on purpose, as test-local code):

```python
FORBIDDEN = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|font-family:\s*(?!var\()"
    r"|(?<![\w.-])(?!1px\b)\d*\.?\d+(?:px|rem|em|pt|vh|vw)\b")


def literals(css: str) -> list[str]:
    return [m.group(0) for m in FORBIDDEN.finditer(re.sub(r"/\*.*?\*/", "", css, flags=re.S))]
```

### Task C0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify: `blocks/release/logic.py` still has `build_release`, `build_withdrawal`, `state_of` with the shapes in M:P2; `blocks/release/tests/test_release.py` is green unchanged; `surfaces/operator/auth.py` `check_token(candidate, expected)` exists (M:P11); `python -m surfaces.design.build --out-dir <dir>` writes `tokens.css`. If B is merged: `shared/results_store.ResultsStore` matches S§4.4. If `surfaces/quote_wall/__init__.py` exists it matches the hotspot content. On a mismatch: `FRAGE` in the PR.

### Task C1: the published-item shape in `release/logic.py`

**Files:**
- Modify: `blocks/release/logic.py` (append two functions; replace `state_of`)
- Test: `blocks/release/tests/test_release_items.py`

**Interfaces:**
- Produces: `build_item(*, item_id, kind, payload, at_ms) -> dict`; `with_active(item, active, at_ms) -> dict`; `state_of(record) -> "none"|"released"|"withdrawn"` for both shapes.

- [ ] **Step 1: Write the failing tests**

```python
# blocks/release/tests/test_release_items.py
# CoThinker — tests for the release block's published items (issue #380, ADR 0034)
"""python3 -m pytest -q blocks/release/tests/test_release_items.py"""
from __future__ import annotations

from blocks.release.logic import build_item, build_release, state_of, with_active


def quote_item(at=1000):
    return build_item(item_id="quote-c-1", kind="quote", payload={"quote": "Q."}, at_ms=at)


def test_a_new_item_is_active_and_stamped():
    assert quote_item() == {"id": "quote-c-1", "kind": "quote", "active": True,
                            "published_at": 1000, "changed_at": 1000, "payload": {"quote": "Q."}}


def test_deactivating_keeps_the_publish_time_and_the_payload():
    off = with_active(quote_item(), False, 2000)
    assert (off["active"], off["published_at"], off["changed_at"], off["payload"]) == (False, 1000, 2000, {"quote": "Q."})


def test_an_active_item_is_released():
    assert state_of(quote_item()) == "released"


def test_an_inactive_item_is_withdrawn():
    assert state_of(with_active(quote_item(), False, 2)) == "withdrawn"


def test_a_table_record_keeps_its_old_state_rule():
    released = build_release(version="v1", quote="q", prologue="p", table="01", poster={}, at_ms=1)
    assert state_of(released) == "released"


def test_nothing_is_none():
    assert state_of(None) == "none"
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q blocks/release/tests/test_release_items.py`
Expected: `ImportError: cannot import name 'build_item'`.

- [ ] **Step 3: Implement**

```python
# blocks/release/logic.py (replace: def state_of(released: Optional[dict]) -> str:
#     if released is None:
#         return "none"
#     return "withdrawn" if released.get("withdrawn_at") is not None else "released")
def state_of(released: Optional[Mapping]) -> str:
    """`none`, `released` or `withdrawn` -- for a per-table record (by
    `withdrawn_at`) and for a published item (by `active`, ADR 0034)."""
    if released is None:
        return "none"
    if "active" in released:
        return "released" if released["active"] else "withdrawn"
    return "withdrawn" if released.get("withdrawn_at") is not None else "released"


def build_item(*, item_id: str, kind: str, payload: Mapping, at_ms: int) -> dict:
    """A published item (ADR 0034): live at once (post-moderation)."""
    return {"id": item_id, "kind": kind, "active": True, "published_at": at_ms,
            "changed_at": at_ms, "payload": dict(payload)}


def with_active(item: Mapping, active: bool, at_ms: int) -> dict:
    return {**item, "active": bool(active), "changed_at": at_ms}
```

Also extend the module docstring's first paragraph with one sentence: "`build_item`/`with_active` build the general shape, a published item with an active flag (issue #380, ADR 0034); the per-table shape above stays as it is."

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q blocks/release`
Expected: `10 passed` (4 existing + 6 new).

- [ ] **Step 5: Commit**

```bash
git add blocks/release/logic.py blocks/release/tests/test_release_items.py
git commit -s -m "feat(release): the published-item shape with an active flag"
```

Mutants killed: new item inactive -> `test_a_new_item_is_active_and_stamped`; `published_at` overwritten on toggle -> `test_deactivating_keeps_the_publish_time_and_the_payload`; `state_of` ignores `active` -> `test_an_inactive_item_is_withdrawn`; old rule broken -> `test_a_table_record_keeps_its_old_state_rule`.

### Task C2: curation API (password-protected)

**Files:**
- Create: `surfaces/contract/quote_curation.py`, `surfaces/quote_wall/__init__.py` (hotspot content, if not on main yet), `surfaces/quote_wall/curation.py`
- Test: `surfaces/quote_wall/tests/test_curation.py`

**Interfaces:**
- Consumes: `surfaces.operator.auth.check_token`.
- Produces: `create_curation_router(*, list_items, set_active, password) -> APIRouter` (S§4.7); `to_curation_item(item: Mapping) -> CurationItem`; `STATIC_DIR`; `PAGE_ASSETS`.

- [ ] **Step 1: Write the failing tests**

```python
# surfaces/quote_wall/tests/test_curation.py
# CoThinker — level-1 tests for the curation API (issue #380, block 2)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_curation.py"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from surfaces.quote_wall.curation import create_curation_router

PASSWORD = "correct horse"  # pragma: allowlist secret


def item(n, active=True):
    return {"id": f"quote-c-{n}", "kind": "quote", "active": active, "published_at": 1765280190000,
            "changed_at": 1765280190000, "payload": {"quote": f"Quote {n}.", "question_id": "q1",
                                                     "question": "Q?", "crew": "Blue Herons"}}


class FakeStore:
    def __init__(self):
        self.items = {"quote-c-2": item(2), "quote-c-1": item(1)}
        self.calls = []

    def list_items(self):
        return list(self.items.values())

    def set_active(self, item_id, active):
        self.calls.append((item_id, active))
        if item_id not in self.items:
            return None
        self.items[item_id] = {**self.items[item_id], "active": active}
        return self.items[item_id]


def client(password=PASSWORD):
    store = FakeStore()
    app = FastAPI()
    app.include_router(create_curation_router(list_items=store.list_items, set_active=store.set_active,
                                              password=password))
    return store, TestClient(app)


AUTH = {"Authorization": f"Bearer {PASSWORD}"}


def test_the_list_needs_a_password():
    _, c = client()
    assert c.get("/curation/api/items").status_code == 401


def test_a_wrong_password_is_refused():
    _, c = client()
    assert c.get("/curation/api/items", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_a_change_needs_a_password():
    store, c = client()
    c.post("/curation/api/items/quote-c-1/active", json={"active": False})
    assert store.calls == []


def test_without_a_configured_password_everything_is_refused():
    _, c = client(password=None)
    assert c.get("/curation/api/items", headers=AUTH).status_code == 503


def test_an_empty_configured_password_is_no_password():
    _, c = client(password="")  # pragma: allowlist secret
    assert c.get("/curation/api/items", headers={"Authorization": "Bearer "}).status_code == 503


def test_the_list_shows_every_item_including_inactive_ones():
    store, c = client()
    store.items["quote-c-1"]["active"] = False
    assert [i["id"] for i in c.get("/curation/api/items", headers=AUTH).json()["items"]] == ["quote-c-2", "quote-c-1"]


def test_an_item_shows_its_times_as_iso_utc():
    _, c = client()
    first = c.get("/curation/api/items", headers=AUTH).json()["items"][0]
    assert first["published_at"] == "2025-12-09T11:36:30Z"


def test_deactivating_passes_the_item_and_the_flag():
    store, c = client()
    r = c.post("/curation/api/items/quote-c-1/active", json={"active": False}, headers=AUTH)
    assert (r.status_code, store.calls, r.json()["active"]) == (200, [("quote-c-1", False)], False)


def test_reactivating_passes_true():
    store, c = client()
    c.post("/curation/api/items/quote-c-1/active", json={"active": True}, headers=AUTH)
    assert store.calls == [("quote-c-1", True)]


def test_an_unknown_item_is_404():
    _, c = client()
    assert c.post("/curation/api/items/nope/active", json={"active": False}, headers=AUTH).status_code == 404


def test_the_page_itself_loads_without_a_password():
    _, c = client()
    r = c.get("/curation/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]


def test_only_the_page_assets_are_served():
    _, c = client()
    assert c.get("/curation/offline-buffer.js").status_code == 404
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_curation.py`
Expected: `ModuleNotFoundError: No module named 'surfaces.quote_wall.curation'` (or `surfaces.quote_wall`).

- [ ] **Step 3: Implement**

```python
# surfaces/contract/quote_curation.py
# CoThinker — surfaces/contract/quote_curation.py: the curation API's wire models (issue #380)
from __future__ import annotations

from pydantic import BaseModel, Field


class CurationItem(BaseModel):
    id: str = Field(description="Published item id.", examples=["quote-c-1765280000000-1"])
    quote: str = Field(description="The verbatim quote.", examples=["The lake should stay open for everyone."])
    crew: str = Field(description="Crew name (a pseudonym).", examples=["Blue Herons"])
    question_id: str = Field(description="Question id.", examples=["q1"])
    question: str = Field(description="Question text.", examples=["What should this place keep?"])
    published_at: str = Field(description="Went live, ISO-8601 UTC.", examples=["2026-12-09T09:56:30Z"])
    changed_at: str = Field(description="Last activation change, ISO-8601 UTC.", examples=["2026-12-09T09:56:30Z"])
    active: bool = Field(description="Shown on the wall and in the feed.", examples=[True])


class CurationList(BaseModel):
    items: list[CurationItem] = Field(description="Every published quote, newest first.")


class ActiveChange(BaseModel):
    active: bool = Field(description="True re-activates, False deactivates.", examples=[False])
```

```python
# surfaces/quote_wall/curation.py
# CoThinker — surfaces/quote_wall/curation.py: staff view of every published quote (issue #380)
"""Post-moderation (design spec Q16, Q17): every quote is live at once; staff
list all of them, newest first, and deactivate or re-activate one at a
time. `/curation/api/*` needs `Authorization: Bearer <password>`, compared
in constant time; no configured password refuses everything (503). The page
itself is public and holds no data."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Mapping, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from shared.results_store import iso_utc
from surfaces.contract.quote_curation import ActiveChange, CurationItem, CurationList
from surfaces.operator.auth import check_token

STATIC_DIR = Path(__file__).resolve().parent / "static"
PAGE_ASSETS = {"curation.js": "text/javascript", "curation.css": "text/css",
               "curation-texts.js": "text/javascript", "tokens.css": "text/css"}


def to_curation_item(item: Mapping) -> CurationItem:
    p = item["payload"]
    return CurationItem(id=item["id"], quote=p["quote"], crew=p["crew"], question_id=p["question_id"],
                        question=p["question"], published_at=iso_utc(item["published_at"]),
                        changed_at=iso_utc(item["changed_at"]), active=bool(item["active"]))


def create_curation_router(*, list_items: Callable[[], list[dict]],
                           set_active: Callable[[str, bool], Optional[dict]],
                           password: Optional[str]) -> APIRouter:
    def require_password(request: Request) -> None:
        if not password:
            raise HTTPException(status_code=503, detail="curation password not configured")
        header = request.headers.get("authorization", "")
        candidate = header[len("Bearer "):] if header.startswith("Bearer ") else None
        if not check_token(candidate, password):
            raise HTTPException(status_code=401, detail="missing or invalid curation password")

    router = APIRouter()

    @router.get("/curation/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(STATIC_DIR / "curation.html", media_type="text/html")

    @router.get("/curation/{asset}", include_in_schema=False)
    def asset(asset: str) -> FileResponse:
        if asset not in PAGE_ASSETS:
            raise HTTPException(status_code=404, detail="not found")
        return FileResponse(STATIC_DIR / asset, media_type=PAGE_ASSETS[asset])

    @router.get("/curation/api/items", response_model=CurationList, tags=["curation"],
                dependencies=[Depends(require_password)])
    def items() -> CurationList:
        """Every published quote, active or not, newest first."""
        return CurationList(items=[to_curation_item(i) for i in list_items()])

    @router.post("/curation/api/items/{item_id}/active", response_model=CurationItem, tags=["curation"],
                 dependencies=[Depends(require_password)])
    def change(item_id: str, body: ActiveChange) -> CurationItem:
        """Deactivate (`false`) or re-activate (`true`) one quote."""
        changed = set_active(item_id, body.active)
        if changed is None:
            raise HTTPException(status_code=404, detail="unknown item")
        return to_curation_item(changed)

    return router
```

`test_the_page_itself_loads_without_a_password` needs the page file; create
the minimal page now (completed in C3):

```html
<!-- # surfaces/quote_wall/static/curation.html -->
<!DOCTYPE html>
<html lang="en" data-theme="display">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Curation</title>
  <link rel="stylesheet" href="tokens.css">
  <link rel="stylesheet" href="curation.css">
  <script type="module" src="curation.js"></script>
</head>
<body>
  <header><h1 id="title"></h1><p id="status" role="status"></p></header>
  <form id="login">
    <label for="password" id="password-label"></label>
    <input id="password" type="password" autocomplete="current-password">
    <button id="login-button" type="submit"></button>
    <p id="login-error" role="alert" hidden></p>
  </form>
  <ol id="list" hidden></ol>
</body>
</html>
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_curation.py`
Expected: `12 passed`.

- [ ] **Step 5: Commit**

```bash
git add surfaces/contract/quote_curation.py surfaces/quote_wall/__init__.py surfaces/quote_wall/curation.py surfaces/quote_wall/static/curation.html surfaces/quote_wall/tests/test_curation.py
git commit -s -m "feat(curation): password-protected list and activation of published quotes"
```

Mutants killed: curation reachable without password (dependency dropped on the list) -> `test_the_list_needs_a_password`; on the change route -> `test_a_change_needs_a_password`; password compared loosely (prefix/`in`) -> `test_a_wrong_password_is_refused`; unset password treated as "no auth" (fail open) -> `test_without_a_configured_password_everything_is_refused` and `test_an_empty_configured_password_is_no_password`; list filtered to active -> `test_the_list_shows_every_item_including_inactive_ones`; flag inverted -> `test_deactivating_passes_the_item_and_the_flag`; static route serves any file -> `test_only_the_page_assets_are_served`.

### Task C3: the curation page

**Files:**
- Modify: `surfaces/quote_wall/static/curation.html` (as in C2, unchanged)
- Create: `surfaces/quote_wall/static/curation.js`, `curation.css`, `curation-texts.js`; generate `surfaces/quote_wall/static/tokens.css` (hotspot)
- Test: `surfaces/quote_wall/tests/test_curation_chromium.py`

**Interfaces:**
- Consumes: the API of C2. Page URL `/curation/`; API base: same origin (`/`).

- [ ] **Step 1: Generate the tokens file**

Run: `python -m surfaces.design.build --out-dir surfaces/quote_wall/static`
Expected: `surfaces/quote_wall/static/tokens.css` exists and starts with the generated marker.

Register the new copy with the existing drift check (it compares every listed copy with a fresh build):

```python
# surfaces/design/tests/test_no_hardcoded_colors.py  (replace: GENERATED_SURFACE_COPIES = ...)
GENERATED_SURFACE_COPIES = ("room_display", "operator_console", "meeting_chat", "meet_dev", "guest_view", "screens",
                            "inscribe_production", "external_display/static", "quote_wall/static")
```

- [ ] **Step 2: Write the failing Chromium test**

```python
# surfaces/quote_wall/tests/test_curation_chromium.py
# CoThinker — the curation page in headless Chromium (issue #380)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_curation_chromium.py"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi import FastAPI

from surfaces.contract.check import _ServerThread
from surfaces.quote_wall.curation import create_curation_router

PASSWORD = "correct horse"  # pragma: allowlist secret
STATIC = Path(__file__).resolve().parents[1] / "static"
FORBIDDEN = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|font-family:\s*(?!var\()"
    r"|(?<![\w.-])(?!1px\b)\d*\.?\d+(?:px|rem|em|pt|vh|vw)\b")


def literals(css: str) -> list[str]:
    return [m.group(0) for m in FORBIDDEN.finditer(re.sub(r"/\*.*?\*/", "", css, flags=re.S))]


def test_curation_css_uses_tokens_only():
    assert literals((STATIC / "curation.css").read_text(encoding="utf-8")) == []


class Store:
    def __init__(self):
        self.items = {f"quote-c-{n}": {"id": f"quote-c-{n}", "kind": "quote", "active": True,
                                       "published_at": 1765280190000 + n, "changed_at": 1765280190000 + n,
                                       "payload": {"quote": f"Quote number {n} stays.", "question_id": "q1",
                                                   "question": "Q?", "crew": "Blue Herons"}} for n in (1, 2)}

    def list_items(self):
        return sorted(self.items.values(), key=lambda i: -i["published_at"])

    def set_active(self, item_id, active):
        if item_id not in self.items:
            return None
        self.items[item_id] = {**self.items[item_id], "active": active}
        return self.items[item_id]


@pytest.fixture
def page_and_store():
    sync_api = pytest.importorskip("playwright.sync_api")
    store = Store()
    app = FastAPI()
    app.include_router(create_curation_router(list_items=store.list_items, set_active=store.set_active,
                                              password=PASSWORD))
    server = _ServerThread(app)
    base = server.start()
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"chromium unavailable: {exc}")
        page = browser.new_page()
        page.goto(f"{base}/curation/")
        yield page, store
        browser.close()
    server.stop()


def login(page, password):
    page.fill("#password", password)
    page.click("#login-button")


def test_a_wrong_password_shows_the_error_and_no_list(page_and_store):
    page, _ = page_and_store
    login(page, "nope")
    page.wait_for_selector("#login-error:not([hidden])")
    assert page.is_hidden("#list")


def test_the_right_password_lists_the_quotes_newest_first(page_and_store):
    page, _ = page_and_store
    login(page, PASSWORD)
    page.wait_for_selector("#list li")
    assert page.eval_on_selector_all("#list li", "els => els.map(e => e.dataset.item)") == ["quote-c-2", "quote-c-1"]


def test_deactivating_a_row_reaches_the_server_and_marks_the_row(page_and_store):
    page, store = page_and_store
    login(page, PASSWORD)
    page.click('#list li[data-item="quote-c-1"] button')
    page.wait_for_selector('#list li[data-item="quote-c-1"][data-active="false"]')
    assert store.items["quote-c-1"]["active"] is False
```

- [ ] **Step 3: Run to see it fail**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_curation_chromium.py`
Expected: `test_curation_css_uses_tokens_only` FAILS (`FileNotFoundError` for `curation.css`); the browser tests fail (timeouts) or skip without Chromium.

- [ ] **Step 4: Implement**

```js
// # surfaces/quote_wall/static/curation-texts.js
// Every string of the curation page (issue #380). An instance replaces the page, not these strings.
export const TEXT = {
  title: "Published quotes",
  passwordLabel: "Staff password",  // pragma: allowlist secret
  login: "Open",
  wrongPassword: "Wrong password.",  // pragma: allowlist secret
  unavailable: "Curation is not available (no password configured on the server).",
  failed: "Could not reach the server.",
  deactivate: "Deactivate",
  activate: "Activate again",
  inactive: "inactive",
  empty: "No quotes published yet.",
};
```

```js
// # surfaces/quote_wall/static/curation.js
// The curation page (issue #380): list every published quote, newest first, and
// deactivate or re-activate one at a time. API: /curation/api/* with a Bearer password.
import { TEXT } from "./curation-texts.js";

const KEY = "cothinker-curation-password";  // pragma: allowlist secret
const REFRESH_MS = 10000;
const $ = (id) => document.getElementById(id);

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}

async function call(path, options = {}) {
  const headers = { ...(options.headers || {}), Authorization: `Bearer ${sessionStorage.getItem(KEY) || ""}` };
  return fetch(`/curation/api/${path}`, { ...options, headers });
}

function showLogin(message) {
  $("login").hidden = false;
  $("list").hidden = true;
  $("login-error").textContent = message || "";
  $("login-error").hidden = !message;
}

function row(item) {
  const li = el("li", undefined, { "data-item": item.id, "data-active": String(item.active) });
  li.append(el("blockquote", item.quote));
  li.append(el("p", `${item.crew} · ${item.question} · ${new Date(item.published_at).toLocaleString()}`,
    { class: "meta" }));
  if (!item.active) li.append(el("span", TEXT.inactive, { class: "badge" }));
  const button = el("button", item.active ? TEXT.deactivate : TEXT.activate, { type: "button" });
  button.addEventListener("click", () => toggle(item, li));
  li.append(button);
  return li;
}

async function toggle(item, li) {
  const response = await call(`items/${encodeURIComponent(item.id)}/active`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ active: !item.active }),
  });
  if (response.status === 401) return showLogin(TEXT.wrongPassword);
  if (!response.ok) { $("status").textContent = TEXT.failed; return; }
  li.replaceWith(row(await response.json()));
}

async function load() {
  let response;
  try { response = await call("items"); } catch { $("status").textContent = TEXT.failed; return; }
  if (response.status === 401) return showLogin(TEXT.wrongPassword);
  if (response.status === 503) return showLogin(TEXT.unavailable);
  if (!response.ok) { $("status").textContent = TEXT.failed; return; }
  const { items } = await response.json();
  $("login").hidden = true;
  $("list").hidden = false;
  $("list").replaceChildren(...items.map(row));
  $("status").textContent = items.length ? "" : TEXT.empty;
}

$("title").textContent = TEXT.title;
$("password-label").textContent = TEXT.passwordLabel;
$("login-button").textContent = TEXT.login;
$("login").addEventListener("submit", (event) => {
  event.preventDefault();
  sessionStorage.setItem(KEY, $("password").value);
  load();
});
if (sessionStorage.getItem(KEY)) load();
setInterval(() => { if (!$("list").hidden) load(); }, REFRESH_MS);
```

```css
/* # surfaces/quote_wall/static/curation.css */
/* Curation page (issue #380): every value from tokens.css (ADR 0023). */
* { box-sizing: border-box; }
body {
  margin: 0; padding: var(--ct-space-32);
  background: var(--ct-surface); color: var(--ct-ink);
  font-family: var(--ct-font-sans); font-size: var(--ct-size-md);
}
h1 { font-size: var(--ct-size-xl); margin: 0 0 var(--ct-space-16); }
form { display: flex; gap: var(--ct-space-12); align-items: center; flex-wrap: wrap; }
input, button { font: inherit; padding: var(--ct-space-8) var(--ct-space-12); border-radius: var(--ct-radius-6); }
input { border: 1px solid var(--ct-rule); background: var(--ct-sheet); color: var(--ct-ink); }
button { border: 1px solid var(--ct-accent); background: var(--ct-sheet); color: var(--ct-accent); cursor: pointer; }
#login-error { color: var(--ct-danger); flex-basis: 100%; margin: 0; }
#status { color: var(--ct-muted); }
ol { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: var(--ct-space-16); }
li {
  background: var(--ct-sheet); border: 1px solid var(--ct-rule); border-radius: var(--ct-radius-8);
  padding: var(--ct-space-16); display: grid; gap: var(--ct-space-8);
}
li[data-active="false"] { color: var(--ct-muted); }
blockquote { margin: 0; font-size: var(--ct-size-lg); }
.meta { margin: 0; color: var(--ct-muted); font-size: var(--ct-size-sm); }
.badge { color: var(--ct-warn); font-size: var(--ct-size-sm); }
```

- [ ] **Step 5: Run to see it pass**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_curation_chromium.py surfaces/design/tests/test_no_hardcoded_colors.py`
Expected: no `failed` (`4 passed` for the curation file with Chromium; with no Chromium the three browser tests skip and the CSS test passes).

- [ ] **Step 6: Commit**

```bash
git add surfaces/quote_wall/static/curation.js surfaces/quote_wall/static/curation.css surfaces/quote_wall/static/curation-texts.js surfaces/quote_wall/static/tokens.css surfaces/design/tests/test_no_hardcoded_colors.py surfaces/quote_wall/tests/test_curation_chromium.py
git commit -s -m "feat(curation): the staff page, look from tokens only"
```

Mutants killed: page shows the list after a 401 -> `test_a_wrong_password_shows_the_error_and_no_list`; toggle not sent / row not refreshed -> `test_deactivating_a_row_reaches_the_server_and_marks_the_row`; colour or size literal in CSS -> `test_curation_css_uses_tokens_only`.

### Task C4: `release` in items mode (after B is merged)

**Files:**
- Modify: `blocks/release/__init__.py` (full new content below), `blocks/release/README.md`
- Test: `blocks/release/tests/test_release_items.py` (append)

**Interfaces:**
- Consumes: `shared.results_store.ResultsStore` (B1); `build_item`, `with_active` (C1).
- Produces: `ITEM_INTENT_ID = "release:item"`; items-mode behaviour of S§4.1 (`published`, `active_changed` outputs; `release:item:<id>` artefact intents).

- [ ] **Step 1: Rebase onto newest `origin/main`** (B must be there): `git fetch origin`, `git rebase origin/main`, then `python3 -c "from shared.results_store import ResultsStore"` must succeed.

- [ ] **Step 2: Write the failing tests**

```python
# blocks/release/tests/test_release_items.py (append)
import pytest

from blocks.release import ITEM_INTENT_ID, ReleaseBlock
from shared.blocks import BlockContext, BlockError
from shared.modules import CoreEvent, StateStore
from shared.results_store import ResultsStore


def items_block(tmp_path, **extra):
    emitted = []
    ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / ".blocks" / "release"),
                       agent=None, llm=None, language="en", clock=lambda: 1765280190.0,
                       emit=emitted.append, artefact=lambda n, t: None)
    block = ReleaseBlock()
    block.start(ctx, {"mode": "items", "store": str(tmp_path / "results.sqlite3"), **extra})
    return block, emitted, ResultsStore(tmp_path / "results.sqlite3")


def picked(cid="c-1", sender="quote-pick"):
    return CoreEvent("block_output", {"from": sender, "quote_picked": {
        "contribution_id": cid, "question_id": "q1", "question": "Q?", "crew": "Blue Herons",
        "quote": "The lake should stay open for everyone.", "span": {"start": 38, "end": 77},
        "sentences": [1, 1], "words": 7, "source": "model"}})


def curation(kind, item="quote-c-1"):
    return CoreEvent("action", {"intent_id": ITEM_INTENT_ID, "kind": kind, "person": "curation",
                                "payload": {"item": item}, "at": 1765280200.0})


def test_a_picked_quote_is_published_at_once(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked())
    assert store.get("quote-c-1")["active"] is True


def test_the_published_item_carries_quote_crew_and_question(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked())
    p = store.get("quote-c-1")["payload"]
    assert (p["quote"], p["crew"], p["question_id"], p["language"]) == (
        "The lake should stay open for everyone.", "Blue Herons", "q1", "en")


def test_publishing_emits_the_item_intent(tmp_path):
    block, emitted, _ = items_block(tmp_path)
    block.on_event(picked())
    assert (emitted[-1].id, emitted[-1].kind, emitted[-1].payload["item"]["active"]) == (
        "release:item:quote-c-1", "artefact", True)


def test_a_quote_from_another_block_is_not_published(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked(sender="someone-else"))
    assert store.items() == []


def test_a_reject_action_deactivates_the_item(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked())
    block.on_event(curation("reject"))
    assert store.get("quote-c-1")["active"] is False


def test_deactivation_is_pushed_as_an_intent(tmp_path):
    block, emitted, _ = items_block(tmp_path)
    block.on_event(picked())
    block.on_event(curation("reject"))
    assert (emitted[-1].id, emitted[-1].payload["item"]["active"]) == ("release:item:quote-c-1", False)


def test_an_accept_action_reactivates_the_item(tmp_path):
    block, _, store = items_block(tmp_path)
    block.on_event(picked())
    block.on_event(curation("reject"))
    block.on_event(curation("accept"))
    assert store.get("quote-c-1")["active"] is True


def test_an_action_on_an_unknown_item_does_nothing(tmp_path):
    block, emitted, _ = items_block(tmp_path)
    assert block.on_event(curation("reject", item="nope")) == () and emitted == []


def test_items_mode_needs_a_store(tmp_path):
    ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"), agent=None,
                       llm=None, language="en", clock=lambda: 0.0, emit=lambda i: None, artefact=lambda n, t: None)
    with pytest.raises(BlockError):
        ReleaseBlock().start(ctx, {"mode": "items"})


def test_an_unknown_mode_is_refused(tmp_path):
    ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"), agent=None,
                       llm=None, language="en", clock=lambda: 0.0, emit=lambda i: None, artefact=lambda n, t: None)
    with pytest.raises(BlockError):
        ReleaseBlock().start(ctx, {"mode": "queue"})
```

- [ ] **Step 3: Run to see it fail**

Run: `python3 -m pytest -q blocks/release/tests/test_release_items.py`
Expected: `ImportError: cannot import name 'ITEM_INTENT_ID'`.

- [ ] **Step 4: Implement** (full new `blocks/release/__init__.py`; the tables-mode code is the existing code, moved into `_on_table_event` unchanged)

```python
# blocks/release/__init__.py
# CoThinker — blocks/release/: publish a session's results to guests
# (issue #102; published items: issue #380, ADR 0034)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The release block (issue #102, issue #111 follow-up; issue #380).

Mode `tables` (the default, unchanged): only an `action` event naming
`RELEASE_INTENT_ID` (the operator's own gesture, `kind` `"accept"` to release
or `"reject"` to withdraw) builds and publishes a per-table release
(`blocks.release.logic`); without a configured `target` the action is a
no-op. One record per table, one `ViewIntent` `release:{table}` each.

Mode `items` (ADR 0034, post-moderation): every `quote_picked` output of the
block named by `publish_from` (default `quote-pick`) is published at once as
a published item, kept in the results store at config `store` (a path the
host injects, never instance content). An `action` on `ITEM_INTENT_ID`
re-activates (`accept`) or deactivates (`reject`) the item named in
`payload.item`. Every change emits `ViewIntent` `release:item:<id>`
(kind `artefact`, payload `{"item": ...}`) and returns `published` or
`active_changed`.

A surface never imports this package; it reads only the payload shapes
documented here.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.blocks import BLOCK_API_VERSION, BlockContext, BlockError
from shared.modules import CoreEvent
from shared.results_store import ResultsStore
from shared.surface import ViewIntent

from .logic import build_item, build_release, build_withdrawal

RELEASE_INTENT_ID = "release:control"
ITEM_INTENT_ID = "release:item"
MODES = ("tables", "items")


class ReleaseBlock:
    id = "release"
    api_version = BLOCK_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[BlockContext] = None
        self._target: Optional[str] = None
        self._released: dict[str, dict] = {}
        self._mode = "tables"
        self._store: Optional[ResultsStore] = None
        self._publish_from = "quote-pick"

    def start(self, ctx: BlockContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._target = config.get("target")
        self._mode = str(config.get("mode", "tables"))
        if self._mode not in MODES:
            raise BlockError(f"release: unknown mode {self._mode!r}")
        if self._mode == "items":
            if not config.get("store"):
                raise BlockError("release: mode 'items' needs a `store` path")
            self._store = ResultsStore(config["store"])
            self._publish_from = str(config.get("publish_from", "quote-pick"))

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if self._mode == "items":
            return self._on_item_event(ev)
        return self._on_table_event(ev)

    def stop(self) -> None:
        pass

    # -- mode items (ADR 0034) ---------------------------------------------
    def _now_ms(self) -> int:
        return int(self._ctx.clock() * 1000)

    def _on_item_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "block_output" and ev.payload.get("from") == self._publish_from:
            q = ev.payload.get("quote_picked")
            if not isinstance(q, Mapping):
                return ()
            item = build_item(item_id=f"quote-{q['contribution_id']}", kind="quote", at_ms=self._now_ms(),
                              payload={"quote": q["quote"], "question_id": q["question_id"],
                                       "question": q.get("question") or "", "crew": q.get("crew") or "",
                                       "contribution_id": q["contribution_id"], "span": q.get("span"),
                                       "language": self._ctx.language})
            return self._changed("published", self._store.publish(item))
        if ev.kind == "action" and ev.payload.get("intent_id") == ITEM_INTENT_ID \
                and ev.payload.get("kind") in ("accept", "reject"):
            item_id = (ev.payload.get("payload") or {}).get("item")
            if not isinstance(item_id, str):
                return ()
            changed = self._store.set_active(item_id, ev.payload["kind"] == "accept", self._now_ms())
            return self._changed("active_changed", changed) if changed is not None else ()
        return ()

    def _changed(self, key: str, item: dict) -> Sequence[CoreEvent]:
        self._ctx.emit(ViewIntent(id=f"release:item:{item['id']}", block=self.id, kind="artefact",
                                  audience="room", payload={"item": item}))
        return (CoreEvent("block_output", {"from": self.id, key: item}),)

    # -- mode tables (issue #102, unchanged) -------------------------------
    def _on_table_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind != "action" or ev.payload.get("intent_id") != RELEASE_INTENT_ID:
            return ()
        if not self._target:
            return ()
        at_ms = self._now_ms()
        kind = ev.payload.get("kind")
        payload = ev.payload.get("payload") or {}
        table = payload.get("table")
        if kind == "accept":
            released = build_release(
                version=payload.get("version"), quote=payload.get("quote"),
                prologue=payload.get("prologue"), table=table,
                poster=payload.get("poster"), at_ms=at_ms)
        elif kind == "reject" and table in self._released:
            released = build_withdrawal(self._released[table], at_ms)
        else:
            return ()
        self._released[table] = released
        self._ctx.emit(ViewIntent(
            id=f"release:{table}", block=self.id, kind="artefact", audience="room",
            payload={"target": self._target, "released": released}))
        return (CoreEvent("block_output", {"from": self.id, "released": released}),)


def make_block() -> ReleaseBlock:
    return ReleaseBlock()
```

README: replace the "What it does" paragraph and the "API / entry points"
line with:

```markdown
# blocks/release/README.md (replace: the two sections "What it does" and "API / entry points")
## What it does

Publishes results. Mode `tables` (default): the operator releases or withdraws one table's result; reaching the goodbye cue never releases anything by itself. Mode `items` (ADR 0034, post-moderation): every picked quote is published at once as a published item with an active flag, kept in the per-instance results store; staff deactivate or re-activate items one at a time.

## API / entry points

Block class exported from `__init__.py`, following the block contract in `shared/blocks.py`; logic in `logic.py`. Tables mode consumes the `release:control` action. Items mode: config `mode = "items"`, `store` (path, injected by the host), `publish_from` (default `quote-pick`); consumes `block_output.quote_picked` and the `release:item` action (`accept`/`reject`, `payload.item`); emits `release:item:<id>` artefact intents and returns `published` / `active_changed`.
```

and add `ADR 0034 (proposed, published items, post-moderation)` to "Governing ADR" as plain text, not a link: the ADR PR may still be open when C merges (R3). The ADR's own PR, or a follow-up once it is accepted, turns the mention into a link.

- [ ] **Step 5: Run to see it pass**

Run: `python3 -m pytest -q blocks/release surfaces/guest_view tests/test_inscribe_workshop_format.py`
Expected: no `failed`; `blocks/release` shows `20 passed`.

- [ ] **Step 6: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add blocks/release
git commit -s -m "feat(release): items mode -- publish picked quotes at once, toggle them per item"
```

Mutants killed: pre-approval (item published inactive) -> `test_a_picked_quote_is_published_at_once`; deactivation not propagated to the wall (no intent on toggle) -> `test_deactivation_is_pushed_as_an_intent`; flag inverted -> `test_a_reject_action_deactivates_the_item`; one-way toggle -> `test_an_accept_action_reactivates_the_item`; any sender publishes -> `test_a_quote_from_another_block_is_not_published`; missing store silently ignored -> `test_items_mode_needs_a_store`; tables mode broken -> existing `blocks/release/tests/test_release.py` goldens.

---

## Chain D — offline buffer, chunk upload, late transcription

Branch `380-quote-wall-d-offline-buffer`. PR body `Part of #380`; includes the
R1 measurement result of Task D0. Depends on nothing.

Interfaces (S:Q18-Q21, S§4.8): `surfaces.quote_wall.chunks` (`CHUNK_BYTES`,
`MAX_CHUNKS`, `seconds_of`, `check_chunk`, `parse_frame`, `ChunkLedger`),
`surfaces.quote_wall.upload` (`ContributionClosed`, `UploadSink`,
`MemoryUploadSink`, `create_upload_router`), `surfaces.quote_wall.late.transcribe_late`,
models `ChunkAck`, `CompleteRequest`, `CompleteResult`, `MissingChunks`, and the
browser module `surfaces/quote_wall/static/offline-buffer.js`
(`createStationAudio`, `countRecords`, `resumePending`, `CHUNK_BYTES`, `DB_NAME`).
Live WebSocket protocol (implemented server-side by F, by a test server here):
binary message = 4-byte big-endian `seq` + PCM; reply text `{"type":"ack","seq":n}`.

### Task D0: rebase, verify, measure R1

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify: `shared/stt.py` `SttAudioSession` has `send_pcm`, `flush(timeout_s)`, `events()`, `close()` (M:P6); `shared/stt_inprocess.py` sends finals produced during `flush` only to the flush result and all other finals to `events()` (`stt_inprocess.py:526-533`), and `events()` ends after `close()`. If `surfaces/quote_wall/__init__.py` exists it matches the hotspot content. On a mismatch: `FRAGE` in the PR.
- [ ] **Step 3 (measurement, not committed):** in a Python shell with Playwright, open any page with an open WebSocket to a local server, call `context.set_offline(True)`, and record (a) whether the socket's `close` event fires within 2 s, (b) whether `window` receives `offline`. Write both answers into the PR body. The module below does not depend on (a): it closes the socket itself on `offline` (S§9 R1). If (b) is "no", stop with `FRAGE` (the acceptance test could not simulate the drop).

### Task D1: chunk ledger and upload router

**Files:**
- Create: `surfaces/quote_wall/__init__.py` (hotspot content, if not on main), `surfaces/quote_wall/chunks.py`, `surfaces/quote_wall/upload.py`, `surfaces/contract/station_upload.py`
- Test: `surfaces/quote_wall/tests/test_chunks.py`, `surfaces/quote_wall/tests/test_upload.py`

**Interfaces:**
- Produces: as listed in the chain header; `MemoryUploadSink(*, on_chunk, on_complete)` with `open(cid)`, `known(cid)`, `live(cid, seq, pcm) -> bool`, `put_chunk(cid, seq, pcm) -> bool`, `complete(cid, count) -> list[int]`; routes of S§4.8.

- [ ] **Step 1: Write the failing tests**

```python
# surfaces/quote_wall/tests/test_chunks.py
# CoThinker — tests for surfaces/quote_wall/chunks.py (issue #380)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_chunks.py"""
from __future__ import annotations

import struct

import pytest

from surfaces.quote_wall.chunks import CHUNK_BYTES, ChunkLedger, parse_frame, seconds_of


def pcm(seq: int, n: int = CHUNK_BYTES) -> bytes:
    return bytes([seq % 256]) * n


def test_a_full_chunk_is_one_second():
    assert seconds_of(pcm(0)) == 1.0


def test_a_frame_is_a_big_endian_seq_and_its_pcm():
    assert parse_frame(struct.pack(">I", 7) + pcm(7, 4)) == (7, pcm(7, 4))


def test_a_frame_without_pcm_is_malformed():
    with pytest.raises(ValueError):
        parse_frame(struct.pack(">I", 7))


def test_an_odd_length_chunk_is_malformed():
    with pytest.raises(ValueError):
        parse_frame(struct.pack(">I", 1) + b"\x00\x01\x02")


def test_a_chunk_larger_than_one_second_is_malformed():
    with pytest.raises(ValueError):
        parse_frame(struct.pack(">I", 1) + pcm(1, CHUNK_BYTES + 2))


def test_a_repeated_seq_is_not_new():
    ledger = ChunkLedger()
    ledger.add(0, pcm(0), keep=True)
    assert ledger.add(0, pcm(0), keep=True) is False


def test_missing_names_every_absent_seq_below_the_count():
    ledger = ChunkLedger()
    for seq in (0, 2):
        ledger.add(seq, pcm(seq), keep=False)
    assert ledger.missing(4) == [1, 3]


def test_contiguous_counts_the_prefix():
    ledger = ChunkLedger()
    for seq in (0, 1, 3):
        ledger.add(seq, pcm(seq), keep=False)
    assert ledger.contiguous() == 2


def test_kept_chunks_come_back_in_seq_order_whatever_the_arrival_order():
    ledger = ChunkLedger()
    for seq in (5, 3, 4):
        ledger.add(seq, pcm(seq), keep=True)
    assert [c[0] for c in ledger.kept_in_order()] == [3, 4, 5]


def test_live_chunks_are_recorded_but_not_kept():
    ledger = ChunkLedger()
    ledger.add(0, pcm(0), keep=False)
    assert (ledger.has(0), ledger.kept_in_order()) == (True, [])


def test_forget_audio_drops_every_kept_buffer():
    ledger = ChunkLedger()
    ledger.add(0, pcm(0), keep=True)
    ledger.forget_audio()
    assert ledger.kept_in_order() == []
```

```python
# surfaces/quote_wall/tests/test_upload.py
# CoThinker — level-1 tests for the late-upload routes (issue #380, block 4)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_upload.py"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from surfaces.quote_wall.chunks import CHUNK_BYTES
from surfaces.quote_wall.upload import MemoryUploadSink, create_upload_router

OCTET = {"Content-Type": "application/octet-stream"}


def pcm(seq: int, n: int = CHUNK_BYTES) -> bytes:
    return bytes([seq % 256]) * n


def setup():
    seen = {"chunks": [], "complete": []}
    sink = MemoryUploadSink(on_chunk=lambda c, s, p: seen["chunks"].append((c, s)),
                            on_complete=lambda c, n, late: seen["complete"].append((c, n, [x[0] for x in late])))
    app = FastAPI()
    app.include_router(create_upload_router(sink))
    sink.open("c-1")
    return sink, seen, TestClient(app)


def put(client, seq, body=None, cid="c-1"):
    return client.put(f"/station/contributions/{cid}/chunks/{seq}", content=pcm(seq) if body is None else body,
                      headers=OCTET)


def test_health_answers_no_content():
    _, _, c = setup()
    assert c.get("/station/health").status_code == 204


def test_a_new_chunk_is_acknowledged_as_new():
    _, _, c = setup()
    assert put(c, 0).json() == {"contribution_id": "c-1", "seq": 0, "duplicate": False}


def test_a_repeated_chunk_is_acknowledged_as_duplicate_and_counted_once():
    _, seen, c = setup()
    put(c, 0)
    r = put(c, 0)
    assert (r.json()["duplicate"], seen["chunks"]) == (True, [("c-1", 0)])


def test_a_chunk_for_an_unknown_contribution_is_404():
    _, _, c = setup()
    assert put(c, 0, cid="c-9").status_code == 404


def test_a_chunk_over_one_second_is_413():
    _, _, c = setup()
    assert put(c, 0, body=pcm(0, CHUNK_BYTES + 2)).status_code == 413


def test_an_odd_chunk_is_422():
    _, _, c = setup()
    assert put(c, 0, body=b"\x00\x01\x02").status_code == 422


def test_complete_with_a_gap_names_the_missing_chunks():
    sink, _, c = setup()
    sink.live("c-1", 0, pcm(0))
    put(c, 2)
    r = c.post("/station/contributions/c-1/complete", json={"count": 3})
    assert (r.status_code, r.json()) == (409, {"missing": [1]})


def test_complete_hands_over_the_late_chunks_in_seq_order():
    sink, seen, c = setup()
    sink.live("c-1", 0, pcm(0))
    put(c, 2)
    put(c, 1)
    assert c.post("/station/contributions/c-1/complete", json={"count": 3}).status_code == 202
    assert seen["complete"] == [("c-1", 3, [1, 2])]


def test_live_chunks_are_not_handed_over_as_late():
    sink, seen, c = setup()
    sink.live("c-1", 0, pcm(0))
    c.post("/station/contributions/c-1/complete", json={"count": 1})
    assert seen["complete"] == [("c-1", 1, [])]


def test_a_chunk_after_complete_is_refused():
    sink, _, c = setup()
    sink.live("c-1", 0, pcm(0))
    c.post("/station/contributions/c-1/complete", json={"count": 1})
    assert put(c, 1).status_code == 409


def test_completing_twice_is_refused():
    _, _, c = setup()
    c.post("/station/contributions/c-1/complete", json={"count": 0})
    assert c.post("/station/contributions/c-1/complete", json={"count": 0}).status_code == 409


def test_uploads_write_nothing_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sink, _, c = setup()
    put(c, 0)
    c.post("/station/contributions/c-1/complete", json={"count": 1})
    assert list(tmp_path.iterdir()) == []
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_chunks.py surfaces/quote_wall/tests/test_upload.py`
Expected: `ModuleNotFoundError: No module named 'surfaces.quote_wall.chunks'` (or `surfaces.quote_wall`).

- [ ] **Step 3: Implement**

```python
# surfaces/quote_wall/chunks.py
# CoThinker — surfaces/quote_wall/chunks.py: numbered one-second audio chunks, in memory only (issue #380)
"""A contribution's audio is a run of numbered chunks: 1.0 s = 32 000 bytes of
s16le mono 16 kHz, `seq` from 0 (design spec Q18). The ledger remembers which
seqs arrived; it keeps the PCM only of chunks that still need transcribing
(late uploads) and forgets it on demand. Nothing here touches a file."""
from __future__ import annotations

import struct

CHUNK_BYTES = 32000
MAX_CHUNKS = 600
_SEQ = struct.Struct(">I")


def seconds_of(pcm: bytes) -> float:
    return len(pcm) / CHUNK_BYTES


def check_chunk(seq: int, pcm: bytes) -> None:
    if not 0 <= seq < MAX_CHUNKS:
        raise ValueError("seq out of range")
    if not pcm or len(pcm) > CHUNK_BYTES or len(pcm) % 2:
        raise ValueError("a chunk is 2..32000 bytes of whole 16-bit samples")


def parse_frame(message: bytes) -> tuple[int, bytes]:
    if len(message) <= _SEQ.size:
        raise ValueError("frame carries no audio")
    seq = _SEQ.unpack_from(message)[0]
    pcm = bytes(message[_SEQ.size:])
    check_chunk(seq, pcm)
    return seq, pcm


class ChunkLedger:
    def __init__(self) -> None:
        self._seen: set[int] = set()
        self._kept: dict[int, bytes] = {}

    def add(self, seq: int, pcm: bytes, *, keep: bool) -> bool:
        check_chunk(seq, pcm)
        if seq in self._seen:
            return False
        self._seen.add(seq)
        if keep:
            self._kept[seq] = bytes(pcm)
        return True

    def has(self, seq: int) -> bool:
        return seq in self._seen

    def contiguous(self) -> int:
        k = 0
        while k in self._seen:
            k += 1
        return k

    def missing(self, count: int) -> list[int]:
        return [s for s in range(count) if s not in self._seen]

    def kept_in_order(self) -> list[bytes]:
        return [self._kept[s] for s in sorted(self._kept)]

    def forget_audio(self) -> None:
        self._kept.clear()
```

```python
# surfaces/contract/station_upload.py
# CoThinker — surfaces/contract/station_upload.py: late-upload wire models (issue #380)
from __future__ import annotations

from pydantic import BaseModel, Field

MAX_CHUNKS = 600


class ChunkAck(BaseModel):
    contribution_id: str = Field(description="The contribution.", examples=["c-1765280000000-1"])
    seq: int = Field(description="The chunk's number, from 0.", examples=[12])
    duplicate: bool = Field(description="True if the server already had this chunk.", examples=[False])


class CompleteRequest(BaseModel):
    count: int = Field(ge=0, le=MAX_CHUNKS, description="Number of chunks of the whole recording.", examples=[180])


class CompleteResult(BaseModel):
    contribution_id: str = Field(description="The contribution.", examples=["c-1765280000000-1"])
    count: int = Field(description="Accepted chunk count.", examples=[180])


class MissingChunks(BaseModel):
    missing: list[int] = Field(description="Seqs below `count` the server has not got.", examples=[[57, 58]])
```

```python
# surfaces/quote_wall/upload.py
# CoThinker — surfaces/quote_wall/upload.py: late upload of buffered audio chunks (issue #380, block 4)
"""Routes under `/station` (design spec §4.8). The sink decides what a chunk
means (the host counts it against the quota and transcribes it later);
`MemoryUploadSink` is the reference sink over `ChunkLedger`. A contribution
ends only through `complete` (design spec Q21). No route writes a file."""
from __future__ import annotations

import threading
from typing import Callable, Protocol

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from surfaces.contract.station_upload import ChunkAck, CompleteRequest, CompleteResult, MissingChunks
from surfaces.quote_wall.chunks import CHUNK_BYTES, ChunkLedger, check_chunk


class ContributionClosed(Exception):
    pass


class UploadSink(Protocol):
    def known(self, cid: str) -> bool: ...
    def put_chunk(self, cid: str, seq: int, pcm: bytes) -> bool: ...
    def complete(self, cid: str, count: int) -> list[int]: ...


class MemoryUploadSink:
    def __init__(self, *, on_chunk: Callable[[str, int, bytes], None],
                 on_complete: Callable[[str, int, list[bytes]], None]) -> None:
        self._on_chunk, self._on_complete = on_chunk, on_complete
        self._ledgers: dict[str, ChunkLedger] = {}
        self._closed: set[str] = set()
        self._lock = threading.Lock()

    def open(self, cid: str) -> None:
        with self._lock:
            self._ledgers.setdefault(cid, ChunkLedger())

    def known(self, cid: str) -> bool:
        return cid in self._ledgers

    def live(self, cid: str, seq: int, pcm: bytes) -> bool:
        return self._add(cid, seq, pcm, keep=False)

    def put_chunk(self, cid: str, seq: int, pcm: bytes) -> bool:
        return self._add(cid, seq, pcm, keep=True)

    def _add(self, cid: str, seq: int, pcm: bytes, *, keep: bool) -> bool:
        with self._lock:
            if cid in self._closed:
                raise ContributionClosed(cid)
            new = self._ledgers[cid].add(seq, pcm, keep=keep)
        if new:
            self._on_chunk(cid, seq, pcm)
        return new

    def complete(self, cid: str, count: int) -> list[int]:
        with self._lock:
            if cid in self._closed:
                raise ContributionClosed(cid)
            ledger = self._ledgers[cid]
            missing = ledger.missing(count)
            if missing:
                return missing
            self._closed.add(cid)
            late = ledger.kept_in_order()
            ledger.forget_audio()
        self._on_complete(cid, count, late)
        return []


def create_upload_router(sink: UploadSink) -> APIRouter:
    router = APIRouter(prefix="/station")

    @router.get("/health", status_code=204, tags=["station"])
    def health() -> Response:
        """Reachability probe of the offline buffer."""
        return Response(status_code=204)

    @router.put("/contributions/{cid}/chunks/{seq}", response_model=ChunkAck, tags=["station"])
    async def put_chunk(cid: str, seq: int, request: Request) -> ChunkAck:
        """One buffered chunk (raw s16le mono 16 kHz, at most 1 s). Idempotent."""
        pcm = await request.body()
        if len(pcm) > CHUNK_BYTES:
            raise HTTPException(status_code=413, detail="chunk larger than one second")
        if not sink.known(cid):
            raise HTTPException(status_code=404, detail="unknown contribution")
        try:
            check_chunk(seq, pcm)
            new = sink.put_chunk(cid, seq, pcm)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except ContributionClosed:
            raise HTTPException(status_code=409, detail="contribution already complete") from None
        return ChunkAck(contribution_id=cid, seq=seq, duplicate=not new)

    @router.post("/contributions/{cid}/complete", status_code=202, response_model=CompleteResult,
                 responses={409: {"model": MissingChunks}}, tags=["station"])
    def complete(cid: str, body: CompleteRequest):
        """End of the recording: every chunk below `count` must be there."""
        if not sink.known(cid):
            raise HTTPException(status_code=404, detail="unknown contribution")
        try:
            missing = sink.complete(cid, body.count)
        except ContributionClosed:
            raise HTTPException(status_code=409, detail="contribution already complete") from None
        if missing:
            return JSONResponse(status_code=409, content=MissingChunks(missing=missing).model_dump())
        return CompleteResult(contribution_id=cid, count=body.count)

    return router
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_chunks.py surfaces/quote_wall/tests/test_upload.py`
Expected: `23 passed`.

- [ ] **Step 5: Commit**

```bash
git add surfaces/quote_wall/__init__.py surfaces/quote_wall/chunks.py surfaces/quote_wall/upload.py surfaces/contract/station_upload.py surfaces/quote_wall/tests/test_chunks.py surfaces/quote_wall/tests/test_upload.py
git commit -s -m "feat(station-upload): numbered audio chunks, idempotent late upload, explicit completion"
```

Mutants killed: chunk order lost on late upload (`kept_in_order` in arrival order) -> `test_kept_chunks_come_back_in_seq_order_whatever_the_arrival_order` and `test_complete_hands_over_the_late_chunks_in_seq_order`; gaps accepted -> `test_complete_with_a_gap_names_the_missing_chunks`; duplicates counted twice (quota) -> `test_a_repeated_chunk_is_acknowledged_as_duplicate_and_counted_once`; live chunks transcribed twice -> `test_live_chunks_are_not_handed_over_as_late`; audio written to disk -> `test_uploads_write_nothing_to_disk`; contribution reopened after completion -> `test_a_chunk_after_complete_is_refused`.

### Task D2: late transcription

**Files:**
- Create: `surfaces/quote_wall/late.py`
- Test: `surfaces/quote_wall/tests/test_late.py`

**Interfaces:**
- Consumes: `shared.stt.SttAudioSession`, `shared.stt.TranscriptEvent`; `chunks.seconds_of`.
- Produces: `transcribe_late(chunks, open_session, *, pace=1.0, sleep=time.sleep, flush_timeout_s=10.0) -> list[str]`.

- [ ] **Step 1: Write the failing tests**

```python
# surfaces/quote_wall/tests/test_late.py
# CoThinker — tests for surfaces/quote_wall/late.py (issue #380)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_late.py"""
from __future__ import annotations

import queue

import pytest

from shared.stt import TranscriptEvent
from surfaces.quote_wall.chunks import CHUNK_BYTES
from surfaces.quote_wall.late import transcribe_late


class FakeSession:
    """Emits one final per chunk on `events()`, and a tail final on `flush()`."""

    def __init__(self, fail_on: int | None = None):
        self.sent, self.closed, self._q, self._fail_on = [], False, queue.Queue(), fail_on

    def send_pcm(self, pcm):
        if self._fail_on is not None and len(self.sent) == self._fail_on:
            raise RuntimeError("engine down")
        self.sent.append(pcm)
        self._q.put(TranscriptEvent(type="partial", text="ignored"))
        self._q.put(TranscriptEvent(type="final", text=f"Sentence {pcm[0]}."))

    def events(self):
        while (ev := self._q.get()) is not None:
            yield ev

    def flush(self, timeout_s=2.0):
        return [TranscriptEvent(type="final", text="Tail."), TranscriptEvent(type="final", text="  ")]

    def close(self):
        self.closed = True
        self._q.put(None)


def chunk(seq: int) -> bytes:
    return bytes([seq]) * CHUNK_BYTES


def test_chunks_are_sent_in_the_given_order():
    session = FakeSession()
    transcribe_late([chunk(3), chunk(4)], lambda: session, pace=0)
    assert [p[0] for p in session.sent] == [3, 4]


def test_finals_come_back_in_order_with_the_flushed_tail():
    assert transcribe_late([chunk(1), chunk(2)], FakeSession, pace=0) == ["Sentence 1.", "Sentence 2.", "Tail."]


def test_pacing_waits_one_second_per_chunk_between_chunks():
    waits = []
    transcribe_late([chunk(1), chunk(2), chunk(3)], FakeSession, pace=1.0, sleep=waits.append)
    assert waits == [1.0, 1.0]


def test_pace_zero_never_waits():
    waits = []
    transcribe_late([chunk(1), chunk(2)], FakeSession, pace=0, sleep=waits.append)
    assert waits == []


def test_the_session_is_closed_even_when_the_engine_fails():
    session = FakeSession(fail_on=1)
    with pytest.raises(RuntimeError):
        transcribe_late([chunk(1), chunk(2)], lambda: session, pace=0)
    assert session.closed is True


def test_no_chunks_open_no_session():
    opened = []
    assert transcribe_late([], lambda: opened.append(1), pace=0) == [] and opened == []
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_late.py`
Expected: `ModuleNotFoundError: No module named 'surfaces.quote_wall.late'`.

- [ ] **Step 3: Implement**

```python
# surfaces/quote_wall/late.py
# CoThinker — surfaces/quote_wall/late.py: transcribe buffered audio after reconnect (issue #380)
"""Late transcription through the same STT seam (design spec Q20, ADR 0028:
one configured engine, never another one). A fresh session gets the chunks
in the order given (the caller passes them in seq order), paced at
`pace` x realtime because the in-process seam is realtime-only (M:P6), then
`flush`. Finals that arrive while sending come from `events()` on a reader
thread; finals produced by the flush come from `flush()` (as
`shared/stt_inprocess.py` splits them)."""
from __future__ import annotations

import threading
import time
from typing import Callable, Sequence

from shared.stt import SttAudioSession
from surfaces.quote_wall.chunks import seconds_of

READER_JOIN_S = 5.0


def transcribe_late(chunks: Sequence[bytes], open_session: Callable[[], SttAudioSession], *,
                    pace: float = 1.0, sleep: Callable[[float], None] = time.sleep,
                    flush_timeout_s: float = 10.0) -> list[str]:
    if not chunks:
        return []
    session = open_session()
    streamed: list = []
    reader = threading.Thread(target=lambda: streamed.extend(session.events()),
                              name="stt-late-reader", daemon=True)
    reader.start()
    flushed: list = []
    try:
        for i, pcm in enumerate(chunks):
            session.send_pcm(pcm)
            if pace > 0 and i < len(chunks) - 1:
                sleep(seconds_of(pcm) * pace)
        flushed = session.flush(flush_timeout_s)
    finally:
        session.close()
        reader.join(READER_JOIN_S)
    return [ev.text.strip() for ev in [*streamed, *flushed]
            if ev.type == "final" and (ev.text or "").strip()]
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_late.py`
Expected: `6 passed`.

- [ ] **Step 5: Commit**

```bash
git add surfaces/quote_wall/late.py surfaces/quote_wall/tests/test_late.py
git commit -s -m "feat(station-upload): late transcription through the configured STT seam"
```

Mutants killed: chunk order changed (sorted by content, reversed) -> `test_chunks_are_sent_in_the_given_order`; flushed tail lost -> `test_finals_come_back_in_order_with_the_flushed_tail`; no pacing / wrong pacing -> `test_pacing_waits_one_second_per_chunk_between_chunks`; session leaked on failure -> `test_the_session_is_closed_even_when_the_engine_fails`.

### Task D3: the browser module `offline-buffer.js`

**Files:**
- Create: `surfaces/quote_wall/static/offline-buffer.js`, `surfaces/quote_wall/tests/offline_harness.html`
- Test: `surfaces/quote_wall/tests/test_offline_buffer_chromium.py`

**Interfaces:**
- Consumes: the routes of D1 and the live protocol (chain header).
- Produces: the module API of S§4.8 (`createStationAudio`, `countRecords`, `resumePending`, `CHUNK_BYTES`, `DB_NAME`).

- [ ] **Step 1: Write the harness page and the failing Chromium test**

```html
<!-- # surfaces/quote_wall/tests/offline_harness.html -->
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>offline buffer harness</title></head>
<body>
<script type="module">
  // Test harness only: drives the module with synthetic PCM whose bytes equal
  // the chunk number (mod 256), so the server can check the order.
  import { createStationAudio, countRecords, CHUNK_BYTES } from "/static/offline-buffer.js";
  let audio = null;
  let pushed = 0;
  const states = [];
  window.harness = {
    start(cid) { audio = createStationAudio({ baseUrl: "/", contributionId: cid, onState: (s) => states.push(s) }); },
    push(n) { for (let i = 0; i < n; i++) audio.pushPcm(new Uint8Array(CHUNK_BYTES).fill(pushed++ % 256).buffer); },
    stop() { return audio.stop(); },
    state() { return audio.state(); },
    pendingAcks() { return audio.pendingAcks(); },
    states,
    records() { return countRecords(); },
  };
  window.harnessReady = true;
</script>
</body>
</html>
```

```python
# surfaces/quote_wall/tests/test_offline_buffer_chromium.py
# CoThinker — the offline buffer module in headless Chromium with context.set_offline (issue #380)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_offline_buffer_chromium.py

A test server speaks the live protocol (the host's, design spec Q18) and mounts
the real upload router over a `MemoryUploadSink`."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from surfaces.contract.check import _ServerThread
from surfaces.quote_wall.chunks import parse_frame
from surfaces.quote_wall.upload import MemoryUploadSink, create_upload_router

HERE = Path(__file__).resolve().parent
STATIC = HERE.parent / "static"


def make_app(seen):
    sink = MemoryUploadSink(on_chunk=lambda c, s, p: seen["chunks"].append(s),
                            on_complete=lambda c, n, late: seen["complete"].append((c, n, [x[0] for x in late])))
    app = FastAPI()
    app.include_router(create_upload_router(sink))

    @app.websocket("/station/audio")
    async def audio(ws: WebSocket, contribution: str):
        await ws.accept()
        sink.open(contribution)
        try:
            while True:
                seq, pcm = parse_frame(await ws.receive_bytes())
                sink.live(contribution, seq, pcm)
                await ws.send_text(json.dumps({"type": "ack", "seq": seq}))
        except WebSocketDisconnect:
            pass

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    app.mount("/harness", StaticFiles(directory=HERE), name="harness")
    return app


@pytest.fixture
def run():
    sync_api = pytest.importorskip("playwright.sync_api")
    seen = {"chunks": [], "complete": []}
    server = _ServerThread(make_app(seen))
    base = server.start()
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"chromium unavailable: {exc}")
        context = browser.new_context()
        page = context.new_page()
        page.goto(f"{base}/harness/offline_harness.html")
        page.wait_for_function("window.harnessReady === true")
        yield page, context, seen
        browser.close()
    server.stop()


def wait_until(predicate, timeout_s=10.0):
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("condition not reached")


def live_three_then_offline_three(page, context, seen):
    page.evaluate("harness.start('c-1')")
    page.evaluate("harness.push(3)")
    wait_until(lambda: len(seen["chunks"]) == 3)
    page.wait_for_function("harness.pendingAcks() === 0")
    context.set_offline(True)
    page.wait_for_function("harness.state() === 'offline'")
    page.evaluate("harness.push(3)")


def test_offline_chunks_are_kept_in_indexeddb(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    wait_until(lambda: page.evaluate("harness.records()") == 4)  # 3 chunks + 1 contribution record
    assert seen["chunks"] == [0, 1, 2]


def test_after_reconnect_the_late_chunks_arrive_in_order(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    context.set_offline(False)
    page.evaluate("harness.stop()")
    assert seen["complete"] == [("c-1", 6, [3, 4, 5])]


def test_indexeddb_is_empty_after_the_upload(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    context.set_offline(False)
    page.evaluate("harness.stop()")
    assert page.evaluate("harness.records()") == 0


def test_stopping_while_offline_completes_after_reconnect(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    page.evaluate("harness.stop(); null")
    context.set_offline(False)
    page.wait_for_function("harness.state() === 'sent'", timeout=15000)
    assert seen["complete"] == [("c-1", 6, [3, 4, 5])]


def test_a_live_only_recording_completes_without_late_chunks(run):
    page, _, seen = run
    page.evaluate("harness.start('c-1')")
    page.evaluate("harness.push(2)")
    page.evaluate("harness.stop()")
    assert (seen["complete"], page.evaluate("harness.records()")) == ([("c-1", 2, [])], 0)


def test_the_page_shows_offline_while_the_network_is_down(run):
    page, context, seen = run
    live_three_then_offline_three(page, context, seen)
    assert "offline" in page.evaluate("harness.states")
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_offline_buffer_chromium.py`
Expected: every test fails (the module `/static/offline-buffer.js` is 404, `harnessReady` never set -> timeout), or all skip without Chromium.

- [ ] **Step 3: Implement the module**

```js
// # surfaces/quote_wall/static/offline-buffer.js
// Offline buffer for browser mic capture (issue #380, block 4; design spec Q18-Q21).
// Self-contained ES module, no dependency: an external station page includes it as is.
//
// Live: every 1 s chunk goes over the WebSocket as <4-byte big-endian seq><PCM>
// and stays in memory until the server acknowledges it. On a drop (socket
// close/error or the window "offline" event) the module closes the socket,
// moves every unacknowledged chunk and every further chunk of this
// contribution into IndexedDB, and never returns to the live socket for it.
// After reconnect it PUTs the stored chunks (idempotent), deleting each one
// after its 200, and on stop() POSTs complete; after 202 nothing is left.
export const CHUNK_BYTES = 32000;
export const DB_NAME = "cothinker-offline-audio";
const DB_VERSION = 1;
const PROBE_MS = 3000;
const ACK_WAIT_MS = 10000;

class HttpError extends Error {}

function request(req) {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function finished(tx) {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}

function openDb(idb) {
  const req = idb.open(DB_NAME, DB_VERSION);
  req.onupgradeneeded = () => {
    const db = req.result;
    if (!db.objectStoreNames.contains("chunks")) db.createObjectStore("chunks", { keyPath: ["contribution_id", "seq"] });
    if (!db.objectStoreNames.contains("contributions")) db.createObjectStore("contributions", { keyPath: "contribution_id" });
  };
  return request(req);
}

const range = (cid) => IDBKeyRange.bound([cid, 0], [cid, Number.MAX_SAFE_INTEGER]);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function storedChunks(db, cid) {
  return request(db.transaction("chunks").objectStore("chunks").getAll(range(cid)));
}

export async function countRecords(indexedDBImpl = indexedDB) {
  const db = await openDb(indexedDBImpl);
  const tx = db.transaction(["chunks", "contributions"]);
  const counts = await Promise.all([request(tx.objectStore("chunks").count()),
    request(tx.objectStore("contributions").count())]);
  db.close();
  return counts[0] + counts[1];
}

function frame(seq, pcm) {
  const out = new Uint8Array(4 + pcm.byteLength);
  new DataView(out.buffer).setUint32(0, seq, false);
  out.set(new Uint8Array(pcm), 4);
  return out.buffer;
}

function socketUrl(baseUrl, cid) {
  const url = new URL(`${baseUrl}station/audio`, location.href);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.searchParams.set("contribution", cid);
  return url.href;
}

export function createStationAudio({ baseUrl, contributionId, onState = () => {}, live = true, count = null,
  WebSocketImpl = WebSocket, fetchImpl = (...args) => fetch(...args), indexedDBImpl = indexedDB,
  windowImpl = window }) {
  const cid = contributionId;
  const path = `${baseUrl}station/contributions/${encodeURIComponent(cid)}`;
  let state = live ? "live" : "offline";
  let nextSeq = 0;
  let pending = new Uint8Array(0);
  const unacked = new Map();
  let stopped = !live;
  let finalCount = live ? null : count;
  let liveFinished = false;
  let draining = null;
  let probe = null;
  let writes = Promise.resolve();
  const dbReady = openDb(indexedDBImpl);
  let resolveDone;
  let rejectDone;
  const done = new Promise((resolve, reject) => { resolveDone = resolve; rejectDone = reject; });
  done.catch(() => {});

  const setState = (next) => { if (state !== next) { state = next; onState(next); } };
  const byseq = () => [...unacked.entries()].sort((a, b) => a[0] - b[0]);

  let socket = null;
  if (live) {
    socket = new WebSocketImpl(socketUrl(baseUrl, cid));
    socket.binaryType = "arraybuffer";
    socket.onopen = () => { for (const [seq, pcm] of byseq()) socket.send(frame(seq, pcm)); };
    socket.onmessage = (m) => {
      if (typeof m.data !== "string") return;
      const msg = JSON.parse(m.data);
      if (msg.type === "ack") unacked.delete(msg.seq);
    };
    socket.onclose = () => { if (!liveFinished) goOffline(); };
    socket.onerror = () => { if (!liveFinished) goOffline(); };
  }
  const onOffline = () => (state === "live" ? goOffline() : unreachable());
  const onOnline = () => kick();
  windowImpl.addEventListener("offline", onOffline);
  windowImpl.addEventListener("online", onOnline);

  function persist(fn) {
    writes = writes.then(async () => {
      const db = await dbReady;
      const tx = db.transaction(["chunks", "contributions"], "readwrite");
      fn(tx);
      tx.objectStore("contributions").put({ contribution_id: cid, count: finalCount });
      await finished(tx);
    });
    return writes;
  }

  const store = (seq, pcm) => persist((tx) => tx.objectStore("chunks").put({ contribution_id: cid, seq, pcm }));

  function goOffline() {
    if (state !== "live") return;
    setState("offline");
    try { socket.close(); } catch (err) { /* already closed */ }
    for (const [seq, pcm] of byseq()) store(seq, pcm);
    unacked.clear();
    startProbe();
  }

  function unreachable() {
    if (state === "sent" || state === "failed") return;
    setState("offline");
    startProbe();
  }

  function startProbe() {
    if (probe) return;
    probe = setInterval(async () => {
      try {
        const r = await fetchImpl(`${baseUrl}station/health`, { cache: "no-store" });
        if (r.status === 204) kick();
      } catch (err) { /* still offline */ }
    }, PROBE_MS);
  }

  function stopProbe() { clearInterval(probe); probe = null; }

  function send(seq, pcm) {
    if (state === "live") {
      unacked.set(seq, pcm);
      if (socket.readyState === 1) socket.send(frame(seq, pcm));
    } else {
      store(seq, pcm);
      kick();
    }
  }

  function cut(final) {
    while (pending.byteLength >= CHUNK_BYTES || (final && pending.byteLength >= 2)) {
      const n = Math.min(CHUNK_BYTES, pending.byteLength - (pending.byteLength % 2));
      const pcm = pending.slice(0, n).buffer;
      pending = pending.slice(n);
      send(nextSeq++, pcm);
    }
  }

  function pushPcm(buffer) {
    if (stopped) return;
    const add = new Uint8Array(buffer);
    const merged = new Uint8Array(pending.byteLength + add.byteLength);
    merged.set(pending);
    merged.set(add, pending.byteLength);
    pending = merged;
    cut(false);
  }

  function kick() {
    if (state === "live" || state === "sent" || state === "failed" || draining) return;
    draining = drain().finally(() => { draining = null; });
  }

  async function drain() {
    setState("uploading");
    try {
      await writes;
      const db = await dbReady;
      let batch = await storedChunks(db, cid);
      while (batch.length) {
        for (const rec of batch) {
          const r = await fetchImpl(`${path}/chunks/${rec.seq}`, {
            method: "PUT", headers: { "Content-Type": "application/octet-stream" }, body: rec.pcm });
          if (!r.ok) throw new HttpError(`chunk ${rec.seq}: ${r.status}`);
          const tx = db.transaction("chunks", "readwrite");
          tx.objectStore("chunks").delete([cid, rec.seq]);
          await finished(tx);
        }
        await writes;
        batch = await storedChunks(db, cid);
      }
      stopProbe();
      if (stopped) await complete();
    } catch (err) {
      if (err instanceof HttpError) fail(err); else unreachable();
    }
  }

  async function complete() {
    const r = await fetchImpl(`${path}/complete`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ count: finalCount }) });
    if (r.status !== 202) throw new HttpError(`complete: ${r.status}`);
    await writes;
    const db = await dbReady;
    const tx = db.transaction(["chunks", "contributions"], "readwrite");
    tx.objectStore("chunks").delete(range(cid));
    tx.objectStore("contributions").delete(cid);
    await finished(tx);
    cleanup();
    setState("sent");
    resolveDone();
  }

  function cleanup() {
    stopProbe();
    windowImpl.removeEventListener("offline", onOffline);
    windowImpl.removeEventListener("online", onOnline);
  }

  function fail(err) {
    cleanup();
    setState("failed");
    rejectDone(err);
  }

  async function stop() {
    if (stopped && live) return done;
    stopped = true;
    cut(true);
    finalCount = nextSeq;
    if (state === "live") {
      const start = Date.now();
      while (unacked.size && state === "live" && Date.now() - start < ACK_WAIT_MS) await sleep(50);
      if (state === "live" && unacked.size) goOffline();
    }
    if (state === "live") {
      liveFinished = true;
      socket.close();
      setState("uploading");
      try { await complete(); } catch (err) { if (err instanceof HttpError) fail(err); else unreachable(); }
    } else {
      await persist(() => {});
      kick();
    }
    return done;
  }

  if (!live) kick();
  return { pushPcm, stop, done, state: () => state, pendingAcks: () => unacked.size };
}

export async function resumePending({ baseUrl, onState = () => {}, fetchImpl, indexedDBImpl = indexedDB } = {}) {
  const db = await openDb(indexedDBImpl);
  const records = await request(db.transaction("contributions").objectStore("contributions").getAll());
  for (const rec of records) {
    const chunks = await storedChunks(db, rec.contribution_id);
    const count = rec.count ?? (chunks.length ? chunks[chunks.length - 1].seq + 1 : 0);
    const audio = createStationAudio({ baseUrl, contributionId: rec.contribution_id, onState, live: false, count,
      ...(fetchImpl ? { fetchImpl } : {}), indexedDBImpl });
    await audio.done.catch(() => {});
  }
  db.close();
}
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_offline_buffer_chromium.py`
Expected: `6 passed` (or `6 skipped` without Chromium; CI has Chromium, `.github/workflows/tests.yml:17`).

- [ ] **Step 5: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add surfaces/quote_wall/static/offline-buffer.js surfaces/quote_wall/tests/offline_harness.html surfaces/quote_wall/tests/test_offline_buffer_chromium.py
git commit -s -m "feat(offline-buffer): keep recording through a network drop, upload after reconnect"
```

Mutants killed: IndexedDB not cleared after upload -> `test_indexeddb_is_empty_after_the_upload`; offline chunks dropped instead of stored -> `test_offline_chunks_are_kept_in_indexeddb`; chunk order lost on late upload (iterating stored chunks unsorted) -> `test_after_reconnect_the_late_chunks_arrive_in_order` (with D1's server-side sort removed, the client order is what the server sees; both sides are tested); no completion after an offline stop -> `test_stopping_while_offline_completes_after_reconnect`; offline state not surfaced -> `test_the_page_shows_offline_while_the_network_is_down`; live path never completes -> `test_a_live_only_recording_completes_without_late_chunks`.

---

## Chain H — `quote-station` block, contract models, fixture scenario

Branch `380-quote-wall-h-station-contract`. PR body `Part of #380`. Depends
on nothing. Owns the hotspot `surfaces/contract/models.py` and is the first
writer of the generated `openapi.json` / `asyncapi.yaml`.

Interfaces (S§4.1, S§4.2, S§4.9, S§4.10): block `quote-station`
(`blocks.quote_station.QuoteStationBlock`, `make_block()`, `STATE_INTENT =
"station:state"`), pure helpers `blocks.quote_station.flow.crew_name`,
`contribution_id`, `check_questions`; models in
`surfaces.contract.quote_wall`; `StageStateSnapshot.quote_wall`;
`QuoteWallIntent` in the `ViewIntent` union; fixture scenario `quote_wall`
(`python -m surfaces.contract --fixtures quote_wall` serves it for any page
author, no key needed).

**Task order: H0, H2, H1** (H1's block test validates every emitted state
against H2's `StationState`).

### Task H0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify: `shared/session_runtime.py` `act()` dispatches `("action", asdict(UserAction))` (`:247-256`) and `advance(to, cause)` exists (`:231`); `shared/surface.py` `INTENT_KINDS` contains `"status"`; `surfaces/contract/models.py` `ViewIntent` is a `kind`-discriminated union and `StageStateSnapshot` has no `quote_wall` yet; `surfaces/contract/fixtures/__init__.py` `load_scenario` knows only `"meeting"`; `python3 -m surfaces.contract.generate_spec --check` exits 0 on main. On a mismatch: `FRAGE` in the PR.

### Task H1: the station flow block

**Files:**
- Create: `blocks/quote_station/__init__.py`, `blocks/quote_station/flow.py`, `blocks/quote_station/README.md`
- Test: `blocks/quote_station/tests/test_flow.py`, `blocks/quote_station/tests/test_quote_station_block.py`

**Interfaces:**
- Consumes: `shared.blocks.BlockContext`, `BLOCK_API_VERSION`, `BlockError`; `shared.modules.CoreEvent`; `shared.surface.ViewIntent`; the actions of S§4.2; host events `quota`, `contribution_closed`, `closed`; `quote-pick` events `quote_picked`, `quote_none`; `tick` events (the host calls `runtime.tick()` once a second, F).
- Produces: `block_output` `{"from": "quote-station", "advance": <phase>}` and `{"from": "quote-station", "recording": {...}}` (S§4.1); `ViewIntent(id="station:state", block="quote-station", kind="status", audience="room", payload=<StationState dict>)` after every change; traces `station_crew_rejected` (`reason`).

- [ ] **Step 1: Write the failing tests**

```python
# blocks/quote_station/tests/test_flow.py
# CoThinker — tests for blocks/quote_station/flow.py (issue #380)
"""python3 -m pytest -q blocks/quote_station/tests/test_flow.py"""
from __future__ import annotations

import pytest

from blocks.quote_station.flow import check_questions, contribution_id, crew_name


def test_a_crew_name_is_trimmed():
    assert crew_name("  Blue Herons  ", 24) == "Blue Herons"


def test_a_name_of_exactly_the_limit_is_accepted():
    assert crew_name("a" * 24, 24) == "a" * 24


def test_a_name_one_over_the_limit_is_rejected():
    with pytest.raises(ValueError, match="too_long"):
        crew_name("a" * 25, 24)


def test_an_empty_name_is_rejected():
    with pytest.raises(ValueError, match="empty"):
        crew_name("   ", 24)


def test_a_name_with_a_line_break_is_rejected():
    with pytest.raises(ValueError, match="control_character"):
        crew_name("Blue\nHerons", 24)


def test_a_contribution_id_carries_milliseconds_and_the_counter():
    assert contribution_id(1765280000.123, 2) == "c-1765280000123-2"


def test_a_question_needs_an_id_and_a_text():
    with pytest.raises(ValueError):
        check_questions([{"id": "q1"}])


def test_question_ids_are_unique():
    with pytest.raises(ValueError):
        check_questions([{"id": "q1", "text": "A?"}, {"id": "q1", "text": "B?"}])


def test_at_least_one_question_is_needed():
    with pytest.raises(ValueError):
        check_questions([])
```

```python
# blocks/quote_station/tests/test_quote_station_block.py
# CoThinker — level-1 tests for the quote-station block (issue #380)
"""python3 -m pytest -q blocks/quote_station/tests/test_quote_station_block.py

Tests may import the contract models (the import boundary covers production
code only, `tests/test_import_boundaries.py:62-65`): every emitted state is
checked against `StationState`, so block and contract cannot drift apart."""
from __future__ import annotations

import pytest

from blocks.quote_station import QuoteStationBlock
from shared.blocks import BlockContext, BlockError
from shared.modules import CoreEvent, StateStore
from surfaces.contract.quote_wall import StationState

QUESTIONS = [{"id": "q1", "text": "What should this place keep?"},
             {"id": "q2", "text": "What would you change here first?"},
             {"id": "q3", "text": "Who is missing from this place?"}]
CONFIG = {"questions": QUESTIONS, "crew_max_chars": 24, "speak_s": 180, "poster_s": 20, "done_s": 8}


class Station:
    def __init__(self, tmp_path, config=CONFIG):
        self.now = 1765280000.0
        self.intents, self.traces = [], []
        ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"),
                           agent=None, llm=None, language="en", clock=lambda: self.now,
                           emit=self.intents.append, artefact=lambda n, t: None,
                           trace=lambda event, fields: self.traces.append((event, dict(fields))))
        self.block = QuoteStationBlock()
        self.block.start(ctx, config)

    def act(self, intent_id, kind, payload):
        return self.out(CoreEvent("action", {"intent_id": intent_id, "kind": kind, "person": "station",
                                             "payload": payload, "at": self.now}))

    def host(self, **payload):
        return self.out(CoreEvent("block_output", {"from": "quote-wall-host", **payload}))

    def pick(self, **payload):
        return self.out(CoreEvent("block_output", {"from": "quote-pick", **payload}))

    def tick(self, after_s):
        self.now += after_s
        return self.out(CoreEvent("tick", {"at": self.now}))

    def out(self, ev):
        return [e.payload for e in self.block.on_event(ev)]

    @property
    def state(self):
        return self.intents[-1].payload

    def to_speak(self):
        self.act("station:question", "choose", {"option": "q1"})
        self.act("station:crew", "edit", {"text": "Blue Herons"})

    def recording(self):
        self.to_speak()
        return self.act("station:record", "tap", {"op": "start"})[0]["recording"]["contribution_id"]


def test_the_station_starts_in_choose_with_the_configured_questions(tmp_path):
    s = Station(tmp_path)
    assert (s.state["phase"], [q["id"] for q in s.state["questions"]]) == ("choose", ["q1", "q2", "q3"])


def test_choosing_a_question_moves_to_name(tmp_path):
    s = Station(tmp_path)
    out = s.act("station:question", "choose", {"option": "q2"})
    assert (out, s.state["question_id"]) == ([{"from": "quote-station", "advance": "name"}], "q2")


def test_an_unknown_question_is_ignored(tmp_path):
    s = Station(tmp_path)
    assert (s.act("station:question", "choose", {"option": "q9"}), s.state["phase"]) == ([], "choose")


def test_a_valid_crew_name_moves_to_speak(tmp_path):
    s = Station(tmp_path)
    s.act("station:question", "choose", {"option": "q1"})
    out = s.act("station:crew", "edit", {"text": " Blue Herons "})
    assert (out, s.state["crew"]) == ([{"from": "quote-station", "advance": "speak"}], "Blue Herons")


def test_a_crew_name_over_the_limit_stays_in_name_and_is_logged(tmp_path):
    s = Station(tmp_path)
    s.act("station:question", "choose", {"option": "q1"})
    s.act("station:crew", "edit", {"text": "x" * 25})
    assert (s.state["phase"], s.traces) == ("name", [("station_crew_rejected", {"reason": "too_long"})])


def test_start_opens_a_contribution_for_the_question_and_crew(tmp_path):
    s = Station(tmp_path)
    s.to_speak()
    (out,) = s.act("station:record", "tap", {"op": "start"})
    assert out["recording"] == {"op": "start", "contribution_id": "c-1765280000000-1", "question_id": "q1",
                                "question": "What should this place keep?", "crew": "Blue Herons"}


def test_start_while_the_quota_is_paused_is_refused(tmp_path):
    s = Station(tmp_path)
    s.to_speak()
    s.host(quota={"state": "paused", "used_s": 60.0, "budget_s": 60.0})
    assert (s.act("station:record", "tap", {"op": "start"}), s.state["recording"]) == ([], False)


def test_a_paused_quota_shows_as_paused_quota(tmp_path):
    s = Station(tmp_path)
    s.host(quota={"state": "paused", "used_s": 60.0, "budget_s": 60.0})
    assert (s.state["paused"], s.state["paused_reason"]) == (True, "quota")


def test_stop_moves_to_a_pending_poster(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    out = s.act("station:record", "tap", {"op": "stop"})
    assert out == [{"from": "quote-station", "recording": {"op": "stop", "contribution_id": cid}},
                   {"from": "quote-station", "advance": "poster"}]
    assert s.state["poster_state"] == "pending"


def test_the_recording_stops_by_itself_after_speak_s(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.tick(179)
    assert s.state["recording"] is True
    s.tick(1)
    assert (s.state["recording"], s.state["phase"]) == (False, "poster")


def test_completion_ends_a_recording_that_is_still_running(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.host(contribution_closed={"contribution_id": cid})
    assert (s.state["recording"], s.state["phase"]) == (False, "poster")


def test_the_quote_of_this_contribution_becomes_the_poster(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_picked={"contribution_id": cid, "quote": "The lake should stay open for everyone.",
                         "crew": "Blue Herons", "question": "What should this place keep?"})
    assert (s.state["poster_state"], s.state["poster"]) == ("ready", {
        "quote": "The lake should stay open for everyone.", "crew": "Blue Herons",
        "question": "What should this place keep?"})


def test_a_quote_for_another_contribution_is_ignored(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_picked={"contribution_id": "c-1-1", "quote": "Old.", "crew": "Night Owls", "question": "?"})
    assert s.state["poster_state"] == "pending"


def test_no_quote_shows_no_quote(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_none={"contribution_id": cid, "question_id": "q1", "reason": "empty_transcript"})
    assert s.state["poster_state"] == "no_quote"


def test_a_ready_poster_moves_to_done_after_poster_s(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_none={"contribution_id": cid, "question_id": "q1", "reason": "empty_transcript"})
    s.tick(19)
    assert s.state["phase"] == "poster"
    assert s.tick(1) == [{"from": "quote-station", "advance": "done"}]


def test_a_pending_poster_waits_past_poster_s(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.tick(60)
    assert s.state["phase"] == "poster"


def test_next_from_done_resets_for_the_next_group(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.act("station:next", "tap", {})
    out = s.act("station:next", "tap", {})
    assert out == [{"from": "quote-station", "advance": "choose"}]
    assert (s.state["question_id"], s.state["crew"], s.state["contribution_id"], s.state["poster"]) == (
        None, "", None, None)


def test_done_returns_to_choose_after_done_s(tmp_path):
    s = Station(tmp_path)
    s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.act("station:next", "tap", {})
    assert s.tick(8) == [{"from": "quote-station", "advance": "choose"}]


def test_closed_pauses_the_station_with_reason_closed(tmp_path):
    s = Station(tmp_path)
    s.host(closed={"reason": "closed"})
    assert (s.state["paused"], s.state["paused_reason"]) == (True, "closed")


def test_two_contributions_get_two_ids(tmp_path):
    s = Station(tmp_path)
    first = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.act("station:next", "tap", {})
    s.act("station:next", "tap", {})
    assert s.recording() != first


def test_every_emitted_state_matches_the_contract_model(tmp_path):
    s = Station(tmp_path)
    cid = s.recording()
    s.act("station:record", "tap", {"op": "stop"})
    s.pick(quote_picked={"contribution_id": cid, "quote": "Q.", "crew": "Blue Herons", "question": "Q?"})
    s.host(quota={"state": "paused", "used_s": 60.0, "budget_s": 60.0})
    assert all(i.id == "station:state" and i.kind == "status" for i in s.intents)
    for intent in s.intents:
        assert StationState.model_validate(intent.payload).model_dump() == intent.payload


def test_missing_questions_refuse_to_start(tmp_path):
    with pytest.raises(BlockError):
        Station(tmp_path, config={**CONFIG, "questions": []})
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q blocks/quote_station/tests`
Expected: `ModuleNotFoundError: No module named 'blocks.quote_station'`. (Do Task H2 before this task: the block test imports `StationState` from H2's `surfaces/contract/quote_wall.py`.)

- [ ] **Step 3: Implement**

```python
# blocks/quote_station/flow.py
# CoThinker — blocks/quote_station/flow.py: pure rules of the station flow (issue #380)
"""Crew names (design spec Q24), contribution ids (S§4.9), question config."""
from __future__ import annotations

import unicodedata
from typing import Mapping, Sequence

PHASES = ("choose", "name", "speak", "poster", "done")
CREW_MAX_CHARS = 24


def crew_name(text: str, max_chars: int) -> str:
    """The trimmed crew name, or ValueError with the reason token."""
    name = (text or "").strip()
    if not name:
        raise ValueError("empty")
    if any(unicodedata.category(ch).startswith("C") for ch in name):
        raise ValueError("control_character")
    if len(name) > max_chars:
        raise ValueError("too_long")
    return name


def contribution_id(clock_s: float, n: int) -> str:
    return f"c-{int(clock_s * 1000)}-{n}"


def check_questions(questions: Sequence[Mapping]) -> list[dict]:
    if not isinstance(questions, (list, tuple)) or not questions:
        raise ValueError("at least one question is needed")
    out, seen = [], set()
    for q in questions:
        qid, text = (q or {}).get("id"), (q or {}).get("text")
        if not isinstance(qid, str) or not qid.strip() or not isinstance(text, str) or not text.strip():
            raise ValueError("every question needs a non-empty `id` and `text`")
        if qid in seen:
            raise ValueError(f"duplicate question id {qid!r}")
        seen.add(qid)
        out.append({"id": qid, "text": text.strip()})
    return out
```

```python
# blocks/quote_station/__init__.py
# CoThinker — blocks/quote_station/: the station's per-group flow (issue #380)
"""Building block `quote-station` (issue #380, blocks 2-3; design spec Q9,
S§4.1, S§4.2, S§4.9).

A state machine over the phases choose -> name -> speak -> poster -> done,
driven by user actions and ticks. It never touches audio: it tells the host
to open a contribution (`recording` start) and to move the template's phase
(`advance`), and shows its state as the `station:state` status intent (shape:
`surfaces/contract/quote_wall.py::StationState`). State lives in memory: a
restart starts at `choose`, which is what a station does after a power cut."""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from shared.blocks import BLOCK_API_VERSION, BlockContext, BlockError
from shared.modules import CoreEvent
from shared.surface import ViewIntent

from .flow import CREW_MAX_CHARS, check_questions, contribution_id, crew_name

BLOCK_ID = "quote-station"
STATE_INTENT = "station:state"
HOST = "quote-wall-host"
PICK = "quote-pick"


class QuoteStationBlock:
    id = BLOCK_ID
    api_version = BLOCK_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[BlockContext] = None
        self._s: dict = {}
        self._n = 0
        self._since = 0.0
        self._cfg: dict = {}

    def start(self, ctx: BlockContext, config: Mapping[str, object]) -> None:
        try:
            questions = check_questions(config.get("questions"))
        except ValueError as exc:
            raise BlockError(f"quote-station: {exc}") from None
        self._ctx = ctx
        self._cfg = {"crew_max_chars": int(config.get("crew_max_chars", CREW_MAX_CHARS)),
                     "speak_s": int(config.get("speak_s", 180)),
                     "poster_s": int(config.get("poster_s", 20)),
                     "done_s": int(config.get("done_s", 8))}
        self._s = {"phase": "choose", "questions": questions, "question_id": None, "crew": "",
                   "crew_max_chars": self._cfg["crew_max_chars"], "contribution_id": None,
                   "recording": False, "speak_s": self._cfg["speak_s"], "started_at": None,
                   "paused": False, "paused_reason": None, "poster_state": "none", "poster": None}
        self._since = ctx.clock()
        self._emit()

    def stop(self) -> None:
        pass

    # -- dispatch -------------------------------------------------------------
    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "action":
            out = self._on_action(ev.payload)
        elif ev.kind == "tick":
            out = self._on_tick()
        elif ev.kind == "block_output" and ev.payload.get("from") == HOST:
            out = self._on_host(ev.payload)
        elif ev.kind == "block_output" and ev.payload.get("from") == PICK:
            out = self._on_pick(ev.payload)
        else:
            return ()
        if out is None:
            return ()
        self._emit()
        return tuple(CoreEvent("block_output", {"from": BLOCK_ID, **o}) for o in out)

    # -- actions ----------------------------------------------------------------
    def _on_action(self, a: Mapping) -> Optional[list]:
        intent, kind, payload = a.get("intent_id"), a.get("kind"), a.get("payload") or {}
        phase = self._s["phase"]
        if intent == "station:question" and kind == "choose" and phase == "choose":
            if payload.get("option") not in {q["id"] for q in self._s["questions"]}:
                return None
            self._s["question_id"] = payload["option"]
            return [self._go("name")]
        if intent == "station:crew" and kind == "edit" and phase == "name":
            try:
                self._s["crew"] = crew_name(payload.get("text", ""), self._cfg["crew_max_chars"])
            except ValueError as exc:
                self._trace("station_crew_rejected", reason=str(exc))
                return None
            return [self._go("speak")]
        if intent == "station:record" and kind == "tap" and phase == "speak":
            if payload.get("op") == "start" and not self._s["recording"] and not self._s["paused"]:
                return [self._start_recording()]
            if payload.get("op") == "stop" and self._s["recording"]:
                return self._stop_recording()
            return None
        if intent == "station:next" and kind == "tap" and phase in ("poster", "done"):
            return [self._go("done")] if phase == "poster" else [self._reset()]
        return None

    def _start_recording(self) -> dict:
        self._n += 1
        cid = contribution_id(self._ctx.clock(), self._n)
        question = next(q["text"] for q in self._s["questions"] if q["id"] == self._s["question_id"])
        self._s.update(contribution_id=cid, recording=True, started_at=self._ctx.clock(),
                       poster_state="none", poster=None)
        return {"recording": {"op": "start", "contribution_id": cid, "question_id": self._s["question_id"],
                              "question": question, "crew": self._s["crew"]}}

    def _stop_recording(self) -> list:
        self._s.update(recording=False, poster_state="pending")
        return [{"recording": {"op": "stop", "contribution_id": self._s["contribution_id"]}},
                self._go("poster")]

    # -- time -------------------------------------------------------------------
    def _on_tick(self) -> Optional[list]:
        now, s = self._ctx.clock(), self._s
        if s["phase"] == "speak" and s["recording"] and now - s["started_at"] >= self._cfg["speak_s"]:
            return self._stop_recording()
        if (s["phase"] == "poster" and s["poster_state"] in ("ready", "no_quote")
                and now - self._since >= self._cfg["poster_s"]):
            return [self._go("done")]
        if s["phase"] == "done" and now - self._since >= self._cfg["done_s"]:
            return [self._reset()]
        return None

    # -- host and quote-pick ------------------------------------------------------
    def _on_host(self, p: Mapping) -> Optional[list]:
        if isinstance(p.get("quota"), Mapping):
            if self._s["paused_reason"] == "closed":
                return []
            paused = p["quota"].get("state") == "paused"
            self._s.update(paused=paused, paused_reason="quota" if paused else None)
            return []
        if isinstance(p.get("closed"), Mapping):
            self._s.update(paused=True, paused_reason="closed")
            return []
        closed = p.get("contribution_closed")
        if isinstance(closed, Mapping) and closed.get("contribution_id") == self._s["contribution_id"]:
            return self._stop_recording() if self._s["recording"] else []
        return None

    def _on_pick(self, p: Mapping) -> Optional[list]:
        picked, none = p.get("quote_picked"), p.get("quote_none")
        hit = picked if isinstance(picked, Mapping) else none if isinstance(none, Mapping) else None
        if hit is None or hit.get("contribution_id") != self._s["contribution_id"]:
            return None
        if picked is hit:
            self._s.update(poster_state="ready", poster={"quote": picked.get("quote", ""),
                                                         "crew": picked.get("crew", ""),
                                                         "question": picked.get("question", "")})
        else:
            self._s.update(poster_state="no_quote", poster=None)
        self._since = self._ctx.clock()
        return []

    # -- helpers ----------------------------------------------------------------
    def _go(self, phase: str) -> dict:
        self._s["phase"] = phase
        self._since = self._ctx.clock()
        return {"advance": phase}

    def _reset(self) -> dict:
        self._s.update(question_id=None, crew="", contribution_id=None, recording=False,
                       started_at=None, poster_state="none", poster=None)
        return self._go("choose")

    def _emit(self) -> None:
        self._ctx.emit(ViewIntent(id=STATE_INTENT, block=BLOCK_ID, kind="status", audience="room",
                                  payload=dict(self._s, questions=[dict(q) for q in self._s["questions"]])))

    def _trace(self, event: str, **fields) -> None:
        if self._ctx.trace is not None:
            self._ctx.trace(event, fields)


def make_block() -> QuoteStationBlock:
    return QuoteStationBlock()
```

```markdown
# blocks/quote_station/README.md
# quote_station

## What it does

Runs one group at a time through the station: choose one of the configured questions, type a crew name (1-24 characters, one line), speak for up to `speak_s` seconds, see the poster, done. It never handles audio; it tells the host when a recording starts and stops, and shows its state on the `station:state` status intent.

## API / entry points

Block `quote-station` (`make_block()` in `__init__.py`). Actions: `station:question` choose `{option}`, `station:crew` edit `{text}`, `station:record` tap `{op: start|stop}`, `station:next` tap. Consumes host events `quota`, `contribution_closed`, `closed` and `quote-pick`'s `quote_picked` / `quote_none` for its own contribution; `tick` drives the timers. Answers `{"advance": <phase>}` and `{"recording": {...}}` (shapes: `docs/superpowers/specs/2026-12-09-quote-wall-design.md` §4.1). Config: `questions` (required, `[{id, text}]`), `crew_max_chars` (24), `speak_s` (180), `poster_s` (20), `done_s` (8). Trace: `station_crew_rejected` (`reason`).

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block), [0006](../../docs/adr/0006-surface-api-view-intents-user-actions.md) (view intents and user actions)

## Run its tests

```bash
python3 -m pytest -q blocks/quote_station/tests
```

## Start here

`blocks/quote_station/__init__.py`
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q blocks/quote_station/tests tests/test_import_boundaries.py tests/test_components_have_tests.py`
Expected: no `failed` (`9 + 22` block tests passed).

- [ ] **Step 5: Commit**

```bash
git add blocks/quote_station
git commit -s -m "feat(quote-station): the station's per-group flow as a block"
```

Mutants killed: crew limit off by one -> `test_a_name_of_exactly_the_limit_is_accepted` + `test_a_name_one_over_the_limit_is_rejected`; multi-line names allowed -> `test_a_name_with_a_line_break_is_rejected`; recording allowed while paused -> `test_start_while_the_quota_is_paused_is_refused`; no speaking-time limit -> `test_the_recording_stops_by_itself_after_speak_s`; a late quote of an earlier group shown on this group's poster -> `test_a_quote_for_another_contribution_is_ignored`; poster skipped while pending -> `test_a_pending_poster_waits_past_poster_s`; crew name kept for the next group -> `test_next_from_done_resets_for_the_next_group`; block and contract drift -> `test_every_emitted_state_matches_the_contract_model`.

### Task H2: contract models, fixture scenario, regenerated specs

**Files:**
- Create: `surfaces/contract/quote_wall.py`, `surfaces/contract/fixtures/quote_wall/__init__.py`
- Modify: `surfaces/contract/models.py` (one import, one field on `StageStateSnapshot`, one union member), `surfaces/contract/fixtures/__init__.py` (one branch)
- Regenerate: `surfaces/contract/openapi.json`, `surfaces/contract/asyncapi.yaml`
- Test: `tests/test_quote_wall_contract_models.py`

**Interfaces:**
- Produces: S§4.10 exactly; `load_scenario("quote_wall")`; `surfaces.contract.fixtures.quote_wall.build_frames(now=None)` with five frames (W's tests rely on: frame 3 adds poster `quote-c-1765280300000-2` in front; frame 4 drops poster `quote-c-1765280000000-1`; frame 5 pauses the station with reason `quota`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_quote_wall_contract_models.py
# CoThinker — contract models and fixture scenario of the quote wall (issue #380)
"""python3 -m pytest -q tests/test_quote_wall_contract_models.py"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter, ValidationError

from surfaces.contract.__main__ import build_app
from surfaces.contract.fixtures import load_scenario
from surfaces.contract.generate_spec import check_specs
from surfaces.contract.models import StageStateSnapshot, ViewIntent
from surfaces.contract.quote_wall import QuoteWallIntent, StationState, TickerLine


def test_the_view_intent_union_accepts_the_quote_wall_kind():
    intent = TypeAdapter(ViewIntent).validate_python({"kind": "quote_wall", "id": "quote_wall:room"})
    assert isinstance(intent, QuoteWallIntent)


def test_a_snapshot_without_quote_wall_still_validates():
    frame = load_scenario("meeting")[0]
    assert StageStateSnapshot.model_validate(frame.snapshot.model_dump()).quote_wall is None


def test_station_state_rejects_an_unknown_phase():
    with pytest.raises(ValidationError):
        StationState(phase="dance", questions=[])


def test_the_ticker_holds_at_most_six_lines():
    with pytest.raises(ValidationError):
        QuoteWallIntent(ticker=[TickerLine(text="x", at="2026-12-09T10:00:00Z")] * 7)


def test_every_quote_wall_frame_pushes_its_full_snapshot():
    for frame in load_scenario("quote_wall"):
        (intent,) = [i for i in frame.view_intents if i.kind == "quote_wall"]
        assert intent.model_dump(exclude={"kind", "id"}) == frame.snapshot.quote_wall.model_dump()


def test_the_scenario_drops_a_poster_between_two_frames():
    ids = [[p.id for p in f.snapshot.quote_wall.posters] for f in load_scenario("quote_wall")]
    assert ["quote-c-1765280300000-2", "quote-c-1765280000000-1"] in ids and ["quote-c-1765280300000-2"] in ids


def test_fixture_mode_serves_the_quote_wall_snapshot():
    body = TestClient(build_app("quote_wall")).get("/snapshot").json()
    assert body["quote_wall"]["station"]["phase"] == "choose"


def test_the_committed_specs_match_the_models():
    assert check_specs() == []
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_quote_wall_contract_models.py`
Expected: `ModuleNotFoundError: No module named 'surfaces.contract.quote_wall'`.

- [ ] **Step 3: Implement**

```python
# surfaces/contract/quote_wall.py
# CoThinker — surfaces/contract/quote_wall.py: the quote wall's snapshot and push models (issue #380)
"""`StageStateSnapshot.quote_wall` and the `quote_wall` view intent (design
spec Q11, S§4.10). The host pushes the FULL state on every change, so a page
never merges and loses nothing if one push is dropped."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TICKER_MAX = 6
POSTERS_MAX = 50


class StationQuestion(BaseModel):
    id: str = Field(description="The question's id.", examples=["q1"])
    text: str = Field(description="The question as shown.", examples=["What should this place keep?"])


class StationPoster(BaseModel):
    quote: str = Field(description="The picked verbatim quote.", examples=["The lake should stay open for everyone."])
    crew: str = Field(description="The crew name the group typed.", examples=["Blue Herons"])
    question: str = Field(description="The question the group answered.", examples=["What should this place keep?"])


class StationState(BaseModel):
    """The `quote-station` block's `station:state` payload."""

    phase: Literal["choose", "name", "speak", "poster", "done"] = Field(examples=["speak"])
    questions: list[StationQuestion] = Field(description="The configured questions, in order.")
    question_id: str | None = Field(default=None, description="The chosen question; `None` before the choice.", examples=["q1"])
    crew: str = Field(default="", description="The crew name; empty before it is typed.", examples=["Blue Herons"])
    crew_max_chars: int = Field(default=24, description="Longest accepted crew name.", examples=[24])
    contribution_id: str | None = Field(default=None, description="The current recording's contribution.", examples=["c-1765280000000-1"])
    recording: bool = Field(default=False, description="True while the microphone is open.", examples=[True])
    speak_s: int = Field(default=180, description="Speaking-time limit in seconds.", examples=[180])
    started_at: float | None = Field(default=None, description="Epoch seconds the recording started.", examples=[1765280000.0])
    paused: bool = Field(default=False, description="True when no new recording may start.", examples=[False])
    paused_reason: Literal["quota", "closed"] | None = Field(default=None, examples=[None])
    poster_state: Literal["none", "pending", "ready", "no_quote"] = Field(default="none", examples=["ready"])
    poster: StationPoster | None = Field(default=None, description="The group's poster once ready.")


class TickerLine(BaseModel):
    text: str = Field(description="One final line of the current contribution.", examples=["We met here every summer as children."])
    at: str = Field(description="ISO-8601 UTC time of the line.", examples=["2026-12-09T10:00:05Z"])


class QuotePoster(BaseModel):
    id: str = Field(description="The published item id.", examples=["quote-c-1765280000000-1"])
    quote: str = Field(examples=["The lake should stay open for everyone."])
    crew: str = Field(examples=["Blue Herons"])
    question_id: str = Field(examples=["q1"])
    question: str = Field(examples=["What should this place keep?"])
    published_at: str = Field(description="ISO-8601 UTC.", examples=["2026-12-09T10:03:10Z"])


class QuoteWallSnapshot(BaseModel):
    station: StationState | None = Field(default=None, description="The station; `None` before the host started it.")
    ticker: list[TickerLine] = Field(default=[], max_length=TICKER_MAX,   # pydantic copies list defaults
                                     description="Finals of the current contribution, oldest first.")
    posters: list[QuotePoster] = Field(default=[], max_length=POSTERS_MAX,
                                       description="Active quotes, newest first.")


class QuoteWallIntent(QuoteWallSnapshot):
    """`quote_wall:room`: the full quote-wall state, pushed on every change."""

    kind: Literal["quote_wall"] = "quote_wall"
    id: str = Field(default="quote_wall:room", description="Identity a user action refers back to.", examples=["quote_wall:room"])
```

Additions to `surfaces/contract/models.py` (H only, additive):

```python
# surfaces/contract/models.py  (modify: after `from pydantic import BaseModel, ConfigDict, Field`)
from surfaces.contract.quote_wall import QuoteWallIntent, QuoteWallSnapshot
```

```python
# surfaces/contract/models.py  (modify: last field of StageStateSnapshot, after `screens`)
    quote_wall: QuoteWallSnapshot | None = Field(
        default=None,
        description="The quote wall: station state, live ticker and active"
        " posters, from the quote-wall host (issue #380); `None` outside a"
        " quote-wall session (key-absent-means-hidden).",
    )
```

```python
# surfaces/contract/models.py  (modify: the ViewIntent union, after `ScreenIntent,`)
        QuoteWallIntent,
```

```python
# surfaces/contract/fixtures/__init__.py  (modify: load_scenario, before the `raise`)
    if name == "quote_wall":
        from surfaces.contract.fixtures import quote_wall

        return quote_wall.build_frames()
```

```python
# surfaces/contract/fixtures/quote_wall/__init__.py
# CoThinker — fixture scenario `quote_wall` (issue #380): invented data only
"""Five frames: an idle station with one poster; a group speaking (ticker);
their poster published in front; the older poster deactivated by staff; the
speaking-time budget used up (station paused). Times anchored to `now`."""
from __future__ import annotations

import time
from datetime import datetime, timezone

from surfaces.contract.fixtures import Frame
from surfaces.contract.models import StageMain, StageStateSnapshot
from surfaces.contract.quote_wall import (QuotePoster, QuoteWallIntent, QuoteWallSnapshot, StationPoster,
                                          StationQuestion, StationState, TickerLine)

QUESTIONS = [StationQuestion(id="q1", text="What should this place keep?"),
             StationQuestion(id="q2", text="What would you change here first?"),
             StationQuestion(id="q3", text="Who is missing from this place?")]
OLD = QuotePoster(id="quote-c-1765280000000-1", quote="We met here every summer as children.",
                  crew="Night Owls", question_id="q1", question=QUESTIONS[0].text,
                  published_at="2026-12-09T09:56:30Z")
NEW = QuotePoster(id="quote-c-1765280300000-2", quote="The lake should stay open for everyone.",
                  crew="Blue Herons", question_id="q1", question=QUESTIONS[0].text,
                  published_at="2026-12-09T10:03:10Z")


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_frames(now: float | None = None) -> list[Frame]:
    now = time.time() if now is None else now
    t0 = _iso(now)

    def frame(delay_s: float, qw: QuoteWallSnapshot) -> Frame:
        snap = StageStateSnapshot(version=7, updated=t0, mirror="", main=StageMain(id="M0", markdown="", set_at=t0),
                                  parked=0, age_visible_after_s=20, follow_up_after_s=300, quote_wall=qw)
        return Frame(delay_s=delay_s, snapshot=snap, view_intents=[QuoteWallIntent(**qw.model_dump())])

    idle = StationState(phase="choose", questions=QUESTIONS)
    speaking = idle.model_copy(update={"phase": "speak", "question_id": "q1", "crew": "Blue Herons",
                                       "contribution_id": "c-1765280300000-2", "recording": True,
                                       "started_at": now + 1.0})
    ticker = [TickerLine(text="We used to swim here before school.", at=_iso(now + 4.0)),
              TickerLine(text="The lake should stay open for everyone.", at=_iso(now + 7.0))]
    poster = speaking.model_copy(update={"phase": "poster", "recording": False, "poster_state": "ready",
                                         "poster": StationPoster(quote=NEW.quote, crew=NEW.crew,
                                                                 question=NEW.question)})
    paused = idle.model_copy(update={"paused": True, "paused_reason": "quota"})
    return [
        frame(0.5, QuoteWallSnapshot(station=idle, posters=[OLD])),
        frame(1.0, QuoteWallSnapshot(station=speaking, ticker=ticker, posters=[OLD])),
        frame(1.0, QuoteWallSnapshot(station=poster, ticker=ticker, posters=[NEW, OLD])),
        frame(1.0, QuoteWallSnapshot(station=poster, ticker=ticker, posters=[NEW])),
        frame(1.0, QuoteWallSnapshot(station=paused, posters=[NEW])),
    ]
```

(The README sentence about `--fixtures quote_wall` is written by F, the single owner of `surfaces/contract/README.md`; the PR body of H names the command.)

Then regenerate:

Run: `python3 -m surfaces.contract.generate_spec`
Expected: exit 0; `git diff --stat` shows `openapi.json` and `asyncapi.yaml` changed (new schemas `QuoteWallSnapshot`, `QuoteWallIntent`, `StationState`, ...).

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_quote_wall_contract_models.py tests/test_surface_contract_models.py tests/test_surface_contract_fixture_mode.py`
Expected: no `failed`.

- [ ] **Step 5: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add surfaces/contract/quote_wall.py surfaces/contract/models.py surfaces/contract/fixtures/__init__.py surfaces/contract/fixtures/quote_wall surfaces/contract/openapi.json surfaces/contract/asyncapi.yaml tests/test_quote_wall_contract_models.py
git commit -s -m "feat(contract): quote-wall snapshot and push intent, fixture scenario quote_wall"
```

Mutants killed: intent not in the union (`dropped quote_wall` on every page) -> `test_the_view_intent_union_accepts_the_quote_wall_kind`; field made required (breaks every meeting snapshot) -> `test_a_snapshot_without_quote_wall_still_validates`; partial pushes (intent differs from snapshot) -> `test_every_quote_wall_frame_pushes_its_full_snapshot`; specs hand-edited or stale -> `test_the_committed_specs_match_the_models`; unbounded ticker -> `test_the_ticker_holds_at_most_six_lines`.

---

## Chain W — `room_display` layout `quote-wall`

Branch `380-quote-wall-w-wall-layout`. PR body `Part of #380`; states "the
meeting layout is unchanged: without `?layout=` the page is byte-for-byte the
same DOM, and an unknown intent kind is still only logged". Depends on H
(models and fixture scenario `quote_wall`).

Interfaces (S:Q11, S:Q12): URL `index.html?api=<base>/&layout=quote-wall[&rotate_s=<n>]`;
`<html data-layout="meeting"|"quote-wall">`; DOM hooks used by tests and by
the e2e of F: `#quote-wall[data-posters="<id> <id> ..."]`,
`#quote-wall[data-station="none"|"open"|"recording"|"paused"|"closed"]`,
`#qw-poster[data-current="<id>"]`, `#qw-ticker li`.

### Task W0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify: H is merged (`surfaces/contract/fixtures/quote_wall/__init__.py` exists, `load_scenario("quote_wall")` returns 5 frames, frame 4 drops `quote-c-1765280000000-1`); `surfaces/room_display/app.js` still reads `api` from the URL at its top line and keeps `HANDLED` as a `Set` (`app.js:8-13`); `surfaces/room_display/tests/conftest.py` provides `contract`, `surface_url`, `page`. On a mismatch: `FRAGE` in the PR.

### Task W1: the layout

**Files:**
- Create: `surfaces/room_display/quote-wall.js`
- Modify: `surfaces/room_display/app.js`, `surfaces/room_display/index.html`, `surfaces/room_display/texts.js`, `surfaces/room_display/style.css` (append), `surfaces/room_display/README.md`
- Test: `surfaces/room_display/tests/test_room_display_quote_wall.py`

**Interfaces:**
- Consumes: `StageStateSnapshot.quote_wall` and `QuoteWallIntent` (H); fixture frames `surfaces.contract.fixtures.quote_wall.build_frames`.
- Produces: `createQuoteWall({ root, rotateS, now }) -> { render(quoteWall|null), rotate() }` in `quote-wall.js`; the DOM hooks of the chain header.

- [ ] **Step 1: Write the failing tests**

```python
# surfaces/room_display/tests/test_room_display_quote_wall.py
# CoThinker — the room display's quote-wall layout (issue #380)
"""python3 -m pytest -q surfaces/room_display/tests/test_room_display_quote_wall.py

Frames come from the contract's fixture scenario `quote_wall` (chain H); the
fixture server replays them once, so every wait targets the final state of
the frames handed in."""
from __future__ import annotations

import re
from pathlib import Path

from surfaces.contract.fixtures import Frame
from surfaces.contract.fixtures.quote_wall import build_frames

SURFACE_DIR = Path(__file__).resolve().parents[1]
OLD, NEW = "quote-c-1765280000000-1", "quote-c-1765280300000-2"
MARKER = "/* quote-wall layout (issue #380) */"
FORBIDDEN = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|font-family:\s*(?!var\()"
    r"|(?<![\w.-])(?!1px\b)\d*\.?\d+(?:px|rem|em|pt|vh|vw)\b")


def literals(css: str) -> list[str]:
    return [m.group(0) for m in FORBIDDEN.finditer(re.sub(r"/\*.*?\*/", "", css, flags=re.S))]


def open_wall(contract, surface_url, page, frames, extra=""):
    api = contract(frames)
    page.goto(f"{surface_url}?api={api}/&layout=quote-wall{extra}")
    page.wait_for_selector('html[data-layout="quote-wall"]')


def test_the_wall_layout_shows_only_the_wall(contract, surface_url, page):
    open_wall(contract, surface_url, page, build_frames())
    assert (page.is_visible("#quote-wall"), page.is_visible("header.top"), page.is_visible("aside.left")) == (
        True, False, False)


def test_a_deactivated_poster_leaves_the_wall(contract, surface_url, page):
    open_wall(contract, surface_url, page, build_frames())
    page.wait_for_selector(f'#quote-wall[data-posters="{NEW}"]', state="attached", timeout=10000)
    assert page.get_attribute("#qw-poster", "data-current") == NEW


def test_the_newest_poster_is_shown_first(contract, surface_url, page):
    frames = build_frames()
    open_wall(contract, surface_url, page, [frames[2]])
    page.wait_for_selector(f'#quote-wall[data-posters="{NEW} {OLD}"]', state="attached", timeout=10000)
    assert page.inner_text("#qw-poster blockquote") == "The lake should stay open for everyone."


def test_posters_rotate(contract, surface_url, page):
    open_wall(contract, surface_url, page, [build_frames()[2]], "&rotate_s=1")
    page.wait_for_selector(f'#qw-poster[data-current="{OLD}"]', timeout=10000)


def test_the_ticker_shows_the_current_contribution(contract, surface_url, page):
    open_wall(contract, surface_url, page, [build_frames()[1]])
    page.wait_for_function("document.querySelectorAll('#qw-ticker li').length === 2", timeout=10000)
    assert page.inner_text("#qw-ticker li:last-child") == "The lake should stay open for everyone."


def test_a_paused_station_is_shown(contract, surface_url, page):
    open_wall(contract, surface_url, page, build_frames())
    page.wait_for_selector('#quote-wall[data-station="paused"]', state="attached", timeout=10000)
    assert page.inner_text("#qw-station") == "The station is paused."


def test_without_posters_the_wall_shows_its_empty_text(contract, surface_url, page):
    first = build_frames()[0]
    empty = first.snapshot.model_copy(update={"quote_wall": first.snapshot.quote_wall.model_copy(
        update={"posters": []})})
    open_wall(contract, surface_url, page, [Frame(delay_s=0.0, snapshot=empty, view_intents=[])])
    page.wait_for_selector('[data-empty="quote-wall"]:not([hidden])')
    assert page.is_hidden("#qw-poster")


def test_the_meeting_layout_is_unchanged(contract, surface_url, page):
    api = contract(build_frames())
    with page.expect_console_message(lambda m: m.text == "dropped quote_wall", timeout=10000):
        page.goto(f"{surface_url}?api={api}/")
    assert (page.get_attribute("html", "data-layout"), page.is_hidden("#quote-wall"),
            page.is_visible("aside.left")) == ("meeting", True, True)


def test_the_wall_css_uses_tokens_only():
    css = (SURFACE_DIR / "style.css").read_text(encoding="utf-8")
    assert MARKER in css
    assert literals(css.split(MARKER, 1)[1]) == []
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q surfaces/room_display/tests/test_room_display_quote_wall.py`
Expected: every test fails (`html[data-layout=...]` never appears -> timeout; the CSS test fails on the missing marker).

- [ ] **Step 3: Implement**

```js
// # surfaces/room_display/quote-wall.js
// The room display's quote-wall layout (issue #380, block 5): a live ticker of the
// current contribution and a carousel of the active posters, newest first.
// Renders only the snapshot's `quote_wall` field (surfaces/contract/quote_wall.py).
// A new poster jumps to the front; a deactivated one leaves at the next render.
import { TEXT } from "./texts.js";

export function createQuoteWall({ root = document.getElementById("quote-wall"), rotateS = 10, now = () => Date.now() } = {}) {
  const posterEl = root.querySelector("#qw-poster");
  const emptyEl = root.querySelector('[data-empty="quote-wall"]');
  const tickerEl = root.querySelector("#qw-ticker");
  const stationEl = root.querySelector("#qw-station");
  let posters = [];
  let currentId = null;
  let newestSeen = null;
  let shownAt = now();

  function show(poster) {
    currentId = poster ? poster.id : null;
    shownAt = now();
    posterEl.hidden = !poster;
    emptyEl.hidden = !!poster;
    posterEl.dataset.current = currentId || "";
    if (!poster) return;
    posterEl.querySelector("blockquote").textContent = poster.quote;
    posterEl.querySelector(".qw-crew").textContent = poster.crew;
    posterEl.querySelector(".qw-question").textContent = poster.question;
  }

  function stationKey(station) {
    if (!station) return "none";
    if (station.paused) return station.paused_reason === "closed" ? "closed" : "paused";
    return station.recording ? "recording" : "open";
  }

  function render(quoteWall) {
    const state = quoteWall || { station: null, ticker: [], posters: [] };
    posters = state.posters || [];
    root.dataset.posters = posters.map((p) => p.id).join(" ");
    const newest = posters.length ? posters[0].id : null;
    if (newest !== newestSeen) {
      newestSeen = newest;
      show(posters[0] || null);
    } else if (!posters.some((p) => p.id === currentId)) {
      show(posters[0] || null);
    }
    tickerEl.replaceChildren(...(state.ticker || []).map((line) => {
      const li = document.createElement("li");
      li.textContent = line.text;
      return li;
    }));
    root.dataset.station = stationKey(state.station);
    stationEl.textContent = TEXT.quoteWall.station[root.dataset.station];
  }

  function rotate() {
    if (posters.length < 2 || now() - shownAt < rotateS * 1000) return;
    const index = posters.findIndex((p) => p.id === currentId);
    show(posters[(index + 1) % posters.length]);
  }

  emptyEl.textContent = TEXT.quoteWall.empty;
  show(null);
  return { render, rotate };
}
```

```js
// # surfaces/room_display/app.js  (replace: const api = new URLSearchParams(location.search).get("api") || "/";)
import { createQuoteWall } from "./quote-wall.js";

const params = new URLSearchParams(location.search);
const api = params.get("api") || "/";
// Layout (issue #380): `meeting` (default, unchanged) or `quote-wall`.
const layout = params.get("layout") === "quote-wall" ? "quote-wall" : "meeting";
document.documentElement.dataset.layout = layout;
```

Move the new `import` line up to the other two imports at the top of the file (ES module imports must be top-level; keeping them together is the file's style).

```js
// # surfaces/room_display/app.js  (insert after: the closing `]);` of `const HANDLED = new Set([...`)
const quoteWall = layout === "quote-wall" ? createQuoteWall({ rotateS: Number(params.get("rotate_s")) || 10 }) : null;
if (quoteWall) HANDLED.add("quote_wall");
```

```js
// # surfaces/room_display/app.js  (insert after: `  views.renderMemory(snapshot.knowledge);` inside renderAll)
  if (quoteWall) quoteWall.render(snapshot.quote_wall || null);
```

```js
// # surfaces/room_display/app.js  (replace: `  } else if (intent.kind === "voice") {` -> add a branch before it)
  } else if (intent.kind === "quote_wall") {
    snapshot.quote_wall = { station: intent.station, ticker: intent.ticker, posters: intent.posters };
  } else if (intent.kind === "voice") {
```

```js
// # surfaces/room_display/app.js  (insert after: `  views.showView(switcher.current(), switcher.mode(), switcher.remainingMs());` inside setInterval)
  if (quoteWall) quoteWall.rotate();
```

```html
<!-- # surfaces/room_display/index.html  (insert after: `  </main>`) -->
  <section id="quote-wall" class="quote-wall" aria-live="polite">
    <figure id="qw-poster" class="qw-poster" hidden>
      <blockquote></blockquote>
      <figcaption><span class="qw-crew"></span><span class="qw-question"></span></figcaption>
    </figure>
    <p class="empty" data-empty="quote-wall"></p>
    <ol id="qw-ticker" class="qw-ticker"></ol>
    <p id="qw-station" class="qw-station" role="status"></p>
  </section>
```

```js
// # surfaces/room_display/texts.js  (replace: `  menu: "Choose view (M)",`)
  menu: "Choose view (M)",
  quoteWall: {
    empty: "The first quotes appear here soon.",
    station: {
      none: "", open: "Station open: choose a question and speak.", recording: "A group is speaking now.",
      paused: "The station is paused.", closed: "The station is closed.",
    },
  },
```

```css
/* # surfaces/room_display/style.css  (append) */
/* quote-wall layout (issue #380) */
#quote-wall { display: none; }
[data-layout="quote-wall"] body { grid-template: "wall" 1fr / 1fr; }
[data-layout="quote-wall"] body > :not(#quote-wall) { display: none; }
[data-layout="quote-wall"] #quote-wall {
  grid-area: wall; display: grid; grid-template-rows: 1fr auto auto; gap: var(--ct-space-32); min-height: 0;
}
.qw-poster {
  margin: 0; align-self: center; background: var(--ct-sheet); border: 1px solid var(--ct-rule);
  border-radius: var(--ct-radius-16); padding: var(--ct-space-64);
}
.qw-poster blockquote { margin: 0 0 var(--ct-space-32); font-size: var(--ct-display-main); line-height: 1.2; }
.qw-crew { display: block; color: var(--ct-accent); font-size: var(--ct-display-agenda); }
.qw-question { display: block; color: var(--ct-muted); font-size: var(--ct-display-note); margin-top: var(--ct-space-12); }
.qw-ticker { display: flex; flex-direction: column; gap: var(--ct-space-8); color: var(--ct-muted); }
.qw-ticker li:last-child { color: var(--ct-ink); }
.qw-station { font-family: var(--ct-font-mono); font-size: var(--ct-display-note); color: var(--ct-muted); }
#quote-wall[data-station="paused"] .qw-station, #quote-wall[data-station="closed"] .qw-station { color: var(--ct-warn); }
```

`surfaces/room_display/README.md`, section "Details", append:

```markdown
Layout `quote-wall` (issue #380): `index.html?api=<base>/&layout=quote-wall[&rotate_s=10]` shows only the
quote wall from the snapshot's `quote_wall` field: the active posters as a carousel (newest first, a new
poster jumps to the front, a deactivated one leaves at once) and a ticker of the current contribution.
Try it without a host: `python -m surfaces.contract --fixtures quote_wall`. Code: `quote-wall.js`.
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q surfaces/room_display`
Expected: no `failed` (the 9 new tests pass; every existing room-display test, including `test_room_display_conformance.py`, stays green).

- [ ] **Step 5: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add surfaces/room_display/quote-wall.js surfaces/room_display/app.js surfaces/room_display/index.html surfaces/room_display/texts.js surfaces/room_display/style.css surfaces/room_display/README.md surfaces/room_display/tests/test_room_display_quote_wall.py
git commit -s -m "feat(room-display): quote-wall layout with poster carousel and live ticker"
```

Mutants killed: a deactivated poster stays in the carousel -> `test_a_deactivated_poster_leaves_the_wall`; new poster appended at the back -> `test_the_newest_poster_is_shown_first`; no rotation -> `test_posters_rotate`; ticker not rendered -> `test_the_ticker_shows_the_current_contribution`; paused not shown -> `test_a_paused_station_is_shown`; wall shown in the meeting layout or meeting layout handling `quote_wall` -> `test_the_meeting_layout_is_unchanged`; colour or size literal -> `test_the_wall_css_uses_tokens_only`.

---

## Chain S — station reference page

Branch `380-quote-wall-s-station-page`. PR body `Part of #380`; names the
reference page as one possible station page: "an external page author wires
their own page to the same contract (README of `surfaces/quote_wall/`)".
Depends on D (`offline-buffer.js`) and H (models, fixture scenario).

Interfaces (S:Q10, S§4.2, S§4.8, S§4.11): page `station.html?api=<base>/[&capture=<path>/]`,
served by the host at `/pages/station/station.html` (F); capture worklet
from `<capture>` (default `../capture/`, i.e. `/pages/capture/`, F serves the
four reused files); posts the contract's `ChooseAction` / `EditAction` /
`TapAction` to `POST <api>station/actions`; renders
`StageStateSnapshot.quote_wall.station` from `/snapshot` and every
`quote_wall` intent on `/events`. DOM hooks for tests (and F's e2e):
`html[data-phase]`, `html[data-net="online"|"offline"|"uploading"|"sent"|"failed"]`,
`#questions button[data-option]`, `#crew`, `#keyboard button[data-key]`,
`#crew-ok`, `#record`, `#poster blockquote`, `#net`, `#paused`.
Test seam: `window.__stationOpenMic(onPcm) -> Promise<{stop()}>` replaces the
microphone when defined (set only by tests through `add_init_script`).

### Task S0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify: D and H are merged (`surfaces/quote_wall/static/offline-buffer.js` exports `createStationAudio` and `resumePending`; `load_scenario("quote_wall")` works); `surfaces/inscribe_workshop/static/audio-worklet.js` still registers `"table-capture"` and posts `{kind: "pcm", buf}` (`:50-55`), importing only `./vad.js`, `./gain-calibration.js`, `./pcm.js`. If `surfaces/quote_wall/__init__.py` or `static/tokens.css` exist they match the hotspot rules. On a mismatch: `FRAGE` in the PR.

### Task S1: the station page

**Files:**
- Create: `surfaces/quote_wall/static/station.html`, `station.js`, `station.css`, `station-texts.js`, `keyboard.js`, `surfaces/quote_wall/README.md`; generate `surfaces/quote_wall/static/tokens.css` (hotspot); `surfaces/quote_wall/__init__.py` (hotspot content, if not on main)
- Test: `surfaces/quote_wall/tests/test_station_chromium.py`

**Interfaces:**
- Consumes: `createStationAudio`, `resumePending` (D); `StationState` (H); the action models of `surfaces/contract/models.py`.
- Produces: the page and DOM hooks of the chain header; `createKeyboard(container, { onKey, labels })` in `keyboard.js`.

- [ ] **Step 1: Generate the tokens file**

Run: `python -m surfaces.design.build --out-dir surfaces/quote_wall/static`
Expected: `surfaces/quote_wall/static/tokens.css` exists, starts with the generated marker, and (if C landed first) is unchanged (`git status` shows no diff for it).

- [ ] **Step 2: Write the failing Chromium test**

```python
# surfaces/quote_wall/tests/test_station_chromium.py
# CoThinker — the station reference page in headless Chromium (issue #380)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_station_chromium.py

The page runs against the contract's fixture mode (chain H's models) on one
origin, as the host serves it (`/pages/station/`). Actions are captured by
Playwright route interception; the microphone is replaced by the page's test
seam `window.__stationOpenMic`."""
from __future__ import annotations

import re
import time
from pathlib import Path

import pytest
from fastapi.staticfiles import StaticFiles

from surfaces.contract.app import create_app
from surfaces.contract.check import _ServerThread
from surfaces.contract.fixtures import Frame
from surfaces.contract.fixtures.quote_wall import build_frames
from surfaces.contract.player import ScenarioPlayer
from surfaces.contract.quote_wall import QuoteWallIntent

STATIC = Path(__file__).resolve().parents[1] / "static"
FORBIDDEN = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|font-family:\s*(?!var\()"
    r"|(?<![\w.-])(?!1px\b)\d*\.?\d+(?:px|rem|em|pt|vh|vw)\b")
FAKE_MIC = """
window.__stationOpenMic = async (onPcm) => {
  const timer = setInterval(() => onPcm(new Uint8Array(3200).buffer), 100);
  return { stop() { clearInterval(timer); } };
};
"""

_frames = build_frames()
IDLE = _frames[0].snapshot.quote_wall.station
NAME = IDLE.model_copy(update={"phase": "name", "question_id": "q1"})
SPEAK = NAME.model_copy(update={"phase": "speak", "crew": "BLUE"})
POSTER = _frames[2].snapshot.quote_wall.station


def literals(css: str) -> list[str]:
    return [m.group(0) for m in FORBIDDEN.finditer(re.sub(r"/\*.*?\*/", "", css, flags=re.S))]


def frames_with(*stations, delays=None):
    base = _frames[0].snapshot
    out = []
    for i, station in enumerate(stations):
        qw = base.quote_wall.model_copy(update={"station": station})
        out.append(Frame(delay_s=delays[i] if delays else 0.0, snapshot=base.model_copy(update={"quote_wall": qw}),
                         view_intents=[QuoteWallIntent(**qw.model_dump())]))
    return out


@pytest.fixture
def station():
    sync_api = pytest.importorskip("playwright.sync_api")
    servers = []
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"chromium unavailable: {exc}")

        def open_page(frames):
            app = create_app(ScenarioPlayer(frames, frames[0].snapshot))
            app.mount("/pages/station", StaticFiles(directory=STATIC), name="station")
            server = _ServerThread(app)
            servers.append(server)
            base = server.start()
            page = browser.new_page()
            page.add_init_script(FAKE_MIC)
            posted = []

            def capture(route):
                posted.append(route.request.post_data_json)
                route.fulfill(status=202, json={"accepted": True})

            page.route("**/station/actions", capture)
            page.goto(f"{base}/pages/station/station.html?api=/")
            page.wait_for_selector("html[data-phase]")
            return page, posted

        yield open_page
        browser.close()
    for server in servers:
        server.stop()


def wait_posted(posted, timeout_s=5.0):
    end = time.monotonic() + timeout_s
    while not posted and time.monotonic() < end:
        time.sleep(0.05)
    return posted


def test_choose_shows_one_button_per_question(station):
    page, _ = station(frames_with(IDLE))
    assert page.eval_on_selector_all("#questions button", "bs => bs.map(b => b.dataset.option)") == ["q1", "q2", "q3"]


def test_tapping_a_question_posts_a_choose_action(station):
    page, posted = station(frames_with(IDLE))
    page.click('#questions button[data-option="q2"]')
    assert wait_posted(posted) == [{"kind": "choose", "intent_id": "station:question", "option": "q2"}]


def test_the_keyboard_types_into_the_crew_field(station):
    page, _ = station(frames_with(NAME))
    for key in "BLUE":
        page.click(f'#keyboard button[data-key="{key}"]')
    assert page.input_value("#crew") == "BLUE"


def test_the_crew_field_stops_at_the_limit(station):
    page, _ = station(frames_with(NAME))
    for _ in range(30):
        page.click('#keyboard button[data-key="A"]')
    assert len(page.input_value("#crew")) == 24


def test_ok_posts_the_crew_name(station):
    page, posted = station(frames_with(NAME))
    for key in "BLUE":
        page.click(f'#keyboard button[data-key="{key}"]')
    page.click("#crew-ok")
    assert wait_posted(posted) == [{"kind": "edit", "intent_id": "station:crew", "text": "BLUE"}]


def test_start_posts_a_record_tap(station):
    page, posted = station(frames_with(SPEAK))
    page.click("#record")
    assert wait_posted(posted) == [{"kind": "tap", "intent_id": "station:record", "target": "record",
                                    "payload": {"op": "start"}}]


def test_an_unreachable_audio_socket_shows_offline_will_be_sent_later(station):
    recording = SPEAK.model_copy(update={"recording": True, "contribution_id": "c-1765280300000-2",
                                         "started_at": time.time() + 4.0})
    page, _ = station(frames_with(SPEAK, recording, delays=[0.0, 4.0]))
    page.click("#record")
    page.wait_for_selector('html[data-net="offline"]', state="attached", timeout=15000)
    assert page.inner_text("#net") == "Offline: your recording is kept and sent later."


def test_the_poster_shows_the_quote(station):
    page, _ = station(frames_with(POSTER))
    assert page.inner_text("#poster blockquote") == "The lake should stay open for everyone."


def test_a_paused_station_shows_paused_and_disables_start(station):
    page, _ = station(frames_with(SPEAK.model_copy(update={"paused": True, "paused_reason": "quota"})))
    assert (page.is_visible("#paused"), page.is_disabled("#record")) == (True, True)


def test_station_css_uses_tokens_only():
    assert literals((STATIC / "station.css").read_text(encoding="utf-8")) == []
```

- [ ] **Step 3: Run to see it fail**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_station_chromium.py`
Expected: `test_station_css_uses_tokens_only` FAILS (`FileNotFoundError`); the browser tests fail (404 for `station.html`, timeout on `html[data-phase]`) or skip without Chromium.

- [ ] **Step 4: Implement**

```js
// # surfaces/quote_wall/static/station-texts.js
// Every string of the station reference page (issue #380). A deployment that wants
// other words replaces this file or builds its own page against the same contract.
export const TEXT = {
  title: "Quote station",
  choose: "Choose a question",
  name: "Your crew name",
  nameHint: (max) => `1 to ${max} characters`,
  ok: "OK",
  space: "Space",
  backspace: "Delete",
  speak: "Speak about your question",
  start: "Start",
  stop: "Stop",
  posterPending: "Picking your quote …",
  noQuote: "No sentence fit on a poster this time. Thank you for speaking!",
  next: "Next",
  thanks: "Thank you! Your quote goes on the wall.",
  paused: { quota: "The station is paused.", closed: "The station is closed." },
  net: {
    online: "", sent: "", offline: "Offline: your recording is kept and sent later.",
    uploading: "Sending your recording …", failed: "Your recording could not be sent.",
  },
  unreachable: "The station cannot reach the server.",
};
```

```js
// # surfaces/quote_wall/static/keyboard.js
// On-screen keyboard for the kiosk station (issue #380, block 2): no system keyboard,
// one button per key. Calls onKey(<character>) or onKey("Backspace").
const ROWS = ["1234567890", "QWERTYUIOP", "ASDFGHJKL-", "ZXCVBNM"];

export function createKeyboard(container, { onKey, labels }) {
  const rows = ROWS.map((row) => [...row]);
  rows.push([" ", "Backspace"]);
  container.replaceChildren(...rows.map((row) => {
    const line = document.createElement("div");
    line.className = "key-row";
    for (const key of row) {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.key = key;
      button.textContent = key === " " ? labels.space : key === "Backspace" ? labels.backspace : key;
      button.addEventListener("click", () => onKey(key));
      line.append(button);
    }
    return line;
  }));
}
```

```html
<!-- # surfaces/quote_wall/static/station.html -->
<!DOCTYPE html>
<!--
  CoThinker quote station, reference page (issue #380). Talks only to the
  documented contract: GET /snapshot, GET /events, POST /station/actions,
  WS /station/audio and the upload routes (surfaces/quote_wall/README.md).
-->
<html lang="en" data-theme="display" data-net="online">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quote station</title>
  <link rel="stylesheet" href="tokens.css">
  <link rel="stylesheet" href="station.css">
  <script type="module" src="station.js"></script>
</head>
<body>
  <main id="station">
    <section data-phase="choose" hidden><h1 data-text="choose"></h1><div id="questions" class="questions"></div></section>
    <section data-phase="name" hidden>
      <h1 data-text="name"></h1>
      <p class="question" data-question></p>
      <div class="crew-line"><input id="crew" readonly inputmode="none" autocomplete="off"><span id="crew-count" class="hint"></span></div>
      <div id="keyboard" class="keyboard"></div>
      <button id="crew-ok" type="button" class="primary" data-text="ok"></button>
    </section>
    <section data-phase="speak" hidden>
      <h1 data-text="speak"></h1>
      <p class="question" data-question></p>
      <p id="countdown" class="countdown"></p>
      <button id="record" type="button" class="primary"></button>
    </section>
    <section data-phase="poster" hidden>
      <figure id="poster" class="poster"><blockquote></blockquote><figcaption></figcaption></figure>
      <p id="poster-status" class="hint"></p>
      <button id="next-poster" type="button" data-text="next"></button>
    </section>
    <section data-phase="done" hidden>
      <h1 data-text="thanks"></h1>
      <button id="next-done" type="button" data-text="next"></button>
    </section>
    <p id="net" class="net" role="status"></p>
    <div id="paused" class="paused" hidden><p id="paused-text"></p></div>
  </main>
</body>
</html>
```

```js
// # surfaces/quote_wall/static/station.js
// The quote station's reference page (issue #380, blocks 2-4). State comes only from
// the snapshot's `quote_wall.station` (surfaces/contract/quote_wall.py) and its push;
// taps go to POST <api>station/actions; audio goes through offline-buffer.js.
import { TEXT } from "./station-texts.js";
import { createKeyboard } from "./keyboard.js";
import { createStationAudio, resumePending } from "./offline-buffer.js";

const params = new URLSearchParams(location.search);
const api = params.get("api") || "/";
const capture = params.get("capture") || "../capture/";
const $ = (id) => document.getElementById(id);
const root = document.documentElement;

let station = null;
let mic = null;
let pcmBeforeId = [];
let audio = null;
let audioFor = null;

async function act(body) {
  try {
    await fetch(`${api}station/actions`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch (err) {
    $("net").textContent = TEXT.unreachable;
  }
}

function setNet(state) {
  root.dataset.net = state;
  $("net").textContent = TEXT.net[state] || "";
}

async function openMic(onPcm) {
  if (window.__stationOpenMic) return window.__stationOpenMic(onPcm);   // test seam
  const stream = await navigator.mediaDevices.getUserMedia({ audio: {
    channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  const ctx = new AudioContext();
  await ctx.audioWorklet.addModule(`${capture}audio-worklet.js`);
  const node = new AudioWorkletNode(ctx, "table-capture", { numberOfInputs: 1, numberOfOutputs: 0 });
  node.port.onmessage = (e) => { if (e.data && e.data.kind === "pcm") onPcm(e.data.buf); };
  ctx.createMediaStreamSource(stream).connect(node);
  await ctx.resume();
  return { stop() { stream.getTracks().forEach((t) => t.stop()); ctx.close(); } };
}

function onPcm(buf) {
  if (audio) audio.pushPcm(buf); else pcmBeforeId.push(buf);
}

async function startRecording() {
  pcmBeforeId = [];
  act({ kind: "tap", intent_id: "station:record", target: "record", payload: { op: "start" } });
  mic = await openMic(onPcm);
}

function attachAudio(cid) {
  audioFor = cid;
  audio = createStationAudio({ baseUrl: api, contributionId: cid, onState: setNet });
  for (const buf of pcmBeforeId) audio.pushPcm(buf);
  pcmBeforeId = [];
}

function endRecording() {
  if (mic) mic.stop();
  mic = null;
  if (audio) audio.stop();
  audio = null;
}

function renderQuestions(st) {
  $("questions").replaceChildren(...st.questions.map((q) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.option = q.id;
    button.textContent = q.text;
    button.addEventListener("click", () => act({ kind: "choose", intent_id: "station:question", option: q.id }));
    return button;
  }));
}

function renderPoster(st) {
  const fig = $("poster");
  fig.hidden = st.poster_state !== "ready";
  if (st.poster) {
    fig.querySelector("blockquote").textContent = st.poster.quote;
    fig.querySelector("figcaption").textContent = `${st.poster.crew} · ${st.poster.question}`;
  }
  $("poster-status").textContent = st.poster_state === "pending" ? TEXT.posterPending
    : st.poster_state === "no_quote" ? TEXT.noQuote : "";
}

function render(st) {
  if (!st) return;
  const entered = !station || station.phase !== st.phase;
  station = st;
  root.dataset.phase = st.phase;
  for (const section of document.querySelectorAll("section[data-phase]")) section.hidden = section.dataset.phase !== st.phase;
  const question = st.questions.find((q) => q.id === st.question_id);
  for (const el of document.querySelectorAll("[data-question]")) el.textContent = question ? question.text : "";
  $("paused").hidden = !st.paused;
  $("paused-text").textContent = st.paused ? TEXT.paused[st.paused_reason] : "";
  if (st.phase === "choose") renderQuestions(st);
  if (st.phase === "name") {
    $("crew").maxLength = st.crew_max_chars;
    if (entered) $("crew").value = "";
    $("crew-count").textContent = TEXT.nameHint(st.crew_max_chars);
  }
  $("record").textContent = st.recording ? TEXT.stop : TEXT.start;
  $("record").disabled = st.paused && !st.recording;
  if (st.phase === "poster") renderPoster(st);
  if (st.recording && st.contribution_id && audioFor !== st.contribution_id && mic) attachAudio(st.contribution_id);
  if (!st.recording && (mic || audio)) endRecording();
}

function onKey(key) {
  const input = $("crew");
  if (key === "Backspace") input.value = input.value.slice(0, -1);
  else if (input.value.length < input.maxLength) input.value += key;
}

async function refresh() {
  try {
    const response = await fetch(`${api}snapshot`);
    const snapshot = await response.json();
    render(snapshot.quote_wall && snapshot.quote_wall.station);
  } catch (err) {
    $("net").textContent = TEXT.unreachable;
  }
}

function tickCountdown() {
  if (!station || !station.recording || station.started_at == null) { $("countdown").textContent = ""; return; }
  const left = Math.max(0, Math.round(station.speak_s - (Date.now() / 1000 - station.started_at)));
  $("countdown").textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
}

document.title = TEXT.title;
for (const el of document.querySelectorAll("[data-text]")) el.textContent = TEXT[el.dataset.text];
createKeyboard($("keyboard"), { onKey, labels: { space: TEXT.space, backspace: TEXT.backspace } });
$("crew-ok").addEventListener("click", () => act({ kind: "edit", intent_id: "station:crew", text: $("crew").value }));
$("record").addEventListener("click", () => {
  if (station && station.recording) act({ kind: "tap", intent_id: "station:record", target: "record", payload: { op: "stop" } });
  else startRecording();
});
for (const id of ["next-poster", "next-done"]) {
  $(id).addEventListener("click", () => act({ kind: "tap", intent_id: "station:next", target: "next", payload: {} }));
}
const events = new EventSource(`${api}events`);
events.addEventListener("open", refresh);
events.addEventListener("view-intent", (event) => {
  const intent = JSON.parse(event.data);
  if (intent.kind === "quote_wall") render(intent.station);
});
setInterval(tickCountdown, 250);
resumePending({ baseUrl: api, onState: setNet }).catch(() => {});
refresh();
```

```css
/* # surfaces/quote_wall/static/station.css */
/* Quote station reference page (issue #380): every value from tokens.css (ADR 0023). */
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; }
body {
  background: var(--ct-surface); color: var(--ct-ink); font-family: var(--ct-font-sans);
  font-size: var(--ct-display-side);
}
main { height: 100%; padding: var(--ct-space-48); display: flex; flex-direction: column; gap: var(--ct-space-32); }
section { display: flex; flex-direction: column; gap: var(--ct-space-32); flex: 1; }
[hidden] { display: none !important; }
h1 { margin: 0; font-size: var(--ct-display-agenda); font-weight: 400; }
.question { margin: 0; color: var(--ct-accent); font-size: var(--ct-display-agenda); }
.questions { display: grid; gap: var(--ct-space-24); }
button {
  font: inherit; color: var(--ct-ink); background: var(--ct-sheet); border: 1px solid var(--ct-rule);
  border-radius: var(--ct-radius-16); padding: var(--ct-space-24); cursor: pointer;
}
button.primary { border-color: var(--ct-accent); color: var(--ct-accent); }
button:disabled { color: var(--ct-muted); border-color: var(--ct-rule); cursor: default; }
.crew-line { display: flex; gap: var(--ct-space-16); align-items: baseline; }
#crew {
  font: inherit; flex: 1; background: var(--ct-sheet); color: var(--ct-ink);
  border: 1px solid var(--ct-accent); border-radius: var(--ct-radius-8); padding: var(--ct-space-16);
}
.keyboard { display: flex; flex-direction: column; gap: var(--ct-space-8); }
.key-row { display: flex; gap: var(--ct-space-8); justify-content: center; }
.key-row button { min-width: var(--ct-space-64); padding: var(--ct-space-16); }
.hint, .net { margin: 0; color: var(--ct-muted); font-size: var(--ct-display-note); }
[data-net="offline"] .net, [data-net="failed"] .net { color: var(--ct-warn); }
.countdown { margin: 0; font-family: var(--ct-font-mono); font-size: var(--ct-display-value); }
.poster { margin: 0; background: var(--ct-sheet); border: 1px solid var(--ct-rule); border-radius: var(--ct-radius-16); padding: var(--ct-space-48); }
.poster blockquote { margin: 0 0 var(--ct-space-24); font-size: var(--ct-display-main); }
.poster figcaption { color: var(--ct-muted); font-size: var(--ct-display-note); }
.paused {
  position: fixed; inset: 0; display: flex; align-items: center; justify-content: center;
  background: var(--ct-surface); color: var(--ct-warn); font-size: var(--ct-display-agenda);
}
```

```markdown
# surfaces/quote_wall/README.md
# quote_wall

## What it does

The quote wall's network pieces and reference pages (issue #380): the public quote feed, the password-protected curation page, the late-upload routes for audio buffered offline, the browser offline buffer, and the station reference page. The host (`gateway/quote_wall_host.py`) mounts them; the room display shows the wall (`surfaces/room_display`, `?layout=quote-wall`).

## API / entry points

- `feed.py`: `GET /feed/v1/quotes` (public JSON, CORS from config).
- `curation.py`: `/curation/` page and `/curation/api/*` (Bearer password).
- `upload.py`, `chunks.py`, `late.py`: `/station/health`, `PUT /station/contributions/{cid}/chunks/{seq}`, `POST /station/contributions/{cid}/complete`; late transcription through the configured STT seam.
- `static/offline-buffer.js`: `createStationAudio`, `countRecords`, `resumePending` (self-contained ES module).
- `static/station.html`: the reference station page.

### Building your own station page

A page needs only the contract: read `GET /snapshot` (`quote_wall.station`, model `StationState` in `surfaces/contract/quote_wall.py`) and listen to `GET /events` for `quote_wall` intents; send `POST /station/actions` with `ChooseAction` (`station:question`), `EditAction` (`station:crew`), `TapAction` (`station:record` with `{"op": "start"|"stop"}`, `station:next`). When the state shows `recording: true` with a `contribution_id`, create `createStationAudio({ baseUrl, contributionId })` from `static/offline-buffer.js`, feed it s16le mono 16 kHz PCM with `pushPcm`, and call `stop()` when the state ends the recording. The module keeps recording through a network drop and uploads afterwards; call `resumePending({ baseUrl })` once on page load. Try everything without a host: `python -m surfaces.contract --fixtures quote_wall`.

## Governing ADR

[0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract), [0023](../../docs/adr/0023-design-tokens.md) (design tokens), [0017](../../docs/adr/0017-network-seams-fastapi-blocks-in-process.md) (network seams on FastAPI)

## Run its tests

```bash
python3 -m pytest -q surfaces/quote_wall/tests
```

## Start here

`surfaces/quote_wall/static/station.js`
```

- [ ] **Step 5: Run to see it pass**

Run: `python3 -m pytest -q surfaces/quote_wall/tests/test_station_chromium.py surfaces/design/tests/test_no_hardcoded_colors.py`
Expected: no `failed` (`10 passed` with Chromium).

- [ ] **Step 6: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add surfaces/quote_wall/__init__.py surfaces/quote_wall/README.md surfaces/quote_wall/static/station.html surfaces/quote_wall/static/station.js surfaces/quote_wall/static/station.css surfaces/quote_wall/static/station-texts.js surfaces/quote_wall/static/keyboard.js surfaces/quote_wall/static/tokens.css surfaces/quote_wall/tests/test_station_chromium.py
git commit -s -m "feat(station-page): reference station page with on-screen keyboard and offline notice"
```

Mutants killed: a wrong action shape (the host would answer 422) -> `test_tapping_a_question_posts_a_choose_action`, `test_ok_posts_the_crew_name`, `test_start_posts_a_record_tap`; the crew field longer than the limit -> `test_the_crew_field_stops_at_the_limit`; offline state not shown to the group -> `test_an_unreachable_audio_socket_shows_offline_will_be_sent_later`; start allowed while paused -> `test_a_paused_station_shows_paused_and_disables_start`; poster not rendered -> `test_the_poster_shows_the_quote`; colour or size literal -> `test_station_css_uses_tokens_only`.

---

## Chain F — host, template, acceptance

Branch `380-quote-wall-f-host`. PR body: `Closes #380`; lists every acceptance
line of the issue with the test that proves it (S§8 table), and states the
R1 and R3 results. Depends on A, B, C, D, E, H, W, S (all merged).

Interfaces (S§4.11, S§4.12): `gateway.quote_wall_config` (`QuoteWallConfig`,
`QuoteWallConfigError`, `from_instance`, `check`, `curation_password`);
`gateway.quote_wall_fixture_engine` (`FixtureEngine`, `load_sentences`,
`fixture_engine_for`); `gateway.quote_wall_host` (`create_host_app`,
`QuoteWallHost`, `QuoteWallPlayer`, `MissingSttKey`, `main`);
`gateway.block_host_wiring.default_llm_for("quote-pick")`; template
`templates/quote-wall/`; example instance `instances/example-quote-wall/`;
generated `surfaces/contract/quote-wall.openapi.json`.

### Task F0: rebase and verify

- [ ] **Step 1:** `git fetch origin` then `git rebase origin/main`.
- [ ] **Step 2:** Verify every sibling interface the host composes, by importing it: `python3 -c "from blocks.quote_pick import QuotePickBlock; from blocks.quote_station import QuoteStationBlock; from blocks.release import ITEM_INTENT_ID; from shared.results_store import ResultsStore, iso_utc; from shared.retention import retention_loop; from shared.speaking_quota import SpeakingQuota, budget_from_hours; from surfaces.quote_wall.feed import create_feed_app, create_feed_router; from surfaces.quote_wall.curation import create_curation_router; from surfaces.quote_wall.upload import MemoryUploadSink, ContributionClosed, create_upload_router; from surfaces.quote_wall.late import transcribe_late; from surfaces.quote_wall.chunks import parse_frame, seconds_of; from surfaces.contract.quote_wall import QuoteWallIntent, StationState, TICKER_MAX"` exits 0. Compare each signature with S§4; on a mismatch: `FRAGE` in the PR, no local workaround.
- [ ] **Step 3 (R3):** `ffmpeg -version` locally; in CI the runner image is `ubuntu-latest`, which ships `ffmpeg`. Open the PR as draft early and read the first CI log of `tests/test_quote_wall_e2e.py`: if it reports `ffmpeg missing`, add `- run: sudo apt-get update && sudo apt-get install -y ffmpeg` before the pytest step in `.github/workflows/tests.yml` and say so in the PR body.
- [ ] **Step 4:** Read `shared/stt.py:252-269` (the in-process engine name and its required key via `shared/stack_config.py:45-49`), `shared/session_runtime.py:186-256` (`on_output`, `dispatch`, `advance`, `act`, `tick`) and `surfaces/contract/app.py:112-227` (player protocol, lifespan). The host below relies on exactly these.

### Task F1: configuration keys and the example instance

**Files:**
- Create: `gateway/quote_wall_config.py`, `instances/example-quote-wall/instance.toml`
- Test: `tests/test_quote_wall_config.py`

**Interfaces:**
- Consumes: `shared.instance.load`, `InstanceConfig` (`tables`, `secret_env`, `languages`, `timezone`); `blocks.quote_station.flow.check_questions` (gateway may import blocks, as `gateway/block_host_wiring.py:30` does).
- Produces: `QuoteWallConfig(instance, delete_after, quota_hours, feed_cors_origins, api_cors_origins, late_pace, wall_posters_max, curation_password_env)` with `.language` and `.today()`; `from_instance(instance) -> QuoteWallConfig` (raises `QuoteWallConfigError` listing every error); `check(path) -> list[str]`; `curation_password(cfg, environ=os.environ) -> str | None`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_quote_wall_config.py
# CoThinker — tests for gateway/quote_wall_config.py (issue #380)
"""python3 -m pytest -q tests/test_quote_wall_config.py"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from gateway.quote_wall_config import QuoteWallConfigError, check, curation_password, from_instance
from shared.instance import load

EXAMPLE = Path(__file__).resolve().parents[1] / "instances" / "example-quote-wall"
HEAD = """[instance]
name = "example-qw"
timezone = "UTC"
languages = ["en"]
app_format = "example-app/1"
poster_format = "example-poster/1"
"""
GOOD = """
[secrets]
curation_password = "EXAMPLE_CURATION_PASSWORD"  # pragma: allowlist secret

[quote_wall]
delete_after = 2030-06-30
quota_hours = 20.0
feed_cors_origins = ["https://www.example.org"]
"""


def write(tmp_path, body=GOOD):
    (tmp_path / "instance.toml").write_text(HEAD + body, encoding="utf-8")
    return tmp_path


def test_a_complete_section_parses(tmp_path):
    cfg = from_instance(load(write(tmp_path)))
    assert (cfg.delete_after, cfg.quota_hours, cfg.feed_cors_origins, cfg.late_pace, cfg.wall_posters_max) == (
        date(2030, 6, 30), 20.0, ("https://www.example.org",), 1.0, 50)


def test_a_missing_section_is_an_error(tmp_path):
    with pytest.raises(QuoteWallConfigError, match=r"\[quote_wall\] section missing"):
        from_instance(load(write(tmp_path, '\n[secrets]\ncuration_password = "EXAMPLE_PW"\n')))  # pragma: allowlist secret


def test_delete_after_must_be_a_date(tmp_path):
    assert check(write(tmp_path, GOOD.replace("2030-06-30", '"2030-06-30"'))) == [
        "[quote_wall] delete_after must be a TOML date (YYYY-MM-DD)"]


def test_quota_hours_must_be_positive(tmp_path):
    assert check(write(tmp_path, GOOD.replace("20.0", "0"))) == ["[quote_wall] quota_hours must be a number > 0"]


def test_an_origin_with_a_path_is_refused(tmp_path):
    errs = check(write(tmp_path, GOOD.replace('"https://www.example.org"', '"https://www.example.org/feed"')))
    assert len(errs) == 1 and errs[0].startswith("[quote_wall] feed_cors_origins")


def test_api_origins_default_to_none(tmp_path):
    assert from_instance(load(write(tmp_path))).api_cors_origins == ()


def test_api_origins_are_read(tmp_path):
    cfg = from_instance(load(write(tmp_path, GOOD + 'api_cors_origins = ["https://pages.example.net"]\n')))
    assert cfg.api_cors_origins == ("https://pages.example.net",)


def test_an_api_origin_with_a_path_is_refused(tmp_path):
    errs = check(write(tmp_path, GOOD + 'api_cors_origins = ["https://pages.example.net/x"]\n'))
    assert len(errs) == 1 and errs[0].startswith("[quote_wall] api_cors_origins")


def test_wall_posters_max_is_capped_at_fifty(tmp_path):
    errs = check(write(tmp_path, GOOD + "wall_posters_max = 51\n"))
    assert errs == ["[quote_wall] wall_posters_max must be an integer 1..50"]


def test_the_curation_password_must_be_named(tmp_path):
    errs = check(write(tmp_path, GOOD.replace('curation_password = "EXAMPLE_CURATION_PASSWORD"', "")))  # pragma: allowlist secret
    assert errs == ["[secrets] curation_password must name the env variable holding the staff password"]


def test_a_password_value_in_the_file_is_refused(tmp_path):
    errs = check(write(tmp_path, GOOD.replace('"EXAMPLE_CURATION_PASSWORD"', '"correct horse"')))  # pragma: allowlist secret
    assert len(errs) == 1 and "must name an env variable" in errs[0]


def test_the_password_is_read_from_the_named_variable(tmp_path):
    cfg = from_instance(load(write(tmp_path)))
    assert curation_password(cfg, {"EXAMPLE_CURATION_PASSWORD": "correct horse"}) == "correct horse"  # pragma: allowlist secret


def test_an_unset_password_variable_is_no_password(tmp_path):
    cfg = from_instance(load(write(tmp_path)))
    assert curation_password(cfg, {"EXAMPLE_CURATION_PASSWORD": ""}) is None  # pragma: allowlist secret


def test_instance_questions_are_checked(tmp_path):
    body = GOOD + '\n[blocks.quote-station]\nquestions = [{ id = "q1", text = "A?" }, { id = "q1", text = "B?" }]\n'
    errs = check(write(tmp_path, body))
    assert len(errs) == 1 and errs[0].startswith("[blocks.quote-station] questions")


def test_check_lists_every_error_at_once(tmp_path):
    assert len(check(write(tmp_path, GOOD.replace("20.0", "0").replace("2030-06-30", '"x"')))) == 2


def test_the_example_instance_is_valid():
    assert check(EXAMPLE) == []
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_quote_wall_config.py`
Expected: `ModuleNotFoundError: No module named 'gateway.quote_wall_config'`.

- [ ] **Step 3: Implement**

```python
# gateway/quote_wall_config.py
# CoThinker — gateway/quote_wall_config.py: the quote wall's instance keys (issue #380)
"""The single place that reads the quote wall's keys (design spec S§4.12):
`[quote_wall]` and `[secrets] curation_password` of `instance.toml`, plus the
checks of the instance's `[blocks.quote-station]` / `[blocks.quote-pick]`
overrides. Values are checked all at once, so `check` names every error."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Mapping, Optional
from zoneinfo import ZoneInfo

from blocks.quote_station.flow import check_questions
from shared.instance import InstanceConfig, InstanceError, load

POSTERS_MAX = 50


class QuoteWallConfigError(Exception):
    pass


@dataclass(frozen=True)
class QuoteWallConfig:
    instance: InstanceConfig
    delete_after: date
    quota_hours: float
    feed_cors_origins: tuple[str, ...] = ()
    api_cors_origins: tuple[str, ...] = ()     # R2: pages served from another origin; empty = same-origin only
    late_pace: float = 1.0
    wall_posters_max: int = POSTERS_MAX
    curation_password_env: Optional[str] = None

    @property
    def language(self) -> str:
        return self.instance.languages[0]

    def today(self) -> date:
        """The instance-local date (`[instance] timezone`), for `delete_after`."""
        return datetime.now(ZoneInfo(self.instance.timezone)).date()


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _origin(value: object) -> bool:
    return isinstance(value, str) and value.startswith(("https://", "http://")) and value.count("/") == 2


def _errors(qw: Mapping, secrets: Mapping, blocks: Mapping) -> list[str]:
    errs = []
    due = qw.get("delete_after")
    if not isinstance(due, date) or isinstance(due, datetime):
        errs.append("[quote_wall] delete_after must be a TOML date (YYYY-MM-DD)")
    if not _number(qw.get("quota_hours")) or qw["quota_hours"] <= 0:
        errs.append("[quote_wall] quota_hours must be a number > 0")
    for key in ("feed_cors_origins", "api_cors_origins"):
        origins = qw.get(key, [])
        if not isinstance(origins, list) or not all(_origin(o) for o in origins):
            errs.append(f'[quote_wall] {key} must be a list of origins like "https://www.example.org"')
    pace = qw.get("late_pace", 1.0)
    if not _number(pace) or pace < 0:
        errs.append("[quote_wall] late_pace must be a number >= 0")
    most = qw.get("wall_posters_max", POSTERS_MAX)
    if isinstance(most, bool) or not isinstance(most, int) or not 1 <= most <= POSTERS_MAX:
        errs.append(f"[quote_wall] wall_posters_max must be an integer 1..{POSTERS_MAX}")
    if "curation_password" not in secrets:
        errs.append("[secrets] curation_password must name the env variable holding the staff password")
    station = blocks.get("quote-station", {})
    if "questions" in station:
        try:
            check_questions(station["questions"])
        except ValueError as exc:
            errs.append(f"[blocks.quote-station] questions: {exc}")
    criteria = blocks.get("quote-pick", {}).get("criteria")
    if criteria is not None and (not isinstance(criteria, list) or not criteria
                                 or not all(isinstance(c, str) and c.strip() for c in criteria)):
        errs.append("[blocks.quote-pick] criteria must be a non-empty list of non-empty strings")
    return errs


def from_instance(instance: InstanceConfig) -> QuoteWallConfig:
    tables = instance.tables
    if "quote_wall" not in tables:
        raise QuoteWallConfigError("[quote_wall] section missing")
    qw = tables["quote_wall"]
    errs = _errors(qw, instance.secret_env, tables.get("blocks", {}))
    if errs:
        raise QuoteWallConfigError("; ".join(errs))
    return QuoteWallConfig(
        instance=instance, delete_after=qw["delete_after"], quota_hours=float(qw["quota_hours"]),
        feed_cors_origins=tuple(qw.get("feed_cors_origins", [])),
        api_cors_origins=tuple(qw.get("api_cors_origins", [])), late_pace=float(qw.get("late_pace", 1.0)),
        wall_posters_max=int(qw.get("wall_posters_max", POSTERS_MAX)),
        curation_password_env=instance.secret_env["curation_password"])


def check(path: Path) -> list[str]:
    """Every error of the instance at `path`, one line each; `[]` when valid."""
    try:
        instance = load(Path(path))
    except InstanceError as exc:
        return [str(exc)]
    if "quote_wall" not in instance.tables:
        return ["[quote_wall] section missing"]
    return _errors(instance.tables["quote_wall"], instance.secret_env, instance.tables.get("blocks", {}))


def curation_password(cfg: QuoteWallConfig, environ: Mapping[str, str] = os.environ) -> Optional[str]:
    """The staff password from the variable the instance names; None (curation
    answers 503, fail closed) when the variable is unset or empty."""
    if not cfg.curation_password_env:
        return None
    return environ.get(cfg.curation_password_env) or None
```

```toml
# instances/example-quote-wall/instance.toml
# An invented example instance for the quote wall (issue #380). A real
# installation keeps its own instance.toml in its private repository.
[instance]
name = "example-quote-wall"
timezone = "UTC"
languages = ["en"]
app_format = "example-app/1"
poster_format = "example-poster/1"

[secrets]
curation_password = "EXAMPLE_CURATION_PASSWORD"  # pragma: allowlist secret

[quote_wall]
delete_after = 2030-06-30
quota_hours = 20.0
feed_cors_origins = ["https://www.example.org"]
api_cors_origins = []       # origins of pages served elsewhere; empty = same-origin only
late_pace = 1.0
wall_posters_max = 50

[blocks.quote-station]
questions = [
  { id = "q1", text = "What should this place keep?" },
  { id = "q2", text = "What would you change here first?" },
  { id = "q3", text = "Who is missing from this place?" },
]
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_quote_wall_config.py`
Expected: `16 passed`.

- [ ] **Step 5: Commit**

```bash
git add gateway/quote_wall_config.py instances/example-quote-wall/instance.toml tests/test_quote_wall_config.py
git commit -s -m "feat(quote-wall-host): instance keys of the quote wall, checked all at once"
```

Mutants killed: password value accepted in the file -> `test_a_password_value_in_the_file_is_refused`; an origin with a path (CORS never matches) -> `test_an_origin_with_a_path_is_refused`; unset variable treated as empty password (curation open) -> `test_an_unset_password_variable_is_no_password`; first error only -> `test_check_lists_every_error_at_once`; poster cap above the contract's 50 -> `test_wall_posters_max_is_capped_at_fifty`; `api_cors_origins` ignored or unchecked (R2) -> `test_api_origins_are_read`, `test_an_api_origin_with_a_path_is_refused`, `test_api_origins_default_to_none`.

### Task F2: the fixture STT engine

**Files:**
- Create: `gateway/quote_wall_fixture_engine.py`
- Test: `tests/test_quote_wall_fixture_engine.py`

**Interfaces:**
- Consumes: `shared.speechmatics.SttEvent`, `BYTES_PER_S`; the engine surface `shared/stt_inprocess.py:24-27`.
- Produces: `load_sentences(paths) -> list[str]`; `FixtureEngine(sentences, *, words_per_s=2.5)`; `fixture_engine_for(sentences, *, words_per_s=2.5) -> Callable[[speakers], FixtureEngine]` for the engine seam of `open_stt` (its existing keyword argument, `shared/stt.py:263`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_quote_wall_fixture_engine.py
# CoThinker — tests for gateway/quote_wall_fixture_engine.py (issue #380)
"""python3 -m pytest -q tests/test_quote_wall_fixture_engine.py"""
from __future__ import annotations

import asyncio

import pytest

from gateway.quote_wall_fixture_engine import FixtureEngine, fixture_engine_for, load_sentences
from shared.stt import SttConfig, open_stt
from surfaces.quote_wall.late import transcribe_late

FIVE = "One two three four five."
SECOND = "Six seven eight nine ten."
ONE_S = bytes(32000)


def finals_after(seconds, sentences=(FIVE, SECOND)):
    async def run():
        engine = FixtureEngine(list(sentences), words_per_s=2.5)
        await engine.start()
        for _ in range(seconds):
            await engine.send_pcm(ONE_S)
        await engine.close()
        return [ev.text async for ev in engine.events() if ev.kind == "final"]
    return asyncio.run(run())


def test_no_sentence_before_its_words_were_spoken():
    assert finals_after(1) == []


def test_a_sentence_arrives_once_its_audio_is_in():
    assert finals_after(2) == [FIVE]


def test_sentences_come_in_order():
    assert finals_after(4) == [FIVE, SECOND]


def test_reference_lines_become_sentences(tmp_path):
    (tmp_path / "a.ref.txt").write_text(f"{FIVE}\n\n{SECOND}\n", encoding="utf-8")
    assert load_sentences([tmp_path / "a.ref.txt"]) == [FIVE, SECOND]


def test_an_empty_reference_is_an_error(tmp_path):
    (tmp_path / "a.ref.txt").write_text("\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_sentences([tmp_path / "a.ref.txt"])


def test_the_engine_works_through_the_real_seam():
    session = lambda: open_stt(SttConfig(transport="inprocess", url="", language="en"),  # noqa: E731
                               engine_factory=fixture_engine_for([FIVE, SECOND]))
    assert transcribe_late([ONE_S] * 4, session, pace=0) == [FIVE, SECOND]
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_quote_wall_fixture_engine.py`
Expected: `ModuleNotFoundError: No module named 'gateway.quote_wall_fixture_engine'`.

- [ ] **Step 3: Implement**

```python
# gateway/quote_wall_fixture_engine.py
# CoThinker — gateway/quote_wall_fixture_engine.py: a scripted STT engine for fixture mode (issue #380)
"""A stand-in engine with the surface `shared/stt_inprocess.py` expects
(`async start/send_pcm/close`, async `events()`). It "hears" the sentences of
reference texts in proportion to the audio it receives (`words_per_s`), so a
page author or a test gets realistic finals with no key and no network
(design spec Q26). Chosen only by the host flag `--fixture-engine`, never as
a fallback (ADR 0028); the host says so loudly at start (S§9 R4)."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Callable, Sequence

from shared.speechmatics import BYTES_PER_S, SttEvent


def load_sentences(paths: Sequence[Path]) -> list[str]:
    """One sentence per non-empty line, files in the given order."""
    out: list[str] = []
    for path in paths:
        out += [line.strip() for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    if not out:
        raise ValueError("fixture engine: the reference texts hold no sentence")
    return out


class FixtureEngine:
    def __init__(self, sentences: Sequence[str], *, words_per_s: float = 2.5) -> None:
        self._sentences, self._wps = list(sentences), float(words_per_s)
        self._audio_s = 0.0
        self._next = 0
        self._words = 0
        self._q: asyncio.Queue = asyncio.Queue()

    async def start(self) -> None:
        self._q = asyncio.Queue()

    async def send_pcm(self, chunk: bytes) -> None:
        self._audio_s += len(chunk) / BYTES_PER_S
        while self._next < len(self._sentences):
            text = self._sentences[self._next]
            n = len(text.split())
            if (self._words + n) / self._wps > self._audio_s:
                return
            start = self._words / self._wps
            self._words += n
            self._next += 1
            end = self._words / self._wps
            await self._q.put(SttEvent(kind="final", text=text, speaker_label="S1", start_s=start, end_s=end,
                                       msg_id=f"f{self._next}"))
            await self._q.put(SttEvent(kind="eou", text="", speaker_label="S1", start_s=end, end_s=end,
                                       msg_id=f"e{self._next}"))

    async def events(self):
        while True:
            ev = await self._q.get()
            if ev is None:
                return
            yield ev

    async def close(self) -> None:
        await self._q.put(None)


def fixture_engine_for(sentences: Sequence[str], *, words_per_s: float = 2.5) -> Callable:
    """The engine seam of `shared.stt.open_stt` (a callable of `speakers`): a fresh engine per session."""
    def make(speakers):
        return FixtureEngine(sentences, words_per_s=words_per_s)
    return make
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_quote_wall_fixture_engine.py`
Expected: `6 passed`.

- [ ] **Step 5: Commit**

```bash
git add gateway/quote_wall_fixture_engine.py tests/test_quote_wall_fixture_engine.py
git commit -s -m "feat(quote-wall-host): fixture STT engine that hears reference sentences"
```

Mutants killed: text emitted ahead of the audio -> `test_no_sentence_before_its_words_were_spoken`; sentences reordered -> `test_sentences_come_in_order`; an engine surface the seam rejects -> `test_the_engine_works_through_the_real_seam`.

### Task F3: model wiring for `quote-pick`

**Files:**
- Modify: `gateway/block_host_wiring.py` (`InfomaniakLlm.__init__` and `complete`: a `schema_name` parameter; `default_llm_for`: a `quote-pick` branch; one constant)
- Test: `tests/test_quote_wall_llm_wiring.py`

**Interfaces:**
- Consumes: `blocks.quote_pick.reply.REPLY_SCHEMA` (A); `gateway.infomaniak_chat.api_key`.
- Produces: `default_llm_for("quote-pick")` -> `InfomaniakLlm(model=$COTHINKER_QUOTE_PICK_MODEL or CONDENSE_MODEL, schema=REPLY_SCHEMA, schema_name="quote_pick")` when `INFOMANIAK_API_KEY` is set, else `None`; `QUOTE_PICK_MODEL_ENV = "COTHINKER_QUOTE_PICK_MODEL"`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_quote_wall_llm_wiring.py
# CoThinker — the quote-pick block's model wiring (issue #380)
"""python3 -m pytest -q tests/test_quote_wall_llm_wiring.py"""
from __future__ import annotations

from types import SimpleNamespace

from blocks.quote_pick.reply import REPLY_SCHEMA
from gateway.block_host_wiring import CONDENSE_MODEL, InfomaniakLlm, default_llm_for


class FakeClient:
    def __init__(self):
        self.calls = []

    def chat(self, model, system, user, schema, *, schema_name, max_tokens, request_timeout_s):
        self.calls.append({"model": model, "schema": schema, "schema_name": schema_name})
        return SimpleNamespace(text='{"candidates": []}')


def test_without_a_key_quote_pick_gets_no_model(monkeypatch):
    monkeypatch.delenv("INFOMANIAK_API_KEY", raising=False)
    assert default_llm_for("quote-pick") is None


def test_with_a_key_quote_pick_gets_its_own_reply_shape(monkeypatch):
    monkeypatch.setenv("INFOMANIAK_API_KEY", "test-key")
    llm = default_llm_for("quote-pick")
    assert (llm._schema, llm._schema_name) == (REPLY_SCHEMA, "quote_pick")


def test_the_model_comes_from_the_deployment_variable(monkeypatch):
    monkeypatch.setenv("INFOMANIAK_API_KEY", "test-key")
    monkeypatch.setenv("COTHINKER_QUOTE_PICK_MODEL", "example/model-1")
    assert default_llm_for("quote-pick")._model == "example/model-1"


def test_without_the_variable_the_default_model_is_used(monkeypatch):
    monkeypatch.setenv("INFOMANIAK_API_KEY", "test-key")
    monkeypatch.delenv("COTHINKER_QUOTE_PICK_MODEL", raising=False)
    assert default_llm_for("quote-pick")._model == CONDENSE_MODEL


def test_the_schema_name_reaches_the_client():
    client = FakeClient()
    InfomaniakLlm(client, schema=REPLY_SCHEMA, schema_name="quote_pick").complete("s", "u")
    assert client.calls[0]["schema_name"] == "quote_pick"


def test_condense_keeps_its_schema_name():
    client = FakeClient()
    InfomaniakLlm(client).complete("s", "u")
    assert client.calls[0]["schema_name"] == "condense"
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_quote_wall_llm_wiring.py`
Expected: failures: `default_llm_for("quote-pick")` is `None` with a key; `TypeError: ... unexpected keyword argument 'schema_name'`.

- [ ] **Step 3: Implement**

```python
# gateway/block_host_wiring.py  (insert after: CONDENSE_MODEL = "google/gemma-4-31B-it")
# The quote-pick block's model (issue #380): a deployment variable, so an
# instance chooses its EU/adequacy model without code; default as condense.
QUOTE_PICK_MODEL_ENV = "COTHINKER_QUOTE_PICK_MODEL"
```

```python
# gateway/block_host_wiring.py  (replace: the whole class InfomaniakLlm and def default_llm_for)
class InfomaniakLlm:
    """`shared.llm.LlmPort` over the EU text client (`gateway/infomaniak_chat.py`).

    Model, reply schema and schema name default to the condense block's.
    Raises `ChatError` on failure; the client already rejects an empty reply.
    """

    def __init__(self, client=None, *, model: Optional[str] = None,
                 schema: Optional[dict] = None, schema_name: str = "condense") -> None:
        self._client = client if client is not None else InfomaniakClient()
        self._model = model if model is not None else CONDENSE_MODEL
        self._schema = schema if schema is not None else _CONDENSE_SCHEMA
        self._schema_name = schema_name

    def complete(self, system: str, user: str, *, timeout_s: float = 60) -> str:
        reply = self._client.chat(self._model, system, user, self._schema,
                                  schema_name=self._schema_name, max_tokens=2048,
                                  request_timeout_s=timeout_s)
        if not reply.text.strip():
            raise ChatError("answer carries no content", kind="format")
        return reply.text


def default_llm_for(block_id: str) -> Optional[object]:
    """The LLM the host hands a block, only when an Infomaniak key is
    configured: condense, and quote-pick (issue #380) with its own reply
    shape and the model named by `COTHINKER_QUOTE_PICK_MODEL`."""
    if not api_key():
        return None
    if block_id == "condense":
        return InfomaniakLlm()
    if block_id == "quote-pick":
        from blocks.quote_pick.reply import REPLY_SCHEMA
        return InfomaniakLlm(model=os.environ.get(QUOTE_PICK_MODEL_ENV) or CONDENSE_MODEL,
                             schema=REPLY_SCHEMA, schema_name="quote_pick")
    return None
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_quote_wall_llm_wiring.py tests -k "block_host or condense"`
Expected: no `failed` (`6 passed` in the new file; the existing condense wiring tests unchanged).

- [ ] **Step 5: Commit**

```bash
git add gateway/block_host_wiring.py tests/test_quote_wall_llm_wiring.py
git commit -s -m "feat(quote-wall-host): EU text model for quote-pick, model from a deployment variable"
```

Mutants killed: quote-pick sent with the condense schema (the endpoint rejects the reply) -> `test_with_a_key_quote_pick_gets_its_own_reply_shape`; model hard-coded -> `test_the_model_comes_from_the_deployment_variable`; a model without a key -> `test_without_a_key_quote_pick_gets_no_model`; condense broken -> `test_condense_keeps_its_schema_name`.

### Task F4: the template `quote-wall`

**Files:**
- Create: `templates/quote-wall/template.toml`, `templates/quote-wall/README.md`
- Modify: `templates/README.md` (one row), `tests/test_components_have_tests.py` (one `ALLOWLIST` entry)
- Test: `tests/test_quote_wall_template.py`

**Interfaces:**
- Consumes: blocks `quote-station` (H), `quote-pick` (A), `release` items mode (C); `shared.session_runtime`.
- Produces: template name `quote-wall` (`gateway.block_host_wiring.template_path_for("quote-wall")`), phases `choose, name, speak, poster, done`, every block active in every phase.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_quote_wall_template.py
# CoThinker — level 3: the quote-wall template runs (issue #380)
"""python3 -m pytest -q tests/test_quote_wall_template.py

Templates hold no Python (tests/test_import_boundaries.py), so the
template's own run lives here."""
from __future__ import annotations

from pathlib import Path

from shared.results_store import ResultsStore
from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.surface import UserAction
from shared.templates import load_template

TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "templates" / "quote-wall"
LAKE = "We met here every summer as children. The lake should stay open for everyone."


class Instance:
    def __init__(self, blocks):
        self._blocks = blocks

    def block_config(self, block_id):
        return self._blocks.get(block_id, {})


def run(tmp_path, instance=None):
    intents, outputs = [], []
    runtime = SessionRuntime(RuntimeConfig(
        template=load_template(TEMPLATE_DIR / "template.toml"), session_dir=tmp_path / "station",
        instance=instance, language="en", sink=intents.append, clock=lambda: 1765280000.0, log=lambda m: None,
        block_configs={"release": {"store": str(tmp_path / "results.sqlite3")}}))
    runtime.on_output(outputs.append)
    runtime.start()
    return runtime, intents, outputs


def act(runtime, intent_id, kind, payload):
    runtime.act(UserAction(intent_id=intent_id, kind=kind, person="station", payload=payload, at=1765280000.0))


def test_the_template_has_the_five_station_phases():
    template = load_template(TEMPLATE_DIR / "template.toml")
    assert [p.id for p in template.phases] == ["choose", "name", "speak", "poster", "done"]


def test_every_block_is_active_in_every_phase():
    template = load_template(TEMPLATE_DIR / "template.toml")
    assert all(set(p.blocks) == {"quote-station", "quote-pick", "release"} for p in template.phases)


def test_every_block_of_the_template_has_a_package(tmp_path):
    runtime, _, _ = run(tmp_path)
    assert runtime.missing_blocks == ()


def test_the_default_criteria_are_not_empty():
    template = load_template(TEMPLATE_DIR / "template.toml")
    (pick,) = [b for b in template.blocks if b.id == "quote-pick"]
    assert len(pick.config["criteria"]) >= 1


def test_a_station_run_publishes_the_picked_quote(tmp_path):
    runtime, _, outputs = run(tmp_path)
    act(runtime, "station:question", "choose", {"option": "q1"})
    act(runtime, "station:crew", "edit", {"text": "Blue Herons"})
    act(runtime, "station:record", "tap", {"op": "start"})
    (start,) = [o["recording"] for o in outputs if "recording" in o]
    runtime.dispatch("block_output", {"from": "quote-wall-host", "contribution_ready": {
        "contribution_id": start["contribution_id"], "question_id": "q1", "question": start["question"],
        "crew": "Blue Herons", "language": "en", "transcript": LAKE, "late": False}})
    item = ResultsStore(tmp_path / "results.sqlite3").get(f"quote-{start['contribution_id']}")
    assert (item["active"], item["payload"]["quote"]) == (True, LAKE)


def test_an_instance_overrides_the_questions(tmp_path):
    _, intents, _ = run(tmp_path, Instance({"quote-station": {"questions": [{"id": "x1", "text": "Why?"}]}}))
    (state,) = [i for i in intents if i.id == "station:state"][-1:]
    assert [q["id"] for q in state.payload["questions"]] == ["x1"]


def test_the_template_holds_no_python():
    assert list(TEMPLATE_DIR.rglob("*.py")) == []
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_quote_wall_template.py`
Expected: `TemplateError` / `FileNotFoundError` for `templates/quote-wall/template.toml`.

- [ ] **Step 3: Implement**

```toml
# templates/quote-wall/template.toml
# CoThinker — Quote wall: speak, pick a verbatim quote, show it (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
#
# Template format: blocks + phases + rules, no code (ADR 0009). One group at
# a time: choose a question, type a crew name, speak, see the poster. The
# host (gateway/quote_wall_host.py) injects the release block's `store`;
# an instance overrides `questions` and `criteria` in [blocks.<id>].
[template]
name = "quote-wall"
api_version = 1
surfaces = ["station", "room-display"]
optional_surfaces = []
rules = ["grounding", "add-dont-restructure"]

[[blocks]]
id = "quote-station"
questions = [
  { id = "q1", text = "What should this place keep?" },
  { id = "q2", text = "What would you change here first?" },
  { id = "q3", text = "Who is missing from this place?" },
]
crew_max_chars = 24
speak_s = 180
poster_s = 20
done_s = 8

[[blocks]]
id = "quote-pick"
criteria = [
  "The sentences answer the chosen question.",
  "They can be understood without the rest of the recording.",
  "They are concrete: a place, a thing, an experience or a wish.",
]

[[blocks]]
id = "release"
mode = "items"
publish_from = "quote-pick"

[[phases]]
id = "choose"
titles = { en = "Choose a question" }
blocks = ["quote-station", "quote-pick", "release"]
surfaces = ["station", "room-display"]

[[phases]]
id = "name"
titles = { en = "Crew name" }
blocks = ["quote-station", "quote-pick", "release"]
surfaces = ["station", "room-display"]

[[phases]]
id = "speak"
titles = { en = "Speak" }
blocks = ["quote-station", "quote-pick", "release"]
surfaces = ["station", "room-display"]

[[phases]]
id = "poster"
titles = { en = "Poster" }
blocks = ["quote-station", "quote-pick", "release"]
surfaces = ["station", "room-display"]

[[phases]]
id = "done"
titles = { en = "Done" }
blocks = ["quote-station", "quote-pick", "release"]
surfaces = ["station", "room-display"]
```

```markdown
# templates/quote-wall/README.md
# quote-wall

## What it does

A kiosk station: a group picks one of three questions, types a crew name, speaks for up to three minutes, and one verbatim quote of their own words goes on the wall and into the public feed at once (post-moderation; staff can deactivate it). Blocks: `quote-station` (the flow), `quote-pick` (the quote), `release` in items mode (publishing).

## API / entry points

`template.toml`. Run by `python3 -m gateway.quote_wall_host serve --instance DIR --data-dir DIR`; the instance sets `[quote_wall]`, `[secrets] curation_password` and may override `[blocks.quote-station] questions` and `[blocks.quote-pick] criteria` (see `instances/example-quote-wall/instance.toml`).

## Governing ADR

[0009](../../docs/adr/0009-methods-are-templates.md) (methods are templates), ADR 0034 (proposed: published items, post-moderation)

## Run its tests

```bash
python3 -m pytest -q tests/test_quote_wall_template.py
```

## Start here

`templates/quote-wall/template.toml`
```

`templates/README.md`: add one row to its template table, in the table's own column format, naming `quote-wall`, "kiosk station: question, crew name, speak, verbatim quote on wall and feed (issue #380)", and `tests/test_quote_wall_template.py`.

```python
# tests/test_components_have_tests.py  (insert after: the "blocks/research" entry of ALLOWLIST)
    "templates/quote-wall",  # issue #380 -- TOML only, and no *.py may live under
                            # templates/; its tests live at the repo-level
                            # tests/test_quote_wall_template.py, same pattern
                            # as templates/meet-dev above.
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_quote_wall_template.py tests/test_components_have_tests.py tests/test_import_boundaries.py`
Expected: no `failed` (`7 passed` in the template file).

- [ ] **Step 5: Commit**

```bash
git add templates/quote-wall templates/README.md tests/test_components_have_tests.py tests/test_quote_wall_template.py
git commit -s -m "feat(quote-wall-template): station phases with quote-station, quote-pick and release items"
```

Mutants killed: a block not active in a phase (the station freezes there) -> `test_every_block_is_active_in_every_phase`; release left in tables mode (nothing published) -> `test_a_station_run_publishes_the_picked_quote`; instance override ignored -> `test_an_instance_overrides_the_questions`.

### Task F5: the host

**Files:**
- Create: `gateway/quote_wall_host.py`, `tests/quote_wall_harness.py` (shared test helpers, not a test file)
- Test: `tests/test_quote_wall_host.py`, `tests/test_quote_wall_quota.py`, `tests/test_quote_wall_retention.py`, `tests/test_quote_wall_cors.py` (R2)

**Interfaces:**
- Consumes: everything F0 Step 2 imports; F1-F4.
- Produces: `create_host_app(cfg, *, data_dir, stt_engine, llm_for=default_llm_for, clock=time.time, today=None) -> FastAPI` (`stt_engine` is passed to `open_stt`'s engine seam; raises `MissingSttKey` when `stt_engine` is None and the in-process engine's key variable is unset); `app.state.host` is the `QuoteWallHost`; CLI `main(argv) -> int` (`serve` exit 2 without key and without `--fixture-engine`; `check` exit 0/1); routes of S§4.11.

Mechanisms (each named in S and tested below):
- **Wall push (Q16, D5):** every `station:state` and `release:item:*` intent the runtime emits calls `push()`, which rebuilds `QuoteWallSnapshot` from the store and the station state, sets the contract player's snapshot and publishes a full `QuoteWallIntent` on `/events`, inside the same request that caused it. Curation therefore removes a poster from `/snapshot`, `/events` and the feed before its HTTP answer returns.
- **One lock for block calls:** `runtime.act`, `runtime.tick` and host dispatches run under one `RLock`, because `SessionRuntime.dispatch` takes no lock (`shared/session_runtime.py:20-24`). Calls that may wait on it from the event loop go through `asyncio.to_thread`, so a slow model call never stalls the WebSocket acks or SSE.
- **Contribution lifecycle (Q19-Q21):** `recording start` output -> `sink.open(cid)` + live STT session + reader thread (finals -> ticker); WebSocket frames -> `sink.live` (quota) -> `send_pcm`; `complete` -> `contribution_closed` to the station, then a worker thread: flush + close the live session, `transcribe_late` over the uploaded chunks, store the contribution, dispatch `contribution_ready`.
- **Quota (Q22, D8):** every new chunk (live or uploaded) adds its seconds; a state change dispatches `quota` to the station; the 80 % callback writes trace `quota_warning` (`duration_s` used, `count` budget) once and publishes a `StatusIntent` (`id="quota:warning"`, severity `warning`) on `/events`; `station:record start` at 100 % is `409 paused`.
- **Pages on another origin (R2, review round 1):** `api_cors_origins` drives one path-scoped `CORSMiddleware` over `/snapshot`, `/events`, `/station/*`, `/curation/api/*` (never `*`, no credentials); the `/feed` sub-app keeps `feed_cors_origins`; the audio WebSocket closes `1008` for an `Origin` that is neither absent, the host's own, nor listed. Empty list: no middleware, same-origin only.
- **Retention (Q23):** `retention_loop` in the lifespan; on purge the host closes for good: an empty store schema again (feed and curation answer empty lists), station `paused`/`closed`, every action/upload/frame refused.

- [ ] **Step 1: Write the shared test helpers and the failing tests**

```python
# tests/quote_wall_harness.py
# CoThinker — shared helpers for the quote-wall host tests (issue #380); not a test file
from __future__ import annotations

import struct
import time
from dataclasses import replace
from datetime import date
from pathlib import Path

from gateway.quote_wall_config import from_instance
from gateway.quote_wall_fixture_engine import fixture_engine_for
from gateway.quote_wall_host import create_host_app
from shared.instance import load

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "instances" / "example-quote-wall"
PASSWORD = "correct horse"  # pragma: allowlist secret
AUTH = {"Authorization": f"Bearer {PASSWORD}"}
OCTET = {"Content-Type": "application/octet-stream"}
FIVE = "One two three four five."
ONE_S = bytes(32000)
BEFORE = date(2030, 6, 29)
DAY = date(2030, 6, 30)


def make_app(tmp_path, monkeypatch, *, password=PASSWORD, quota_hours=None, today=BEFORE, late_pace=0.0,
             sentences=(FIVE,) * 40, data_dir=None, api_origins=()):
    cfg = from_instance(load(EXAMPLE))
    cfg = replace(cfg, late_pace=late_pace, quota_hours=quota_hours or cfg.quota_hours,
                  api_cors_origins=tuple(api_origins))
    if password is None:
        monkeypatch.delenv(cfg.curation_password_env, raising=False)
    else:
        monkeypatch.setenv(cfg.curation_password_env, password)
    return create_host_app(cfg, data_dir=data_dir or tmp_path / "data",
                           stt_engine=fixture_engine_for(list(sentences)), llm_for=lambda block_id: None,
                           today=lambda: today)


def frame(seq: int, pcm: bytes = ONE_S) -> bytes:
    return struct.pack(">I", seq) + pcm


def act(client, body):
    return client.post("/station/actions", json=body)


def start(client, crew="Blue Herons") -> str:
    act(client, {"kind": "choose", "intent_id": "station:question", "option": "q1"})
    act(client, {"kind": "edit", "intent_id": "station:crew", "text": crew})
    assert act(client, {"kind": "tap", "intent_id": "station:record", "target": "record",
                        "payload": {"op": "start"}}).status_code == 202
    return wall(client)["station"]["contribution_id"]


def stream(client, cid, n, first=0):
    with client.websocket_connect(f"/station/audio?contribution={cid}") as ws:
        for seq in range(first, first + n):
            ws.send_bytes(frame(seq))
            assert ws.receive_json() == {"type": "ack", "seq": seq}


def stop_and_complete(client, cid, count):
    act(client, {"kind": "tap", "intent_id": "station:record", "target": "record", "payload": {"op": "stop"}})
    return client.post(f"/station/contributions/{cid}/complete", json={"count": count})


def wall(client) -> dict:
    return client.get("/snapshot").json()["quote_wall"]


def feed_ids(client) -> list[str]:
    return [q["id"] for q in client.get("/feed/v1/quotes").json()["quotes"]]


def wait(predicate, timeout_s=15.0):
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("condition not reached in time")
```

```python
# tests/test_quote_wall_host.py
# CoThinker — tests for gateway/quote_wall_host.py (issue #380)
"""python3 -m pytest -q tests/test_quote_wall_host.py"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from gateway.quote_wall_config import from_instance
from gateway.quote_wall_host import STT_KEY_ENV, MissingSttKey, create_host_app, main
from shared.instance import load
from tests.quote_wall_harness import (AUTH, EXAMPLE, FIVE, OCTET, ONE_S, act, feed_ids, make_app, start,
                                      stop_and_complete, stream, wait, wall)


@pytest.fixture
def client(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch)) as c:
        yield c


def test_the_snapshot_carries_the_station_in_choose(client):
    assert wall(client)["station"]["phase"] == "choose"


def test_an_action_moves_the_station_and_the_template_phase(client):
    act(client, {"kind": "choose", "intent_id": "station:question", "option": "q1"})
    assert (wall(client)["station"]["phase"], client.app.state.host.runtime.phases.current().id) == ("name", "name")


def test_an_action_outside_the_station_is_422(client):
    assert act(client, {"kind": "tap", "intent_id": "phase:bar", "target": "x"}).status_code == 422


def test_a_malformed_action_is_422(client):
    assert act(client, {"kind": "choose", "intent_id": "station:question"}).status_code == 422


def test_a_live_chunk_is_acknowledged(client):
    stream(client, start(client), 1)


def test_audio_for_an_unknown_contribution_is_refused(client):
    with pytest.raises(WebSocketDisconnect) as info:
        with client.websocket_connect("/station/audio?contribution=c-0-0") as ws:
            ws.receive_text()
    assert info.value.code == 4404


def test_live_text_reaches_the_ticker(client):
    stream(client, start(client), 2)
    assert wait(lambda: [line["text"] for line in wall(client)["ticker"]]) == [FIVE]


def test_completion_publishes_a_poster_on_the_wall_and_in_the_feed(client):
    cid = start(client)
    stream(client, cid, 4)
    assert stop_and_complete(client, cid, 4).status_code == 202
    poster = wait(lambda: wall(client)["posters"])[0]
    assert (poster["id"], poster["quote"], poster["crew"], feed_ids(client)) == (
        f"quote-{cid}", FIVE, "Blue Herons", [f"quote-{cid}"])


def test_late_audio_is_transcribed_after_completion(client):
    cid = start(client)
    for seq in (1, 0):
        client.put(f"/station/contributions/{cid}/chunks/{seq}", content=ONE_S, headers=OCTET)
    stop_and_complete(client, cid, 2)
    assert wait(lambda: wall(client)["posters"])[0]["quote"] == FIVE


def test_deactivation_leaves_wall_and_feed_before_the_answer_returns(client):
    cid = start(client)
    stream(client, cid, 2)
    stop_and_complete(client, cid, 2)
    wait(lambda: wall(client)["posters"])
    client.post(f"/curation/api/items/quote-{cid}/active", json={"active": False}, headers=AUTH)
    assert (wall(client)["posters"], feed_ids(client)) == ([], [])


def test_curation_without_a_password_is_503(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, password=None)) as c:
        assert c.get("/curation/api/items", headers=AUTH).status_code == 503


def test_the_pages_are_served(client):
    codes = [client.get(p).status_code for p in ("/pages/station/station.html", "/pages/room/index.html",
                                                 "/pages/capture/audio-worklet.js", "/pages/capture/table.js")]
    assert codes == [200, 200, 200, 404]


def test_without_an_stt_key_the_host_is_not_built(tmp_path, monkeypatch):
    monkeypatch.delenv(STT_KEY_ENV, raising=False)
    with pytest.raises(MissingSttKey):
        create_host_app(from_instance(load(EXAMPLE)), data_dir=tmp_path, stt_engine=None)


def test_serve_without_a_key_and_without_the_fixture_flag_exits_2(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv(STT_KEY_ENV, raising=False)
    assert main(["serve", "--instance", str(EXAMPLE), "--data-dir", str(tmp_path)]) == 2
    assert STT_KEY_ENV in capsys.readouterr().err


def test_check_reports_ok_for_the_example(capsys):
    assert (main(["check", str(EXAMPLE)]), capsys.readouterr().out.strip()) == (0, "ok")
```

```python
# tests/test_quote_wall_quota.py
# CoThinker — issue #380 acceptance: a 60 s speaking budget, warned once at 80 %, refused at 100 %
"""python3 -m pytest -q tests/test_quote_wall_quota.py"""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from surfaces.contract.models import StatusIntent
from tests.quote_wall_harness import OCTET, ONE_S, act, make_app, start, stream, wait, wall

MINUTE_H = 60 / 3600


def warnings(tmp_path):
    lines = (tmp_path / "data" / "events.jsonl").read_text(encoding="utf-8").splitlines()
    return [row for row in map(json.loads, lines) if row["event"] == "quota_warning"]


def test_the_warning_is_logged_once_at_eighty_percent(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 47)
        assert not (tmp_path / "data" / "events.jsonl").exists() or warnings(tmp_path) == []
        stream(c, wall(c)["station"]["contribution_id"], 10, first=47)
    (row,) = warnings(tmp_path)
    assert (row["duration_s"], row["count"]) == (48.0, 60)


def test_the_warning_reaches_the_operator_channel(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        queue = c.app.state.host.player.subscribe()
        stream(c, start(c), 48)
        seen = []
        wait(lambda: seen.extend(iter(lambda: queue.get_nowait() if not queue.empty() else None, None))
             or any(isinstance(i, StatusIntent) and i.severity == "warning" for i in seen))


def test_a_new_recording_is_refused_at_the_budget(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 60)
        reply = act(c, {"kind": "tap", "intent_id": "station:record", "target": "record", "payload": {"op": "start"}})
        assert (reply.status_code, reply.json()) == (409, {"detail": "paused"})


def test_the_station_shows_paused_for_quota(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 60)
        station = wall(c)["station"]
        assert (station["paused"], station["paused_reason"]) == (True, "quota")


def test_a_running_recording_may_finish(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        cid = start(c)
        stream(c, cid, 60)
        stream(c, cid, 2, first=60)


def test_uploaded_late_audio_counts(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        cid = start(c)
        for seq in (0, 1):
            c.put(f"/station/contributions/{cid}/chunks/{seq}", content=ONE_S, headers=OCTET)
        assert c.app.state.host.quota.used_s == 2.0


def test_the_budget_survives_a_restart(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        stream(c, start(c), 60)
    with TestClient(make_app(tmp_path, monkeypatch, quota_hours=MINUTE_H)) as c:
        assert wall(c)["station"]["paused_reason"] == "quota"
    assert len(warnings(tmp_path)) == 1
```

```python
# tests/test_quote_wall_retention.py
# CoThinker — issue #380: delete_after purges the instance data and closes the host
"""python3 -m pytest -q tests/test_quote_wall_retention.py"""
from __future__ import annotations

from fastapi.testclient import TestClient

from shared.results_store import ResultsStore
from tests.quote_wall_harness import AUTH, BEFORE, DAY, OCTET, ONE_S, act, feed_ids, make_app, start, wait, wall


def seed(tmp_path):
    store = ResultsStore(tmp_path / "data" / "results.sqlite3")
    store.add_contribution(contribution_id="c-1", question_id="q1", crew="Blue Herons",
                           transcript="We met here every summer as children.", late=False, at_ms=1)
    store.publish({"id": "quote-c-1", "kind": "quote", "active": True, "published_at": 1, "changed_at": 1,
                   "payload": {"quote": "We met here every summer as children.", "question_id": "q1",
                               "question": "Q?", "crew": "Blue Herons"}})


def test_before_the_date_nothing_is_deleted(tmp_path, monkeypatch):
    seed(tmp_path)
    with TestClient(make_app(tmp_path, monkeypatch, today=BEFORE)) as c:
        assert feed_ids(c) == ["quote-c-1"]


def test_on_the_date_the_station_closes_and_the_feed_is_empty(tmp_path, monkeypatch):
    seed(tmp_path)
    with TestClient(make_app(tmp_path, monkeypatch, today=DAY)) as c:
        wait(lambda: wall(c)["station"]["paused_reason"] == "closed")
        assert (feed_ids(c), c.get("/curation/api/items", headers=AUTH).json()["items"]) == ([], [])


def test_no_crew_name_survives_the_purge(tmp_path, monkeypatch):
    seed(tmp_path)
    with TestClient(make_app(tmp_path, monkeypatch, today=DAY)) as c:
        wait(lambda: wall(c)["station"]["paused_reason"] == "closed")
    leftovers = [p for p in (tmp_path / "data").rglob("*") if p.is_file() and b"Blue Herons" in p.read_bytes()]
    assert leftovers == []


def test_a_closed_host_refuses_every_write(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, today=BEFORE)) as c:
        cid = start(c)
        c.app.state.host.close_for_good()
        codes = (act(c, {"kind": "tap", "intent_id": "station:next", "target": "next"}).status_code,
                 c.put(f"/station/contributions/{cid}/chunks/0", content=ONE_S, headers=OCTET).status_code,
                 c.post(f"/station/contributions/{cid}/complete", json={"count": 0}).status_code)
        assert codes == (409, 409, 409)
```

```python
# tests/test_quote_wall_cors.py
# CoThinker — issue #380, review round 1 (R2): pages on another origin
"""python3 -m pytest -q tests/test_quote_wall_cors.py

`api_cors_origins` opens the page API (`/snapshot`, `/events`, `/station/*`,
`/curation/api/*`, the audio WebSocket) to exactly the listed origins; the
feed keeps its own `feed_cors_origins` (the example lists
https://www.example.org); an empty list is same-origin only."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tests.quote_wall_harness import frame, make_app, start, stream

PAGES = "https://pages.example.net"
OTHER = "https://other.example.com"
FEED_ORIGIN = "https://www.example.org"
ALLOW = "access-control-allow-origin"


def preflight(client, path, origin, method="POST", headers="content-type"):
    return client.options(path, headers={"Origin": origin, "Access-Control-Request-Method": method,
                                         "Access-Control-Request-Headers": headers})


@pytest.fixture
def listed(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch, api_origins=(PAGES,))) as c:
        yield c


@pytest.fixture
def unlisted(tmp_path, monkeypatch):
    with TestClient(make_app(tmp_path, monkeypatch)) as c:
        yield c


def test_a_listed_origin_may_post_station_actions(listed):
    reply = preflight(listed, "/station/actions", PAGES)
    assert (reply.status_code, reply.headers.get(ALLOW)) == (200, PAGES)


def test_a_listed_origin_reads_the_snapshot(listed):
    assert listed.get("/snapshot", headers={"Origin": PAGES}).headers.get(ALLOW) == PAGES


def test_a_listed_origin_may_send_the_curation_bearer_header(listed):
    reply = preflight(listed, "/curation/api/items", PAGES, method="GET", headers="authorization")
    assert reply.status_code == 200 and "authorization" in reply.headers["access-control-allow-headers"].lower()


def test_an_unlisted_origin_gets_no_cors_header(listed):
    assert ALLOW not in preflight(listed, "/station/actions", OTHER).headers
    assert ALLOW not in listed.get("/snapshot", headers={"Origin": OTHER}).headers


def test_the_api_list_does_not_open_the_feed(listed):
    assert ALLOW not in listed.get("/feed/v1/quotes", headers={"Origin": PAGES}).headers


def test_an_empty_list_opens_nothing_but_the_feed(unlisted):
    for origin in (FEED_ORIGIN, OTHER):
        assert ALLOW not in preflight(unlisted, "/station/actions", origin).headers
        assert ALLOW not in unlisted.get("/snapshot", headers={"Origin": origin}).headers
        assert ALLOW not in unlisted.get("/station/health", headers={"Origin": origin}).headers
    assert unlisted.get("/feed/v1/quotes", headers={"Origin": FEED_ORIGIN}).headers.get(ALLOW) == FEED_ORIGIN


def test_audio_from_an_unlisted_origin_is_closed_1008(listed):
    cid = start(listed)
    with pytest.raises(WebSocketDisconnect) as info:
        with listed.websocket_connect(f"/station/audio?contribution={cid}", headers={"Origin": OTHER}) as ws:
            ws.send_bytes(frame(0))
            ws.receive_json()
    assert (info.value.code, listed.app.state.host.quota.used_s) == (1008, 0.0)


def test_audio_without_an_origin_is_accepted(unlisted):
    stream(unlisted, start(unlisted), 1)


def test_audio_from_a_listed_origin_is_accepted(listed):
    cid = start(listed)
    with listed.websocket_connect(f"/station/audio?contribution={cid}", headers={"Origin": PAGES}) as ws:
        ws.send_bytes(frame(0))
        assert ws.receive_json() == {"type": "ack", "seq": 0}


def test_audio_from_the_hosts_own_origin_is_accepted(unlisted):
    cid = start(unlisted)
    with unlisted.websocket_connect(f"/station/audio?contribution={cid}",
                                    headers={"Origin": "http://testserver"}) as ws:
        ws.send_bytes(frame(0))
        assert ws.receive_json() == {"type": "ack", "seq": 0}
```

- [ ] **Step 2: Run to see it fail**

Run: `python3 -m pytest -q tests/test_quote_wall_host.py tests/test_quote_wall_quota.py tests/test_quote_wall_retention.py tests/test_quote_wall_cors.py`
Expected: `ModuleNotFoundError: No module named 'gateway.quote_wall_host'`.

- [ ] **Step 3: Implement**

```python
# gateway/quote_wall_host.py
# CoThinker — gateway/quote_wall_host.py: the quote wall's host process (issue #380)
"""The composition root of the quote wall (design spec Q8, S§4.11).

One `SessionRuntime` over the `quote-wall` template (blocks `quote-station`,
`quote-pick`, `release` in items mode); the contract app (`/snapshot`,
`/events`) fed by `QuoteWallPlayer`; the station's actions and live audio;
the routers of the chains (upload, curation, feed); the pages under `/pages/`.
Audio lives only in memory (ChunkLedger, STT sessions); the data dir holds
`results.sqlite3`, `quota.json`, `events.jsonl` and the runtime's `station/`.

    python3 -m gateway.quote_wall_host serve --instance DIR --data-dir DIR [--fixture-engine REF.txt ...]
    python3 -m gateway.quote_wall_host check DIR
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from gateway.block_host_wiring import default_llm_for, template_path_for
from gateway.quote_wall_config import QuoteWallConfig, QuoteWallConfigError, check, curation_password, from_instance
from gateway.quote_wall_fixture_engine import fixture_engine_for, load_sentences
from shared.events import EventLog
from shared.instance import InstanceError, load as load_instance
from shared.results_store import ResultsStore, iso_utc
from shared.retention import retention_loop
from shared.session_runtime import RuntimeConfig, SessionRuntime
from shared.speaking_quota import SpeakingQuota, budget_from_hours
from shared.stack_config import STT_ENGINE_REQUIRED
from shared.stt import SttConfig, open_stt
from shared.surface import UserAction as CoreAction, ViewIntent as CoreIntent
from shared.templates import load_template
from surfaces.contract.app import create_app
from surfaces.contract.models import StageMain, StageStateSnapshot, StatusIntent, UserAction
from surfaces.contract.quote_wall import (TICKER_MAX, QuotePoster, QuoteWallIntent, QuoteWallSnapshot,
                                          StationState, TickerLine)
from surfaces.quote_wall.chunks import parse_frame, seconds_of
from surfaces.quote_wall.curation import create_curation_router
from surfaces.quote_wall.feed import create_feed_app
from surfaces.quote_wall.late import transcribe_late
from surfaces.quote_wall.upload import ContributionClosed, MemoryUploadSink, create_upload_router

HOST_ID = "quote-wall-host"
STATION = "quote-station"
REPO = Path(__file__).resolve().parents[1]
STATION_PAGES = REPO / "surfaces" / "quote_wall" / "static"
ROOM_PAGES = REPO / "surfaces" / "room_display"
CAPTURE_DIR = REPO / "surfaces" / "inscribe_workshop" / "static"
CAPTURE_FILES = ("audio-worklet.js", "pcm.js", "vad.js", "gain-calibration.js")   # M:P4, reused unchanged
STATION_ACTIONS = frozenset({("station:question", "choose"), ("station:crew", "edit"),
                             ("station:record", "tap"), ("station:next", "tap")})
STT_KEY_ENV = STT_ENGINE_REQUIRED[SttConfig(transport="inprocess", url="").engine][0]
TICK_S = 1.0
FLUSH_TIMEOUT_S = 10.0
API_PATHS = ("/snapshot", "/events")                 # R2: the API a page on another origin may call
API_PREFIXES = ("/station/", "/curation/api/")
WS_POLICY_VIOLATION = 1008

log = logging.getLogger("quote_wall_host")


class _ApiCors:
    """R2 (review round 1): Starlette's `CORSMiddleware` with exactly
    `api_cors_origins`, applied to the page API only. `/feed` keeps its own
    sub-app middleware over `feed_cors_origins`; static pages get none."""

    def __init__(self, app, origins: Sequence[str]) -> None:
        self._plain = app
        self._cors = CORSMiddleware(app, allow_origins=list(origins), allow_methods=["GET", "POST", "PUT"],
                                    allow_headers=["Content-Type", "Authorization"], allow_credentials=False)

    async def __call__(self, scope, receive, send) -> None:
        path = scope.get("path", "")
        if scope["type"] == "http" and (path in API_PATHS or path.startswith(API_PREFIXES)):
            await self._cors(scope, receive, send)
        else:
            await self._plain(scope, receive, send)


def origin_allowed(origin: Optional[str], host: Optional[str], allowed: Sequence[str]) -> bool:
    """WebSocket `Origin` rule (R2): absent (not a browser), the host's own
    origin, or listed in `api_cors_origins`."""
    if not origin:
        return True
    return origin in allowed or (host is not None and urlsplit(origin).netloc == host)


class MissingSttKey(Exception):
    """No STT key and no fixture engine: the host never falls back (ADR 0028)."""


class StationPaused(Exception):
    pass


class QuoteWallPlayer:
    """The contract app's player (`surfaces/contract/app.py:112-227`): the
    latest snapshot plus the SSE fan-out. `publish` is safe from any thread."""

    def __init__(self, snapshot: StageStateSnapshot) -> None:
        self.snapshot = snapshot
        self._subscribers: set[asyncio.Queue] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subscribers.discard(queue)

    async def run(self) -> None:
        self._loop = asyncio.get_running_loop()
        await asyncio.Event().wait()

    def publish(self, intent) -> None:
        loop = self._loop
        if loop is None:
            return
        for queue in list(self._subscribers):
            loop.call_soon_threadsafe(queue.put_nowait, intent)


class _ClosableSink(MemoryUploadSink):
    """The reference sink, refusing every write once the host has closed (Q23)."""

    def __init__(self, host: "QuoteWallHost", **kwargs) -> None:
        super().__init__(**kwargs)
        self._host = host

    def live(self, cid: str, seq: int, pcm: bytes) -> bool:
        if self._host.closed:
            raise ContributionClosed(cid)
        return super().live(cid, seq, pcm)

    def put_chunk(self, cid: str, seq: int, pcm: bytes) -> bool:
        if self._host.closed:
            raise ContributionClosed(cid)
        return super().put_chunk(cid, seq, pcm)

    def complete(self, cid: str, count: int) -> list[int]:
        if self._host.closed:
            raise ContributionClosed(cid)
        return super().complete(cid, count)


class QuoteWallHost:
    def __init__(self, cfg: QuoteWallConfig, *, data_dir: Path, stt_engine: Optional[Callable],
                 llm_for: Callable[[str], object], clock: Callable[[], float] = time.time) -> None:
        self.cfg, self.clock = cfg, clock
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.closed = False
        self._stt_engine = stt_engine
        self._stt_key = None if stt_engine is not None else os.environ.get(STT_KEY_ENV)
        self._blocks_lock = threading.RLock()
        self._lock = threading.RLock()
        self._station: Optional[dict] = None
        self._ticker: list[TickerLine] = []
        self._current: Optional[str] = None
        self._open: dict[str, dict] = {}
        self.events = EventLog(self.data_dir / "events.jsonl")
        self.store = ResultsStore(self.data_dir / "results.sqlite3")
        self.quota = SpeakingQuota(self.data_dir / "quota.json", budget_from_hours(cfg.quota_hours),
                                   on_warn=self._on_quota_warning)
        self._quota_state = self.quota.state()
        self.player = QuoteWallPlayer(self._snapshot(self._wall()))
        self.sink = _ClosableSink(self, on_chunk=self._on_chunk, on_complete=self._on_complete)
        self.runtime = SessionRuntime(RuntimeConfig(
            template=load_template(template_path_for("quote-wall")), session_dir=self.data_dir / "station",
            instance=cfg.instance, language=cfg.language, llm_for=llm_for, sink=self._on_intent,
            trace=lambda event, fields: self.events.record(event, **dict(fields)),
            clock=clock, log=log.info,
            block_configs={"release": {"store": str(self.data_dir / "results.sqlite3")}}))
        self.runtime.on_output(self._on_output)
        with self._blocks_lock:
            self.runtime.start()
        self._tell_station({"quota": self._quota_payload()})

    # -- the wall ---------------------------------------------------------------
    def _wall(self) -> QuoteWallSnapshot:
        items = [] if self.closed else self.store.items(kind="quote", active_only=True)
        posters = [QuotePoster(id=i["id"], quote=i["payload"]["quote"], crew=i["payload"].get("crew", ""),
                               question_id=i["payload"].get("question_id", ""),
                               question=i["payload"].get("question", ""), published_at=iso_utc(i["published_at"]))
                   for i in items[: self.cfg.wall_posters_max]]
        station = StationState.model_validate(self._station) if self._station else None
        return QuoteWallSnapshot(station=station, ticker=self._ticker[-TICKER_MAX:], posters=posters)

    def _snapshot(self, wall: QuoteWallSnapshot) -> StageStateSnapshot:
        now = iso_utc(int(self.clock() * 1000))
        return StageStateSnapshot(version=7, updated=now, mirror="", main=StageMain(id="quote-wall", markdown="",
                                                                                   set_at=now),
                                  parked=0, age_visible_after_s=20, follow_up_after_s=300, quote_wall=wall)

    def push(self) -> None:
        wall = self._wall()
        self.player.snapshot = self._snapshot(wall)
        self.player.publish(QuoteWallIntent(**wall.model_dump()))

    def _on_intent(self, intent: CoreIntent) -> None:
        if intent.id == "station:state":
            self._station = dict(intent.payload)
            self.push()
        elif intent.id.startswith("release:item:"):
            self.push()

    # -- blocks -------------------------------------------------------------------
    def _tell_station(self, payload: Mapping) -> None:
        with self._blocks_lock:
            self.runtime.dispatch("block_output", {"from": HOST_ID, **payload})

    def _on_output(self, payload: Mapping) -> None:
        if payload.get("from") != STATION:
            return
        if "advance" in payload:
            self.runtime.advance(str(payload["advance"]), STATION)
        recording = payload.get("recording")
        if isinstance(recording, Mapping) and recording.get("op") == "start":
            self._open_contribution(dict(recording))

    def act(self, action) -> None:
        if (action.intent_id, action.kind) not in STATION_ACTIONS:
            raise ValueError(f"not a station action: {action.intent_id} {action.kind}")
        if self.closed:
            raise StationPaused()
        if action.kind == "choose":
            payload = {"option": action.option}
        elif action.kind == "edit":
            payload = {"text": action.text}
        else:
            payload = dict(action.payload or {})
        if action.intent_id == "station:record" and payload.get("op") == "start" and not self.quota.may_start():
            raise StationPaused()
        with self._blocks_lock:
            self.runtime.act(CoreAction(intent_id=action.intent_id, kind=action.kind, person="station",
                                        payload=payload, at=self.clock()))

    def curate(self, item_id: str, active: bool) -> Optional[dict]:
        if self.closed or self.store.get(item_id) is None:
            return None
        with self._blocks_lock:
            self.runtime.act(CoreAction(intent_id="release:item", kind="accept" if active else "reject",
                                        person="curation", payload={"item": item_id}, at=self.clock()))
        return self.store.get(item_id)

    def tick(self) -> None:
        if not self.closed:
            with self._blocks_lock:
                self.runtime.tick()

    # -- audio ----------------------------------------------------------------------
    def _open_session(self):
        return open_stt(SttConfig(transport="inprocess", url="", language=self.cfg.language,
                                  api_key=self._stt_key), engine_factory=self._stt_engine)   # open_stt's existing keyword

    def _open_contribution(self, meta: dict) -> None:
        cid = meta["contribution_id"]
        with self._lock:
            self.sink.open(cid)
            self._current, self._ticker = cid, []
            entry = {"meta": meta, "finals": [], "session": None, "reader": None}
            self._open[cid] = entry
        try:
            session = self._open_session()
        except Exception as exc:  # noqa: BLE001 -- no live text, the late path still works
            log.error("quote wall: live STT session failed to open: %s", type(exc).__name__)
            self.events.record("stt_open_failed", kind=type(exc).__name__[:32])
            return
        entry["session"] = session
        entry["reader"] = threading.Thread(target=self._read_finals, args=(cid, session), daemon=True,
                                           name=f"stt-{cid}")
        entry["reader"].start()

    def _read_finals(self, cid: str, session) -> None:
        for ev in session.events():
            text = (ev.text or "").strip()
            if ev.type != "final" or not text:
                continue
            with self._lock:
                entry = self._open.get(cid)
                if entry is not None:
                    entry["finals"].append(text)
                if self._current == cid:
                    line = TickerLine(text=text, at=iso_utc(int(self.clock() * 1000)))
                    self._ticker = (self._ticker + [line])[-TICKER_MAX:]
            self.push()

    def live_chunk(self, cid: str, seq: int, pcm: bytes) -> None:
        if self.sink.live(cid, seq, pcm):
            entry = self._open.get(cid)
            if entry is not None and entry["session"] is not None:
                entry["session"].send_pcm(pcm)

    def _quota_payload(self) -> dict:
        return {"state": self.quota.state(), "used_s": self.quota.used_s, "budget_s": self.quota.budget_s}

    def _on_chunk(self, cid: str, seq: int, pcm: bytes) -> None:
        state = self.quota.add(seconds_of(pcm))
        if state != self._quota_state:
            self._quota_state = state
            self._tell_station({"quota": self._quota_payload()})

    def _on_quota_warning(self, used_s: float, budget_s: float) -> None:
        self.events.record("quota_warning", duration_s=round(used_s, 1), count=int(budget_s))
        self.player.publish(StatusIntent(id="quota:warning", severity="warning",
                                         text=f"Speaking time: {round(100 * used_s / budget_s)} % of the budget used."))

    def _on_complete(self, cid: str, count: int, late: list[bytes]) -> None:
        self._tell_station({"contribution_closed": {"contribution_id": cid}})
        threading.Thread(target=self._finish, args=(cid, late), daemon=True, name=f"finish-{cid}").start()

    def _finish(self, cid: str, late: list[bytes]) -> None:
        with self._lock:
            entry = self._open.pop(cid, None)
        if entry is None:
            return
        flushed: list[str] = []
        session = entry["session"]
        if session is not None:
            try:
                flushed = [ev.text.strip() for ev in session.flush(FLUSH_TIMEOUT_S)
                           if ev.type == "final" and (ev.text or "").strip()]
            finally:
                session.close()
                entry["reader"].join(5.0)
        late_texts: list[str] = []
        if late:
            try:
                late_texts = transcribe_late(late, self._open_session, pace=self.cfg.late_pace)
            except Exception as exc:  # noqa: BLE001 -- keep the live text, never the audio
                log.error("quote wall: late transcription failed: %s", type(exc).__name__)
                self.events.record("late_stt_failed", kind=type(exc).__name__[:32])
        if self.closed:
            return
        meta = entry["meta"]
        transcript = " ".join(entry["finals"] + flushed + late_texts)
        self.store.add_contribution(contribution_id=cid, question_id=meta["question_id"], crew=meta["crew"],
                                    transcript=transcript, late=bool(late), at_ms=int(self.clock() * 1000))
        self._tell_station({"contribution_ready": {
            "contribution_id": cid, "question_id": meta["question_id"], "question": meta["question"],
            "crew": meta["crew"], "language": self.cfg.language, "transcript": transcript, "late": bool(late)}})

    # -- retention and shutdown -------------------------------------------------------
    def close_for_good(self) -> None:
        """After the retention purge (Q23): nothing is accepted any more; the
        store is an empty schema again, so feed and curation answer empty lists."""
        self.closed = True
        ResultsStore(self.data_dir / "results.sqlite3")
        # The purge removed `station/`; `StateStore` creates its directory only
        # once (shared/modules.py:66-68), so the blocks' state dirs come back
        # empty before the `closed` dispatch writes the station's state.
        for ref in self.runtime.cfg.template.blocks:
            (self.data_dir / "station" / ".blocks" / ref.id).mkdir(parents=True, exist_ok=True)
        with self._lock:
            entries, self._open, self._ticker, self._current = list(self._open.values()), {}, [], None
        for entry in entries:
            if entry["session"] is not None:
                entry["session"].close()
        self._tell_station({"closed": {"reason": "closed"}})
        self.push()

    def stop(self) -> None:
        with self._lock:
            entries = list(self._open.values())
        for entry in entries:
            if entry["session"] is not None:
                entry["session"].close()
        self.runtime.stop()


def _file_route(path: Path) -> Callable[[], FileResponse]:
    def serve() -> FileResponse:
        return FileResponse(path, media_type="text/javascript")
    return serve


def create_host_app(cfg: QuoteWallConfig, *, data_dir: Path, stt_engine: Optional[Callable],
                    llm_for: Callable[[str], object] = default_llm_for, clock: Callable[[], float] = time.time,
                    today: Optional[Callable[[], date]] = None) -> FastAPI:
    if stt_engine is None and not os.environ.get(STT_KEY_ENV):
        raise MissingSttKey(STT_KEY_ENV)
    host = QuoteWallHost(cfg, data_dir=data_dir, stt_engine=stt_engine, llm_for=llm_for, clock=clock)
    app = create_app(player=host.player)
    app.state.host = host
    contract_lifespan = app.router.lifespan_context

    async def tick_loop() -> None:
        while True:
            await asyncio.sleep(TICK_S)
            await asyncio.to_thread(host.tick)

    def purged() -> None:
        threading.Thread(target=host.close_for_good, daemon=True, name="close-for-good").start()

    @asynccontextmanager
    async def lifespan(inner_app: FastAPI):
        async with contract_lifespan(inner_app):
            tasks = [asyncio.create_task(tick_loop()),
                     asyncio.create_task(retention_loop(host.data_dir, cfg.delete_after,
                                                        today=today or cfg.today, on_purged=purged))]
            try:
                yield
            finally:
                for task in tasks:
                    task.cancel()
                host.stop()

    app.router.lifespan_context = lifespan

    @app.post("/station/actions", status_code=202, tags=["station"])
    def station_action(action: UserAction) -> dict:
        """A station tap (S§4.2): `ChooseAction`, `EditAction` or `TapAction` on a `station:*` intent."""
        try:
            host.act(action)
        except StationPaused:
            raise HTTPException(status_code=409, detail="paused") from None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        return {"accepted": True}

    @app.websocket("/station/audio")
    async def station_audio(ws: WebSocket, contribution: str) -> None:
        await ws.accept()
        if not origin_allowed(ws.headers.get("origin"), ws.headers.get("host"), cfg.api_cors_origins):
            await ws.close(code=WS_POLICY_VIOLATION)      # R2: before any audio is read
            return
        if not host.sink.known(contribution):
            await ws.close(code=4404)
            return
        try:
            while True:
                message = await ws.receive_bytes()
                try:
                    seq, pcm = parse_frame(message)
                    await asyncio.to_thread(host.live_chunk, contribution, seq, pcm)
                except ValueError:
                    await ws.close(code=1003)
                    return
                except ContributionClosed:
                    await ws.close(code=4409)
                    return
                await ws.send_text(json.dumps({"type": "ack", "seq": seq}))
        except WebSocketDisconnect:
            return

    app.include_router(create_upload_router(host.sink))
    app.include_router(create_curation_router(list_items=lambda: [] if host.closed else host.store.items(kind="quote"),
                                              set_active=host.curate, password=curation_password(cfg)))
    app.mount("/feed", create_feed_app(host.store, cfg.feed_cors_origins))
    for name in CAPTURE_FILES:
        app.add_api_route(f"/pages/capture/{name}", _file_route(CAPTURE_DIR / name), include_in_schema=False)
    app.mount("/pages/station", StaticFiles(directory=STATION_PAGES), name="station-pages")
    app.mount("/pages/room", StaticFiles(directory=ROOM_PAGES), name="room-pages")
    if cfg.api_cors_origins:                       # empty: same-origin only, no middleware at all
        app.add_middleware(_ApiCors, origins=cfg.api_cors_origins)
    return app


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m gateway.quote_wall_host")
    sub = parser.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="run the quote wall host")
    serve.add_argument("--instance", required=True)
    serve.add_argument("--data-dir", required=True)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8090)
    serve.add_argument("--fixture-engine", nargs="+", metavar="REF_TXT",
                       help="scripted STT from reference texts (fixture mode, no key)")
    serve.add_argument("--words-per-s", type=float, default=2.5)
    checker = sub.add_parser("check", help="check an instance's quote wall keys")
    checker.add_argument("instance")
    args = parser.parse_args(argv)

    if args.cmd == "check":
        errs = check(Path(args.instance))
        print("\n".join(errs) if errs else "ok")
        return 1 if errs else 0
    try:
        cfg = from_instance(load_instance(Path(args.instance)))
    except (InstanceError, QuoteWallConfigError) as exc:
        print(exc, file=sys.stderr)
        return 1
    engine = None
    if args.fixture_engine:
        engine = fixture_engine_for(load_sentences([Path(p) for p in args.fixture_engine]),
                                    words_per_s=args.words_per_s)
        print("quote wall: FIXTURE ENGINE -- transcripts come from reference texts, not from speech",
              file=sys.stderr)
    try:
        app = create_host_app(cfg, data_dir=Path(args.data_dir), stt_engine=engine)
    except MissingSttKey as exc:
        print(f"quote wall: set {exc} (the STT key) or pass --fixture-engine", file=sys.stderr)
        return 2
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run to see it pass**

Run: `python3 -m pytest -q tests/test_quote_wall_host.py tests/test_quote_wall_quota.py tests/test_quote_wall_retention.py tests/test_quote_wall_cors.py tests/test_import_boundaries.py`
Expected: no `failed` (`15 + 7 + 4 + 10` new tests passed).

- [ ] **Step 5: Commit**

```bash
git add gateway/quote_wall_host.py tests/quote_wall_harness.py tests/test_quote_wall_host.py tests/test_quote_wall_quota.py tests/test_quote_wall_retention.py tests/test_quote_wall_cors.py
git commit -s -m "feat(quote-wall-host): host with station actions, live audio, wall push, quota and retention"
```

Mutants killed: deactivation not pushed (wall waits for a poll) -> `test_deactivation_leaves_wall_and_feed_before_the_answer_returns`; live text not shown -> `test_live_text_reaches_the_ticker`; late chunks ignored -> `test_late_audio_is_transcribed_after_completion`; warning fired twice or never -> `test_the_warning_is_logged_once_at_eighty_percent`, `test_the_budget_survives_a_restart`; warning not on the operator channel -> `test_the_warning_reaches_the_operator_channel`; start allowed at 100 % -> `test_a_new_recording_is_refused_at_the_budget`; uploaded audio not counted -> `test_uploaded_late_audio_counts`; a running recording cut at 100 % -> `test_a_running_recording_may_finish`; silent engine fallback -> `test_without_an_stt_key_the_host_is_not_built`, `test_serve_without_a_key_and_without_the_fixture_flag_exits_2`; purge leaves data or the host open -> `test_no_crew_name_survives_the_purge`, `test_a_closed_host_refuses_every_write`; curation open without a password -> `test_curation_without_a_password_is_503`; worklet directory exposed beyond the four files -> `test_the_pages_are_served`; (R2) the middleware built over `feed_cors_origins` instead of `api_cors_origins` -> `test_an_empty_list_opens_nothing_but_the_feed`, `test_a_listed_origin_may_post_station_actions`; the middleware applied app-wide (feed opened by the API list) -> `test_the_api_list_does_not_open_the_feed`; `*` instead of the list -> `test_an_unlisted_origin_gets_no_cors_header`; WebSocket origin check dropped -> `test_audio_from_an_unlisted_origin_is_closed_1008`; check too strict (no Origin or own origin refused) -> `test_audio_without_an_origin_is_accepted`, `test_audio_from_the_hosts_own_origin_is_accepted`; `Authorization` missing from the allowed headers -> `test_a_listed_origin_may_send_the_curation_bearer_header`.

### Task F6: acceptance — 3-minute sample, privacy, offline in Chromium

**Files:**
- Test: `tests/test_quote_wall_e2e.py`, `tests/test_quote_wall_offline_chromium.py`

**Interfaces:**
- Consumes: the host (F5), the pages (S, W), the CC0 clips `demo/acceptance/clips/de-parl-01.opus`, `de-parl-02.opus` and their `.ref.txt` (M:P12).

These tests are the issue's acceptance. They run against code that F5 already finished, so Step 2 expects them to pass; any failure is a host bug to fix in `gateway/quote_wall_host.py` (with a new single-rule test in F5's files), never by loosening the acceptance test.

- [ ] **Step 1: Write the acceptance tests**

```python
# tests/test_quote_wall_e2e.py
# CoThinker — issue #380 acceptance: 3-minute sample -> transcript -> wall -> feed -> curation -> gone in 5 s
"""python3 -m pytest -q tests/test_quote_wall_e2e.py

The sample is `de-parl-01` (166.51 s) plus the first 13.49 s of `de-parl-02`
(CC0, demo/acceptance/clips/SOURCES.md) = 180 chunks of 1 s, decoded with
ffmpeg into the test's temp dir (nothing new is committed). The fixture
engine "hears" the clips' reference sentences in proportion to the audio."""
from __future__ import annotations

import os
import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from gateway.quote_wall_fixture_engine import load_sentences
from tests.quote_wall_harness import (AUTH, REPO, feed_ids, make_app, start, stop_and_complete, stream, wait,
                                      wall)

CLIPS = REPO / "demo" / "acceptance" / "clips"
REFS = [CLIPS / "de-parl-01.ref.txt", CLIPS / "de-parl-02.ref.txt"]
ALLOWED_TOP = {"results.sqlite3", "results.sqlite3-wal", "results.sqlite3-shm", "quota.json", "events.jsonl"}
AUDIO_MAGIC = (b"RIFF", b"OggS", b"fLaC", b"ID3", b"\x1aE\xdf\xa3")


def decode(path, tmp_path, seconds=None) -> bytes:
    out = tmp_path / (path.stem + ".pcm")
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(path)]
    if seconds is not None:
        cmd += ["-t", f"{seconds}"]
    subprocess.run(cmd + ["-ac", "1", "-ar", "16000", "-f", "s16le", str(out)], check=True)
    data = out.read_bytes()
    out.unlink()
    return data


@pytest.fixture
def sample(tmp_path):
    if shutil.which("ffmpeg") is None:
        if os.environ.get("CI"):
            pytest.fail("ffmpeg missing on the CI runner (S§9 R3): add it in .github/workflows/tests.yml")
        pytest.skip("ffmpeg missing (local run)")
    pcm = decode(CLIPS / "de-parl-01.opus", tmp_path) + decode(CLIPS / "de-parl-02.opus", tmp_path, 13.49)
    chunks = [pcm[i:i + 32000] for i in range(0, len(pcm), 32000)]
    assert len(chunks) == 180
    return chunks


def run_sample(client, chunks) -> dict:
    cid = start(client)
    with client.websocket_connect(f"/station/audio?contribution={cid}") as ws:
        for seq, pcm in enumerate(chunks):
            ws.send_bytes(seq.to_bytes(4, "big") + pcm)
            assert ws.receive_json()["seq"] == seq
    assert stop_and_complete(client, cid, len(chunks)).status_code == 202
    return wait(lambda: wall(client)["posters"], timeout_s=60.0)[0]


def test_sample_to_wall_feed_and_back(tmp_path, monkeypatch, sample):
    with TestClient(make_app(tmp_path, monkeypatch, sentences=load_sentences(REFS))) as c:
        poster = run_sample(c, sample)
        assert poster["quote"] in " ".join(load_sentences(REFS))
        assert poster["id"] in feed_ids(c)
        t0 = time.monotonic()
        assert c.post(f"/curation/api/items/{poster['id']}/active", json={"active": False},
                      headers=AUTH).status_code == 200
        wait(lambda: poster["id"] not in [p["id"] for p in wall(c)["posters"]] and poster["id"] not in feed_ids(c),
             timeout_s=5.0)
        assert time.monotonic() - t0 < 5.0


def test_no_audio_file_in_data_dir(tmp_path, monkeypatch, sample):
    with TestClient(make_app(tmp_path, monkeypatch, sentences=load_sentences(REFS))) as c:
        run_sample(c, sample)
    data = tmp_path / "data"
    files = [p for p in data.rglob("*") if p.is_file()]
    for path in files:
        rel = path.relative_to(data)
        top_ok = len(rel.parts) == 1 and rel.name in ALLOWED_TOP
        station_ok = rel.parts[0] == "station" and path.suffix in (".json", ".jsonl", ".lock")
        assert top_ok or station_ok, rel
        assert not path.read_bytes()[:4].startswith(AUDIO_MAGIC), rel
```

```python
# tests/test_quote_wall_offline_chromium.py
# CoThinker — issue #380 acceptance: the network drops mid-recording (context.set_offline)
"""python3 -m pytest -q tests/test_quote_wall_offline_chromium.py

The real host (fixture engine, late_pace 0) behind a real server thread; the
real station page with its microphone replaced by the page's test seam; a
second browser context shows the wall layout. Checks: the group sees
"offline", recording goes on, after reconnect the poster appears, IndexedDB
is empty, and a deactivated poster leaves the wall within 5 s."""
from __future__ import annotations

import json
import time
import urllib.request

import pytest

from surfaces.contract.check import _ServerThread
from tests.quote_wall_harness import AUTH, make_app

FAKE_MIC = """
window.__stationOpenMic = async (onPcm) => {
  const timer = setInterval(() => onPcm(new Uint8Array(3200).buffer), 100);
  return { stop() { clearInterval(timer); } };
};
"""


@pytest.fixture
def setup(tmp_path, monkeypatch):
    sync_api = pytest.importorskip("playwright.sync_api")
    server = _ServerThread(make_app(tmp_path, monkeypatch))
    base = server.start()
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"chromium unavailable: {exc}")
        station_ctx, room_ctx = browser.new_context(), browser.new_context()
        station = station_ctx.new_page()
        station.add_init_script(FAKE_MIC)
        station.goto(f"{base}/pages/station/station.html?api=/")
        station.wait_for_selector('html[data-phase="choose"]')
        room = room_ctx.new_page()
        room.goto(f"{base}/pages/room/index.html?api=/&layout=quote-wall")
        yield base, station, station_ctx, room
        browser.close()
    server.stop()


def test_a_network_drop_mid_recording_still_ends_in_a_poster(setup):
    base, station, station_ctx, room = setup
    station.click('#questions button[data-option="q1"]')
    station.wait_for_selector('html[data-phase="name"]')
    for key in "BLUE":
        station.click(f'#keyboard button[data-key="{key}"]')
    station.click("#crew-ok")
    station.wait_for_selector('html[data-phase="speak"]')
    station.click("#record")
    station.wait_for_selector("#record:has-text('Stop')")
    time.sleep(4)
    station_ctx.set_offline(True)
    station.wait_for_selector('html[data-net="offline"]', state="attached", timeout=10000)
    assert station.inner_text("#net") == "Offline: your recording is kept and sent later."
    time.sleep(4)
    station_ctx.set_offline(False)
    station.wait_for_selector("#record:has-text('Stop')", timeout=15000)
    station.click("#record")
    station.wait_for_selector("#poster blockquote:not(:empty)", timeout=60000)
    assert station.evaluate(
        "async () => (await import('/pages/station/offline-buffer.js')).countRecords()") == 0
    poster_id = room.wait_for_selector("#qw-poster[data-current^='quote-']", timeout=15000).get_attribute(
        "data-current")
    request = urllib.request.Request(f"{base}/curation/api/items/{poster_id}/active", method="POST",
                                     data=json.dumps({"active": False}).encode(),
                                     headers={**AUTH, "Content-Type": "application/json"})
    urllib.request.urlopen(request).read()
    room.wait_for_function(f"!document.getElementById('quote-wall').dataset.posters.includes('{poster_id}')",
                           timeout=5000)
```

- [ ] **Step 2: Run**

Run: `python3 -m pytest -q tests/test_quote_wall_e2e.py tests/test_quote_wall_offline_chromium.py`
Expected: `3 passed` (locally without `ffmpeg` the two e2e tests skip with "ffmpeg missing (local run)"; in CI they must pass).

- [ ] **Step 3: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add tests/test_quote_wall_e2e.py tests/test_quote_wall_offline_chromium.py
git commit -s -m "test(quote-wall): acceptance -- 3-minute sample, privacy walk, offline in Chromium"
```

Mutants killed: deactivation slower than 5 s -> `test_sample_to_wall_feed_and_back`, `test_a_network_drop_mid_recording_still_ends_in_a_poster`; a paraphrased poster (verbatim check bypassed) -> `test_sample_to_wall_feed_and_back` (the quote must be a substring of the reference text); an audio file in the data dir -> `test_no_audio_file_in_data_dir`; IndexedDB kept after upload, offline not shown, late audio lost -> `test_a_network_drop_mid_recording_still_ends_in_a_poster`.

### Task F7: the quote-wall API document and the docs

**Files:**
- Modify: `surfaces/contract/generate_spec.py`, `surfaces/contract/README.md`, `instances/README.md` (append), `docs/self-hosting.md` (append)
- Generate: `surfaces/contract/quote-wall.openapi.json`, and regenerate `openapi.json` / `asyncapi.yaml` (hotspot, after H)
- Test: `tests/test_surface_contract_spec.py` (existing drift test; `check_specs()` now also covers the new file) and one new test in `tests/test_quote_wall_contract_models.py` (H's file, append; H is merged, F is the only writer now)

**Interfaces:**
- Produces: `surfaces/contract/quote-wall.openapi.json`, the OpenAPI of every quote-wall route a page or a website uses: `/station/actions`, `/station/health`, `/station/contributions/...`, `/curation/api/*`, `/feed/v1/quotes`. The WebSocket `/station/audio` has no OpenAPI form; its frame format is documented in the document's `info.description`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_quote_wall_contract_models.py  (append)
from surfaces.contract.generate_spec import QUOTE_WALL_OPENAPI_PATH, generate_quote_wall_openapi


def test_the_quote_wall_document_names_every_page_route():
    paths = set(generate_quote_wall_openapi()["paths"])
    assert {"/station/actions", "/station/health", "/station/contributions/{cid}/chunks/{seq}",
            "/station/contributions/{cid}/complete", "/curation/api/items",
            "/curation/api/items/{item_id}/active", "/feed/v1/quotes"} <= paths
    assert QUOTE_WALL_OPENAPI_PATH.name == "quote-wall.openapi.json"
```

Run: `python3 -m pytest -q tests/test_quote_wall_contract_models.py`
Expected: `ImportError: cannot import name 'QUOTE_WALL_OPENAPI_PATH'`.

- [ ] **Step 2: Implement**

```python
# surfaces/contract/generate_spec.py  (insert after: ASYNCAPI_PATH = HERE / "asyncapi.yaml")
QUOTE_WALL_OPENAPI_PATH = HERE / "quote-wall.openapi.json"
```

```python
# surfaces/contract/generate_spec.py  (insert after: the whole function generate_asyncapi)
def generate_quote_wall_openapi() -> dict:
    """The quote wall's routes (issue #380) in one document. Built from the
    real routers over do-nothing stand-ins; `/station/actions` is declared
    here with the host's exact signature because surfaces may not import the
    host (`gateway/quote_wall_host.py`)."""
    from fastapi import FastAPI

    from surfaces.contract.models import UserAction
    from surfaces.quote_wall.curation import create_curation_router
    from surfaces.quote_wall.feed import create_feed_router
    from surfaces.quote_wall.upload import create_upload_router

    class _NoSink:
        def known(self, cid):
            return False

        def put_chunk(self, cid, seq, pcm):
            return False

        def complete(self, cid, count):
            return []

    doc = FastAPI(
        title="CoThinker quote wall",
        version=CONTRACT_VERSION,
        description="Station, upload, curation and feed routes of the quote wall host (issue #380). "
        "Live audio: WebSocket `/station/audio?contribution=<id>`, each binary message a 4-byte "
        "big-endian chunk number followed by at most 32000 bytes of s16le mono 16 kHz PCM; the "
        "server answers `{\"type\": \"ack\", \"seq\": n}`. State and push: `/snapshot` and `/events` "
        "of `openapi.json` / `asyncapi.yaml` (field `quote_wall`, intent kind `quote_wall`).")

    @doc.post("/station/actions", status_code=202, tags=["station"],
              responses={409: {"description": "paused: speaking-time budget used up, or the instance closed"},
                         422: {"description": "not a station action"}})
    def station_actions(action: UserAction) -> dict:
        """A station tap: `ChooseAction` (`station:question`), `EditAction` (`station:crew`),
        `TapAction` (`station:record` with `{"op": "start"|"stop"}`, `station:next`)."""
        return {"accepted": True}

    doc.include_router(create_upload_router(_NoSink()))
    doc.include_router(create_curation_router(list_items=list, set_active=lambda item_id, active: None,
                                              password=None))
    doc.include_router(create_feed_router(None), prefix="/feed")
    return copy.deepcopy(doc.openapi())
```

```python
# surfaces/contract/generate_spec.py  (replace: def write_specs and def check_specs)
def write_specs() -> None:
    _write(OPENAPI_PATH, json.dumps(generate_openapi(), indent=2, sort_keys=True) + "\n")
    _write(ASYNCAPI_PATH, yaml.safe_dump(generate_asyncapi(), sort_keys=False))
    _write(QUOTE_WALL_OPENAPI_PATH, json.dumps(generate_quote_wall_openapi(), indent=2, sort_keys=True) + "\n")


def check_specs() -> list[str]:
    """Field names of every document that drifted; empty when none did."""
    drifted = []
    expected_openapi = json.dumps(generate_openapi(), indent=2, sort_keys=True) + "\n"
    if not OPENAPI_PATH.exists() or OPENAPI_PATH.read_text(encoding="utf-8") != expected_openapi:
        drifted.append("openapi.json")
    expected_asyncapi = yaml.safe_dump(generate_asyncapi(), sort_keys=False)
    if not ASYNCAPI_PATH.exists() or ASYNCAPI_PATH.read_text(encoding="utf-8") != expected_asyncapi:
        drifted.append("asyncapi.yaml")
    expected_quote_wall = json.dumps(generate_quote_wall_openapi(), indent=2, sort_keys=True) + "\n"
    if (not QUOTE_WALL_OPENAPI_PATH.exists()
            or QUOTE_WALL_OPENAPI_PATH.read_text(encoding="utf-8") != expected_quote_wall):
        drifted.append("quote-wall.openapi.json")
    return drifted
```

Run: `python3 -m surfaces.contract.generate_spec`
Expected: exit 0; `surfaces/contract/quote-wall.openapi.json` created.

`surfaces/contract/README.md`, append to the entry-points paragraph:

```markdown
Quote wall (issue #380): `python -m surfaces.contract --fixtures quote_wall` replays station, ticker and posters for page authors, with no key and no microphone; `quote-wall.openapi.json` (generated) documents the station, upload, curation and feed routes and the live-audio frame format; the models are in `quote_wall.py`, `station_upload.py`, `quote_curation.py`, `quote_feed.py`.
```

`instances/README.md`, append:

```markdown
## Quote wall keys (issue #380)

An instance that runs the quote wall (`python3 -m gateway.quote_wall_host`) adds `[quote_wall]` with `delete_after` (TOML date: on that instance-local day every stored transcript, quote and counter is deleted and the station closes), `quota_hours` (speaking-time budget; warned once at 80 %, new recordings refused at 100 %), `feed_cors_origins` (the website origins allowed to read `/feed/v1/quotes`), `api_cors_origins` (origins of station, wall or curation pages served from somewhere other than the host; they may then call `/snapshot`, `/events`, `/station/*`, `/curation/api/*` and open the audio WebSocket; empty or absent = same-origin pages only), optional `late_pace` and `wall_posters_max`; `[secrets] curation_password` naming the variable that holds the staff password; and may override `[blocks.quote-station] questions` and `[blocks.quote-pick] criteria`. Example: `instances/example-quote-wall/instance.toml`. Check: `python3 -m gateway.quote_wall_host check <instance dir>`.
```

`docs/self-hosting.md`, append:

```markdown
## Quote wall (issue #380)

    python3 -m gateway.quote_wall_host check <instance dir>
    python3 -m gateway.quote_wall_host serve --instance <instance dir> --data-dir <data dir> [--port 8090]

Pages: `/pages/station/station.html?api=/` (kiosk station), `/pages/room/index.html?api=/&layout=quote-wall` (wall), `/curation/` (staff). Your own pages on another origin: list that origin in `[quote_wall] api_cors_origins` and point the page's `?api=` at the host; any other origin is refused (no CORS header, audio socket closed with 1008). Public feed: `/feed/v1/quotes`. Deployment variables: the STT key of the in-process engine (the host exits with code 2 naming it when unset), `INFOMANIAK_API_KEY`, `COTHINKER_INFOMANIAK_BASE` and `COTHINKER_QUOTE_PICK_MODEL` for the text model (without a key the longest whole sentences are used), and the variable the instance names for the curation password (unset: curation answers 503). Choose an STT endpoint and a text-model endpoint inside the EU/EEA or under an adequacy decision; nothing in the code picks a service you did not configure. Audio is never written to disk; the data dir holds `results.sqlite3`, `quota.json`, `events.jsonl` and `station/`. Without any key: `--fixture-engine demo/acceptance/clips/de-parl-01.ref.txt` (transcripts then come from the reference text, and the host says so at start).
```

- [ ] **Step 3: Run to see it pass**

Run: `python3 -m pytest -q tests/test_quote_wall_contract_models.py tests/test_surface_contract_spec.py`
Expected: no `failed`.

- [ ] **Step 4: Full suite, commit**

Run: `python3 -m pytest -q`
Expected: no `failed`.

```bash
git add surfaces/contract/generate_spec.py surfaces/contract/quote-wall.openapi.json surfaces/contract/openapi.json surfaces/contract/asyncapi.yaml surfaces/contract/README.md instances/README.md docs/self-hosting.md tests/test_quote_wall_contract_models.py
git commit -s -m "docs(quote-wall): generated route document, instance keys, self-hosting section"
```

Mutants killed: a route missing from the document -> `test_the_quote_wall_document_names_every_page_route`; the document hand-edited or stale -> `tests/test_surface_contract_spec.py` (drift via `check_specs`).

---

## Chain G — private instance repository (described generically)

No change in this repository. The operator does this in their own private
instance repository once F is merged (AGENTS.md rule 7: instances are
private; this plan names nothing of a real installation).

### Task G1: the instance

- [ ] **Step 1:** In the private repository, create the instance directory from `instances/example-quote-wall/instance.toml`: set `[instance]` name, timezone and languages; `[quote_wall] delete_after` (the agreed deletion day), `quota_hours` (the agreed speaking-time budget), `feed_cors_origins` (the website's origin), `api_cors_origins` (the origin of any page served elsewhere than the host, e.g. a page author's own station or wall pages; empty if all pages come from the host); `[secrets] curation_password` (a variable name only); the agreed questions in `[blocks.quote-station] questions`; the agreed criteria in `[blocks.quote-pick] criteria`; look overrides only as token overrides (ADR 0023).
- [ ] **Step 2:** Run `python3 -m shared.instance check <instance dir>` and `python3 -m gateway.quote_wall_host check <instance dir>` against a checkout of this repository.
Expected: both print `ok`.
- [ ] **Step 3:** On the host machine, set the deployment variables of `docs/self-hosting.md` "Quote wall" (STT key, text-model key, base URL and model of EU/adequacy endpoints, the curation password variable), start `serve`, open the three pages, and run one recording end to end.
- [ ] **Step 4:** If any key a real installation needs is missing from this repository's code or docs, open an issue here (generic wording, invented example), never a workaround in the instance.

---

## Review round 1 (planner)

- **`engine_factory=` kept.** The two `open_stt(..., engine_factory=...)` calls (F2 test, F5 host) use the existing keyword-only parameter of `shared/stt.py:252`; no alias is added. Our own names stay neutral: `fixture_engine_for`, `stt_engine`.
- **R1 publish gate.** Every plan code line that assigns a string to a name containing password/secret/token/key, and the spec's example `curation_password`, carries the repo's inline marker in its language's comment form (`# pragma: allowlist secret` in Python and TOML, `// pragma: allowlist secret` in JS). The marked lines are `PASSWORD = "correct horse"` (C, F5 harness, the curation Chromium test), `passwordLabel`, `wrongPassword` and `const KEY` (curation page JS), every `curation_password = "..."` line (F1 tests, the example instance, spec §4.12), the password-variable dicts in F1, and `client(password="")` (C). The scanner reports a repeated value only once per file, so the repeats were marked as well; in real files each would be flagged on its own.
  Verification: the spec, plan and measurements plus `.secrets.baseline` were copied into a throwaway `git init` repo and committed, then `detect-secrets-hook --baseline .secrets.baseline 2026-12-09-quote-wall.md 2026-12-09-quote-wall-design.md 2026-12-09-quote-wall-measurements.md` was run. Result: exit 0, no output. Before the fix the same command flagged plan lines 2041, 2424, 2426, 5742, 5764 and spec line 439. As a supplement, `python3 tools/publish_check.py --repo <that repo> --public-only` printed `CLEAN: 0 hits, 2 lists`.
- **R2 cross-origin pages.** New key `[quote_wall] api_cors_origins = []` (F1 config, checked like `feed_cors_origins`; example instance; `instances/README.md`; `docs/self-hosting.md`; chain G). The F5 host wraps Starlette's `CORSMiddleware` in a path-scoped `_ApiCors`: exactly the listed origins, methods GET/POST/PUT, headers `Content-Type` and `Authorization`, no credentials, only on `/snapshot`, `/events`, `/station/*` and `/curation/api/*`. The `/feed` sub-app keeps `feed_cors_origins` unchanged. With an empty list no middleware is installed. The contract app's own `cors_origins` option is not used, because it is app-wide and allows `*` methods. The audio WebSocket closes with `1008` before reading any audio unless the `Origin` is absent, the host's own, or listed. New tests: `tests/test_quote_wall_cors.py` (10 tests, one rule each; mutants listed after F5 Step 5) and 3 config tests in F1. The spec notes this as "R2 (review round 1)" in Q15, §4.11 and §4.12; the decision table rows are not rewritten.
- **R3 ADR off the critical path.** The ADR PR opens on day 1, status `proposed`, and is not in the merge order. B and C cite "ADR 0034 (proposed, PR #<n>)" and do not wait for its merge. Updated: the chains table, the merge-order paragraph, the ADR chain intro, the B and C intros, and spec §7. Follow-on: C's `blocks/release/README.md` and F's template README mention ADR 0034 as plain text, not as a link to a file that may not be on `main` yet.
- **R4 hygiene.** A case-insensitive grep over the spec, plan and measurements for the reviewer's pattern (card ids, the words D10 forbids, and absolute home or mount paths) finds two code lines, both using the existing keyword: plan `engine_factory=fixture_engine_for([FIVE, SECOND]))` (F2 test) and plan `api_key=self._stt_key), engine_factory=self._stt_engine)` (F5 host). The only other hits are the two bullets of this section that quote that identifier. No hits in the spec or the measurements.