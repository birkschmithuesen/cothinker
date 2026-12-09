# Guest view: 1:1 port of the original results pages (issue #381) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the previous implementation's public results pages (landing, overview carousel, prologue page, thought map) and its feedback recording page 1:1 onto CoThinker. Only three things change: the data comes from the release block's records, the look from the design tokens, and the venue wording from instance content. Every original checkpoint gets a side-by-side sheet.

**Architecture:** `blocks/release` keeps a v2 record, a frozen public snapshot per table (structured prologue, poster, public term graph, language). `surfaces/guest_view` becomes a FastAPI router that renders the original pages from `release:<nn>` and `phase:bar` intents. It is fed by a duck-typed room reader in production and by a fixture file in tests, the design gate and the sheets. `surfaces/feedback_recorder` is a new, separate surface that ports the feedback page and its upload store.

**Tech Stack:** Python 3.11, FastAPI + `TestClient`, pytest, playwright Chromium (skips cleanly when absent), Pillow (sheets only), stdlib `html`, `json`, `hmac`, `tomllib`.

**Spec:** `docs/superpowers/specs/2026-12-09-guest-view-port-design.md` (cited as §n). Measurements: `docs/superpowers/specs/2026-12-09-guest-view-port-measurements.md` (cited as M§n). The previous implementation is private, read-only reference material, cited as `original:<file>:<line>`. The file names are listed in M's header. The 1:1 reference is its commit `2da3bf02`.

---

## GATE LIST — deliberate differences, need the maintainer's yes, NOT built by this plan

| id | difference | default without a yes |
|---|---|---|
| G1 | list `release` in workshop phases `6`, `7`, `8` of `templates/inscribe/template.toml` (today only `9`, `:198`); without it nothing is public before cue 9 | not changed |
| G2 | attach to the public issue the sheets that show a person's name or the event photo (landing page at checkpoints `0`-`7`, both viewports) | kept in the private deliverables folder |
| G3 | retention (`until_wipe` / `until:<date>` / `export`) and the 410 gone page | not ported |
| G4 | static export of the results tree (`original:conference_app.py:590-616`) | not ported |
| G5 | the token-scoped closing page `/app/<token>/` (`original:conference_app.py:340-389`, `:914-941`); today's grid/overlay port of it is removed | removed, not ported |
| G6 | results paths public without a token, an exception to ADR 0020 §4 (new ADR, Task 1) | ADR opened as a PR, not merged without a yes |
| G7 | URL segments `tisch/`, `plakat/` stay German (AGENTS.md rule 8) | kept 1:1 |
| G8 | the inline `<style>` of the landing page and the inline `<script>`/`<style>` of the feedback page move to files | moved; listed so it is seen |
| G9 | a heading-face token, so an instance could restore the original heading face | no new token |

Hand-offs (issue comments, Task 15): #383 mounts the guest view router in `surfaces/inscribe_workshop/app.py` and sends the release action from the room (§5.2). Until then a live room shows the empty overview. Themes in a live room wait on #344 (§5.3).

## Global Constraints

- One branch `cothinker/<this card>` for the implementation PR (draft until done, `Closes #381`, body in plain English, no tool or task ids; AGENTS.md rules 1, 2). The two ADRs go in their own PR (Task 1, AGENTS.md rule 3).
- Every commit: `git commit -s` with the configured identity, a `Reason:` line, no `Co-Authored-By:` trailer, no internal ids (AGENTS.md rule 5, D9).
- Shell rule of the build run: one command per Bash call; no `cd`, `&&`, `;`, `$VAR`, loops or `$( )`.
- English in code, comments, docs, commits (AGENTS.md rule 8). German strings appear only as `de` values in JSON wording files.
- No colour, font-family or size literal in any new CSS (AGENTS.md rule 11, ADR 0023); only `var(--ct-*)` and `color-mix()` over tokens.
- No user-visible word in Python or JS of `surfaces/guest_view` or `surfaces/feedback_recorder`; every word comes from a `strings.json` (surface default) or instance content.
- Public repo hygiene (D4): no real city, venue, event, instance name, person's name or card id in code, tests, fixtures, commits. The example instance uses invented wording. The original event's wording, names and photo exist only in the private instance repository.
- Surfaces never import `blocks.*` in production code (`tests/test_import_boundaries.py`); blocks never import another block. Tests may.
- File ownership (D6): #381 edits only `surfaces/guest_view/**`, `blocks/release/**`, `tests/golden/release/**`, the new `surfaces/feedback_recorder/**`, and append-only additions to `instances/example-workshop/**`, `surfaces/design/tests/test_no_hardcoded_colors.py`, `docs/adr/`. `blocks/graph/**` stays unchanged (§4.1). `surfaces/inscribe_workshop/**`, `surfaces/external_display/**` and `templates/**` are not touched.
- No dual structure: the old grid/overlay, its JS, its five state pages and their goldens are removed in the same PR that adds the port.
- Renders and sheets are evidence only, written outside the repository, never committed.

## Coder loop

- Per task: the exact `Run:` command(s) of that task.
- Loop command after any task: `python3 -m pytest -q surfaces/guest_view surfaces/feedback_recorder blocks/release surfaces/design/tests tests/test_import_boundaries.py`
- Final (Task 16 only): the full suite once `python3 -m pytest -q`, `python3 tools/publish_check.py`, the hygiene grep.
- `stt/` is not touched: the stt suite does not run (AGENTS.md rule 12).

## Hotspots

- PR #165 moves block tests next to the blocks. `blocks/release/tests/` already lives there; if #165 lands first, keep its layout.
- Sibling chains #382 and #383 plan in parallel. Task 0 re-checks main. The ADR numbers in Task 1 are the next free ones at the time you commit, not the ones written here.
- `surfaces/guest_view/tests/test_guest_view_css.py:53-59` forbids `scroll-snap`. The carousel needs it, so Task 10 replaces that test deliberately (M§9, premise 4).

## File structure

| file | status | responsibility |
|---|---|---|
| `docs/adr/0034-release-record-v2.md` | create (ADR PR) | public snapshot shape, action payload |
| `docs/adr/0035-guest-view-and-feedback-paths.md` | create (ADR PR) | `/`, `/results/`, `/feedback/`; amends ADR 0020 |
| `blocks/release/logic.py` | modify | `build_release` v2 (validation, prologue, language, graph), `build_withdrawal` v2 |
| `blocks/release/public_graph.py` | create | public term graph from raw `words-confirmed` + `graph:wall-themes` |
| `blocks/release/__init__.py` | modify | pass `language`, `graph` through; ignore an invalid accept |
| `blocks/release/tests/test_release.py`, `test_public_graph.py` | modify / create | rules of the record |
| `blocks/release/tests/fixtures/accept-payload.json` | create | the action payload contract for #383 |
| `tests/golden/release/*.json` | modify | v2 goldens |
| `surfaces/guest_view/strings.json`, `strings.py` | create | wording defaults + instance override |
| `surfaces/guest_view/entries.py` | create | records -> entries; phase rule |
| `surfaces/guest_view/pages.py` | create | overview, prologue page, text file, graph page |
| `surfaces/guest_view/graph_svg.py` | create | thought map layout + SVG |
| `surfaces/guest_view/landing.py` | create | landing page from instance content |
| `surfaces/guest_view/app.py` | rewrite | `GuestViewSurface`, `create_router` |
| `surfaces/guest_view/room_source.py` | create | intents from a running workshop room |
| `surfaces/guest_view/fixture.py`, `__main__.py` | create | fixture source, standalone server |
| `surfaces/guest_view/build_states.py`, `states.toml`, `static/states/*` | create / rewrite | design gate state pages |
| `surfaces/guest_view/fixtures/example.json` | create | invented example data |
| `surfaces/guest_view/static/guest_view.css` | rewrite | `results.css` + `app.css` parts, tokens |
| `surfaces/guest_view/static/results.js`, `results-graph.js` | create | the two scripts |
| `surfaces/guest_view/static/guest_view.js` | delete | grid overlay script |
| `surfaces/guest_view/__init__.py`, `README.md` | modify | exports, docs |
| `surfaces/guest_view/tests/*` | rewrite | see tasks |
| `surfaces/feedback_recorder/**` | create | feedback page, upload store, router, launcher |
| `instances/example-workshop/content/guest-view/strings.json`, `landing.json` | create | invented wording |
| `instances/example-workshop/instance.toml` | append | `[blocks.release] target = "guest-view"` |
| `surfaces/design/tests/test_no_hardcoded_colors.py` | append | `"feedback_recorder"` in `GENERATED_SURFACE_COPIES` |

---

### Task 0: Rebase and baseline

**Files:** none.

- [ ] **Step 1: Fetch**

Run: `git fetch origin`
Expected: exit 0.

- [ ] **Step 2: Rebase onto newest main**

Run: `git rebase origin/main`
Expected: "Successfully rebased" or "is up to date".

- [ ] **Step 3: Check whether a sibling chain landed in the shared or owned files**

Run: `git log --oneline 844a1303..origin/main -- surfaces/guest_view blocks/release surfaces/inscribe_workshop/app.py surfaces/inscribe_workshop/room.py templates/inscribe/template.toml surfaces/design docs/adr`
Expected: a list (possibly empty). If it lists any commit, read it before continuing, and re-check the hand-off state (Task 15) and the ADR numbers (Task 1).

- [ ] **Step 4: Baseline of the guest view and release tests**

Run: `python3 -m pytest -q surfaces/guest_view blocks/release tests/test_import_boundaries.py`
Expected: all pass. A failure here is a baseline fact: write it into the PR body and do not fix it in this PR unless it is in an owned file.

---

### Task 1: The two ADRs (own branch, own PR)

**Files:**
- Create: `docs/adr/0034-release-record-v2.md`, `docs/adr/0035-guest-view-and-feedback-paths.md`
- Modify: `docs/adr/README.md` (two new table rows at the end, nothing else)

**Interfaces:** Produces the record shape that Task 2 implements and the paths that Tasks 9 and 12 serve.

- [ ] **Step 1: Branch from main**

Run: `git switch -c 381-adr-release-record-and-guest-paths origin/main`
Expected: "Switched to a new branch".

- [ ] **Step 2: Check the next free ADR numbers**

Run: `gh pr list --state open --search "ADR" --json number,title`
Expected: a list. Take the next two numbers not used in `docs/adr/` and not claimed by an open PR (0030 was claimed on 2026-12-09). Use them instead of 0034/0035 everywhere below if they differ.

- [ ] **Step 3: Write `docs/adr/0034-release-record-v2.md`** (copy the frame of `docs/adr/0000-template.md`)

Content, in this order:

- **Status:** proposed. **Date:** the day you commit.
- **Context:** issue #381. The guest view must show the full prologue with speaker roles, the poster and the thought map of each released table. The release record v1 (`blocks/release/logic.py`) holds the prologue as one string and no graph. Nothing on main sends the release action.
- **Decision:**
  1. The record (`release:<nn>` intent, kind `artefact`, payload `{"target", "released"}`) carries `released_at`, `withdrawn_at`, `version`, `table`, `language`, `quote`, `prologue` `{narration, lines[{role, text, verbatim}], ending}`, `poster` `{artefact, title, w, h, version}`, and `graph` `{terms[{id, label, weight, persons}], themes[{id, name, term_ids}], persons}`.
  2. The `release:control` `accept` payload carries `version`, `quote`, `prologue` (the `write-text:scene_state` shape), `table`, `language`, `poster` (the `poster:<nn>` payload or null), and `graph` `{"words": <words-confirmed confirmed list>, "themes": <graph:wall-themes payload or null>}`.
  3. An accept with a malformed prologue or table publishes nothing.
  4. A second accept for the same table replaces the record (that is how the poster joins later).
  5. The public graph keeps only term labels, theme names and anonymous seats `P1`..`P5`.
  6. A withdrawal nulls `quote`, `prologue` and `graph`.
- **Consequences:** the guest view reads only this record and `phase:bar`. The sender is the workshop room (#383). The contract fixture is `blocks/release/tests/fixtures/accept-payload.json`.
- **Rejected options:** reading the live table boards in the surface (no frozen public snapshot); a separate process reading run-folder files (the coupling #381 removes).
- Source line: issue #381 and its scope update of 2026-12-09.

- [ ] **Step 4: Write `docs/adr/0035-guest-view-and-feedback-paths.md`**

- **Status:** proposed.
- **Context:** ADR 0020 fixes a path table and a token on every path. The guest view and the feedback recorder need paths. The original results pages were public.
- **Decision:** the path table of ADR 0020 gains three rows:
  - `/`: the landing page, or a redirect to `/results/` from the feedback phase on;
  - `/results/`: the public results pages;
  - `/feedback/`: the feedback recorder, token in the link.
  
  **Exception to ADR 0020 §4:** `/` and `/results/` are public, without a token, as the original's were. `/feedback/` keeps the token rule (room token or the phone's table token).
- **Consequences:** the front proxy of a deployment routes `/feedback/` to the recorder process; `/` and `/results/` go to the workshop app.
- **Rejected options:** a token on the results (no guest has one); a query switch instead of paths (ADR 0021's reasoning).
- Add `Amends: ADR 0020` to the decision. Do NOT edit ADR 0020 itself: its status line changes only when this ADR is accepted (`scripts/check_adr_immutable.py`).

- [ ] **Step 5: README rows**

Append two rows to the table in `docs/adr/README.md`, one per new ADR, status `proposed`.

- [ ] **Step 6: Immutability check**

Run: `python3 scripts/check_adr_immutable.py`
Expected: exit 0.

- [ ] **Step 7: Commit**

Run: `git add docs/adr/0034-release-record-v2.md docs/adr/0035-guest-view-and-feedback-paths.md docs/adr/README.md`
Run: `git commit -s -m "docs(adr): release record v2 and the guest view and feedback paths (#381)" -m "Reason: the record shape and the public paths exclude alternatives; they need their own decision before the port merges."`
Expected: one commit. The caller pushes and opens the draft PR; the PR body names the conflict with ADR 0020 §4 (gate G6).

- [ ] **Step 8: Back to the implementation branch**

Run: `git switch -`
Expected: back on the implementation branch.

---

### Task 2: Release record v2

**Files:**
- Modify: `blocks/release/logic.py`, `blocks/release/__init__.py:61-82`
- Create: `blocks/release/public_graph.py`, `blocks/release/tests/test_public_graph.py`, `blocks/release/tests/fixtures/accept-payload.json`
- Modify: `blocks/release/tests/test_release.py`, `tests/golden/release/release.input.json`, `release.expected.json`, `withdraw.input.json`, `withdraw.expected.json`

**Interfaces:**
- Produces: `build_release(*, version, quote, prologue, table, poster, at_ms, language=None, graph=None) -> dict | None`, `build_withdrawal(released, at_ms) -> dict`, `public_graph(raw: Mapping | None) -> dict` returning `{"terms": [...], "themes": [...], "persons": [...]}` (always all three keys).

Mutants this task must kill (each must turn at least one test red):
- an accept with a malformed prologue still publishes;
- `verbatim` is dropped from a line;
- a seat name (`"Ada"`) survives in `persons`;
- a label with a `P3` placeholder survives;
- duplicate labels in different case are both kept;
- the 61st term is kept;
- a theme member given by label instead of id is lost;
- the withdrawal keeps `graph`;
- `language` `"english"` is kept.

- [ ] **Step 1: Write the failing tests for `public_graph`**

`blocks/release/tests/test_public_graph.py`:

```python
"""The public thought-map graph of a released table (issue #381): only term
labels, theme names and anonymous seats P1..P5 (port of the data part of the
previous implementation's results graph)."""
from __future__ import annotations

from blocks.release.public_graph import MAX_TERMS, public_graph


def _w(word, persons=(), mentions=1):
    return {"word": word, "persons": list(persons), "mentions": mentions}


def test_terms_carry_label_weight_and_seats():
    g = public_graph({"words": [_w("Lantern", ["P1", "P3"], 3)], "themes": None})
    assert [(t["label"], t["weight"], t["persons"]) for t in g["terms"]] == [("Lantern", 3, ["P1", "P3"])]


def test_seat_names_never_reach_the_graph():
    g = public_graph({"words": [_w("Lantern", ["Ada", "P2", "P9"])], "themes": None})
    assert g["terms"][0]["persons"] == ["P2"]
    assert g["persons"] == ["P2"]


def test_label_with_a_placeholder_is_dropped():
    g = public_graph({"words": [_w("ask P3 later"), _w("Bell")], "themes": None})
    assert [t["label"] for t in g["terms"]] == ["Bell"]


def test_labels_are_deduplicated_by_casefold_first_wins():
    g = public_graph({"words": [_w("Bell", mentions=2), _w("bell", mentions=5)], "themes": None})
    assert [(t["label"], t["weight"]) for t in g["terms"]] == [("Bell", 2)]


def test_labels_collapse_whitespace_and_cap_at_48():
    g = public_graph({"words": [_w("  a   b  "), _w("x" * 60)], "themes": None})
    assert [t["label"] for t in g["terms"]] == ["a b", "x" * 48]


def test_at_most_sixty_terms():
    g = public_graph({"words": [_w(f"term {i}") for i in range(MAX_TERMS + 5)], "themes": None})
    assert len(g["terms"]) == MAX_TERMS == 60


def test_theme_members_join_by_id_or_by_label():
    words = [_w("Lantern"), _w("Bell")]
    first = public_graph({"words": words, "themes": None})["terms"]
    themes = {"themes": [{"id": "a", "name": "Light", "term_ids": [first[0]["id"]]},
                         {"id": "b", "name": "Sound", "term_ids": ["BELL"]}]}
    g = public_graph({"words": words, "themes": themes})
    assert [(t["name"], t["term_ids"]) for t in g["themes"]] == [
        ("Light", [first[0]["id"]]), ("Sound", [first[1]["id"]])]


def test_theme_without_a_name_is_dropped():
    g = public_graph({"words": [_w("Bell")], "themes": {"themes": [{"id": "a", "name": " ", "term_ids": []}]}})
    assert g["themes"] == []


def test_no_input_is_an_empty_graph():
    assert public_graph(None) == {"terms": [], "themes": [], "persons": []}
```

- [ ] **Step 2: Run them, expect failure**

Run: `python3 -m pytest -q blocks/release/tests/test_public_graph.py`
Expected: FAIL, `ModuleNotFoundError: No module named 'blocks.release.public_graph'`.

- [ ] **Step 3: Implement `blocks/release/public_graph.py`**

```python
# CoThinker — blocks/release/public_graph.py: the public thought-map graph of a release
# <copyright line: copy it verbatim from blocks/release/logic.py>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`public_graph(raw)`: the terms one table collected and the themes it grouped them
into, filtered for a public page (issue #381, ADR 0034). Port of the data part of
the previous implementation's results graph: labels cleaned and capped, a label
holding a seat placeholder dropped, deduplicated by casefold, at most 60 terms,
seats only as anonymous `P1`..`P5`. `raw` is `{"words": <capture-terms confirmed
list>, "themes": <graph:wall-themes payload or None>}`. Not an import of
`blocks/graph/results.py`: a block never imports another block."""
from __future__ import annotations

import hashlib
import re
from typing import Mapping

PLACEHOLDER_RE = re.compile(r"\bP\d+\b")
SEAT_RE = re.compile(r"^P([1-5])$")
MAX_TERMS = 60
MAX_LABEL = 48


def _label(x: object) -> str | None:
    if not isinstance(x, str):
        return None
    s = " ".join(x.split())
    if not s or PLACEHOLDER_RE.search(s):
        return None
    return s[:MAX_LABEL]


def _term_id(label: str) -> str:
    return "t:" + hashlib.sha1(label.casefold().encode()).hexdigest()[:10]


def _seats(raw: object) -> list[str]:
    items = raw if isinstance(raw, list) else []
    return sorted({p for p in items if isinstance(p, str) and SEAT_RE.match(p)},
                  key=lambda p: int(p[1:]))


def public_graph(raw: Mapping | None) -> dict:
    raw = raw if isinstance(raw, Mapping) else {}
    words = raw.get("words") if isinstance(raw.get("words"), list) else []
    terms: list[dict] = []
    seen: set[str] = set()
    for w in words:
        if not isinstance(w, Mapping):
            continue
        label = _label(w.get("word"))
        if label is None or label.casefold() in seen:
            continue
        seen.add(label.casefold())
        mentions = w.get("mentions")
        weight = mentions if isinstance(mentions, int) and not isinstance(mentions, bool) and mentions > 0 else 1
        terms.append({"id": _term_id(label), "label": label, "weight": weight,
                      "persons": _seats(w.get("persons"))})
        if len(terms) >= MAX_TERMS:
            break
    by_key = {t["id"]: t["id"] for t in terms}
    by_key.update({t["label"].casefold(): t["id"] for t in terms})
    payload = raw.get("themes") if isinstance(raw.get("themes"), Mapping) else {}
    themes: list[dict] = []
    for i, th in enumerate(payload.get("themes") if isinstance(payload.get("themes"), list) else []):
        if not isinstance(th, Mapping):
            continue
        name = _label(th.get("name"))
        if name is None:
            continue
        ids: list[str] = []
        for m in th.get("term_ids") if isinstance(th.get("term_ids"), list) else []:
            tid = by_key.get(m) if isinstance(m, str) else None
            tid = tid or (by_key.get(m.strip().casefold()) if isinstance(m, str) else None)
            if tid is not None and tid not in ids:
                ids.append(tid)
        themes.append({"id": f"th{i}", "name": name, "term_ids": ids})
    persons = sorted({p for t in terms for p in t["persons"]}, key=lambda p: int(p[1:]))
    return {"terms": terms, "themes": themes, "persons": persons}
```

- [ ] **Step 4: Run them, expect a pass**

Run: `python3 -m pytest -q blocks/release/tests/test_public_graph.py`
Expected: `9 passed`.

- [ ] **Step 5: Rewrite the goldens to v2**

`tests/golden/release/release.input.json`:

```json
{
  "version": 3,
  "quote": null,
  "prologue": {"narration": "At dawn the harbour lights are still on.",
               "lines": [{"role": "KEEPER", "text": "Someone will come.", "verbatim": [[0, 18]]},
                         {"role": "WEAVER", "text": "Then we wait together.", "verbatim": []}],
               "ending": "…"},
  "table": "01",
  "language": "en",
  "poster": {"artefact": "poster-01.png", "title": "The Lake Keeps Its Names", "w": 768, "h": 1088, "version": 3},
  "graph": {"words": [{"word": "Harbour", "persons": ["P5", "Eli"], "mentions": 2}],
            "themes": {"themes": [{"id": "x", "name": "Waiting", "term_ids": ["harbour"]}]}},
  "at_ms": 1700000000000
}
```

`tests/golden/release/release.expected.json`: the same values in record form. Generate it once from the implementation, then **read it**: `persons` is `["P5"]`; it has one theme `th0` "Waiting" whose member is the `Harbour` term id; `withdrawn_at` is `null`; `language` is `"en"`. Never regenerate it blindly.

Withdraw goldens: `withdraw.input.json` = `{"released": <release.expected.json content>, "at_ms": 1700000500000}`. `withdraw.expected.json` = the same record with `withdrawn_at: 1700000500000`, `quote: null`, `prologue: null`, `graph: null`.

- [ ] **Step 6: Update `blocks/release/tests/test_release.py` and add rule tests**

Replace `test_build_release_matches_golden` so it passes `language=case["language"], graph=case["graph"]`. In `operator_release_action` add `"language"` and `"graph"` to the payload. In the second accept of `test_withdrawing_one_table_leaves_other_tables_untouched`, replace the prologue string with `{"narration": "Two sisters argue.", "lines": [], "ending": ""}`. Add:

```python
def _accept(**over):
    case = _load("release.input.json")
    args = dict(version=case["version"], quote=case["quote"], prologue=case["prologue"],
                table=case["table"], poster=case["poster"], at_ms=1, language="en", graph=None)
    args.update(over)
    return build_release(**args)


def test_malformed_prologue_publishes_nothing():
    assert _accept(prologue="one string") is None
    assert _accept(prologue={"narration": "n", "lines": [{"role": "A"}], "ending": ""}) is None
    assert _accept(prologue={"narration": "n", "lines": "x", "ending": ""}) is None


def test_bad_table_publishes_nothing():
    assert _accept(table="1") is None


def test_line_keeps_role_text_and_verbatim():
    line = _accept()["prologue"]["lines"][0]
    assert line == {"role": "KEEPER", "text": "Someone will come.", "verbatim": [[0, 18]]}


def test_line_without_verbatim_gets_an_empty_list():
    p = {"narration": "n", "lines": [{"role": "A", "text": "t"}], "ending": ""}
    assert _accept(prologue=p)["prologue"]["lines"][0]["verbatim"] == []


def test_language_must_be_a_language_code():
    assert _accept(language="english")["language"] is None
    assert _accept(language="de")["language"] == "de"


def test_withdrawal_nulls_every_public_part():
    w = build_withdrawal(_accept(), 9)
    assert (w["prologue"], w["quote"], w["graph"], w["withdrawn_at"]) == (None, None, None, 9)


def test_invalid_accept_emits_nothing(tmp_path):
    block, emitted = make_block(tmp_path, target="guest-view")
    ev = operator_release_action()
    ev.payload["payload"]["prologue"] = "one string"
    assert block.on_event(ev) == ()
    assert emitted == []


def test_second_accept_replaces_the_record(tmp_path):
    block, emitted = make_block(tmp_path, target="guest-view")
    block.on_event(operator_release_action())
    ev = operator_release_action()
    ev.payload["payload"]["poster"] = None
    block.on_event(ev)
    assert emitted[-1].payload["released"]["poster"] is None
```

- [ ] **Step 7: Run, expect failures**

Run: `python3 -m pytest -q blocks/release`
Expected: FAIL (`build_release() got an unexpected keyword argument 'language'`).

- [ ] **Step 8: Implement v2 in `blocks/release/logic.py`**

Replace the body below the imports. Keep the header; update the docstring to "v2 (ADR 0034)" and delete the old provenance phrase about where the v1 shape was ported from:

```python
import re
from typing import Mapping, Optional

from .public_graph import public_graph

TABLE_RE = re.compile(r"^\d{2}$")
LANG_RE = re.compile(r"^[A-Za-z]{2,3}$")


def _valid_prologue(p: object) -> bool:
    """The previous results server's "well-formed" test: narration and ending are
    strings, `lines` a list of objects each with a string `role` and `text`."""
    if not isinstance(p, Mapping):
        return False
    if not isinstance(p.get("narration"), str) or not isinstance(p.get("ending"), str):
        return False
    lines = p.get("lines")
    return isinstance(lines, list) and all(
        isinstance(ln, Mapping) and isinstance(ln.get("role"), str) and isinstance(ln.get("text"), str)
        for ln in lines)


def _public_prologue(p: Mapping) -> dict:
    return {"narration": p["narration"],
            "lines": [{"role": ln["role"], "text": ln["text"],
                       "verbatim": ln["verbatim"] if isinstance(ln.get("verbatim"), list) else []}
                      for ln in p["lines"]],
            "ending": p["ending"]}


def build_release(*, version, quote, prologue, table, poster, at_ms: int,
                  language: Optional[str] = None, graph: Optional[Mapping] = None) -> Optional[dict]:
    """The public snapshot of one table (ADR 0034), or None when it must not be published."""
    if not isinstance(table, str) or not TABLE_RE.match(table) or not _valid_prologue(prologue):
        return None
    return {"released_at": at_ms, "withdrawn_at": None, "version": version, "table": table,
            "language": language if isinstance(language, str) and LANG_RE.match(language) else None,
            "quote": quote, "prologue": _public_prologue(prologue),
            "poster": dict(poster) if isinstance(poster, Mapping) else None,
            "graph": public_graph(graph)}


def build_withdrawal(released: dict, at_ms: int) -> dict:
    return {**released, "withdrawn_at": at_ms, "quote": None, "prologue": None, "graph": None}
```

Keep `state_of` unchanged.

- [ ] **Step 9: Pass the new fields in `blocks/release/__init__.py`**

In `on_event`, the accept branch becomes:

```python
        if kind == "accept":
            released = build_release(
                version=payload.get("version"), quote=payload.get("quote"),
                prologue=payload.get("prologue"), table=table,
                poster=payload.get("poster"), at_ms=at_ms,
                language=payload.get("language"), graph=payload.get("graph"))
            if released is None:
                return ()
```

Update the module docstring: the payload now carries `language` and `graph` (ADR 0034), an invalid accept publishes nothing, a second accept replaces the record.

- [ ] **Step 10: Write the contract fixture**

`blocks/release/tests/fixtures/accept-payload.json`:

```json
{"board": {"write-text:scene_state": {"state": "ready", "version": 3, "prologue": "<the prologue of release.input.json>"},
           "poster:01": "<the poster of release.input.json>",
           "words-confirmed": {"confirmed": "<the words of release.input.json>"},
           "graph:wall-themes": "<the themes of release.input.json>"},
 "language": "en",
 "payload": "<every key of release.input.json except at_ms>"}
```

Write real values, not the `<...>` markers: copy them from `release.input.json`. Then add this test to `test_release.py`:

```python
def test_contract_fixture_matches_the_golden_input():
    fx = json.loads((Path(__file__).parent / "fixtures" / "accept-payload.json").read_text(encoding="utf-8"))
    case = _load("release.input.json")
    assert fx["payload"] == {k: v for k, v in case.items() if k != "at_ms"}
    assert fx["board"]["write-text:scene_state"]["prologue"] == case["prologue"]
    assert fx["board"]["words-confirmed"]["confirmed"] == case["graph"]["words"]
    assert fx["board"]["graph:wall-themes"] == case["graph"]["themes"]
```

(`json` and `Path` are already imported in the file; add an import if not.)

- [ ] **Step 11: Run, expect a pass**

Run: `python3 -m pytest -q blocks/release tests/test_import_boundaries.py`
Expected: all pass.

- [ ] **Step 12: Commit**

Run: `git add blocks/release tests/golden/release`
Run: `git commit -s -m "feat(release): record v2 with the structured prologue, language and public graph (#381)" -m "Reason: the guest view must show roles, the ending and the thought map from the release record alone (ADR 0034)."`

---

### Task 3: Wording (surface default + instance override) and the example instance content

**Files:**
- Create: `surfaces/guest_view/strings.json`, `surfaces/guest_view/strings.py`, `surfaces/guest_view/tests/test_strings.py`
- Create: `instances/example-workshop/content/guest-view/strings.json`, `instances/example-workshop/content/guest-view/landing.json`
- Modify (append): `instances/example-workshop/instance.toml`, a new section at the end:
  ```toml
  [blocks.release]
  target = "guest-view"
  ```

**Interfaces:**
- Produces: `KEYS: tuple[str, ...]`, `class Strings` with `Strings(instance_root: Path | None)` and `.for_language(language: str) -> dict[str, str]` (every key present; re-reads the instance file when its mtime changes; keeps the last good copy when it is broken).

Mutants: an instance value is ignored; the `de` page falls back to `en` before the `de` default; a broken instance file raises; a key missing from the default.

- [ ] **Step 1: Write `surfaces/guest_view/strings.json`**

Two objects, `"en"` and `"de"`, each with exactly these keys and values.

`en`:
- `table` = `"Table {nn}"`
- `story_heading` = `"Prologue"`
- `back` = `"Back"`
- `poster_pending` = `"Poster still coming"`
- `save` = `"Save as text"`
- `txt_heading` = `"Table {nn} – prologue"`
- `txt_poster_title` = `"Poster title: {title}"`
- `txt_footer` = `""`
- `results_kicker` = `""`
- `results_title` = `"Prologues from the Workshop"`
- `results_intro` = `"Every table listened, talked and wrote the opening of a play. Here are the prologues the groups released, each with its poster. Tap a poster to read the prologue."`
- `results_open` = `"Read the prologue"`
- `results_back` = `"All posters"`
- `results_prev` = `"Previous poster"`
- `results_next` = `"Next poster"`
- `results_empty` = `"No prologue has been released yet."`
- `results_graph` = `"Thought map"`
- `results_graph_intro` = `"The terms this group collected on the wall, and the themes it grouped them into."`
- `results_graph_empty` = `"No terms are stored for this group."`
- `results_graph_hint` = `"Drag to pan, pinch or scroll to zoom, double-tap to reset."`
- `results_prologue` = `"Prologue"`
- `results_footer` = `""`

`de`: the same keys, values as `original:app_strings.json:2-34`, with every venue/event value (`txt_footer`, `results_kicker`, `results_footer`) set to `""`.

- [ ] **Step 2: Write the failing tests** `surfaces/guest_view/tests/test_strings.py`

```python
"""Guest view wording: surface default, instance override per language (issue #381)."""
from __future__ import annotations

import json
import os

from surfaces.guest_view.strings import KEYS, Strings


def _instance(tmp_path, data):
    d = tmp_path / "content" / "guest-view"
    d.mkdir(parents=True)
    (d / "strings.json").write_text(json.dumps(data), encoding="utf-8")
    return tmp_path


def test_default_has_every_key_in_both_languages():
    s = Strings(None)
    for lang in ("en", "de"):
        assert set(s.for_language(lang)) == set(KEYS)


def test_instance_value_wins_for_its_language(tmp_path):
    s = Strings(_instance(tmp_path, {"en": {"results_kicker": "Example Fair · 1 March"}}))
    assert s.for_language("en")["results_kicker"] == "Example Fair · 1 March"
    assert s.for_language("de")["results_kicker"] == ""


def test_missing_language_key_falls_back_to_default_of_that_language(tmp_path):
    s = Strings(_instance(tmp_path, {"en": {"table": "Desk {nn}"}}))
    assert s.for_language("de")["table"] == "Tisch {nn}"


def test_unknown_language_falls_back_to_english():
    assert Strings(None).for_language("bg")["results_open"] == "Read the prologue"


def test_broken_instance_file_keeps_last_good(tmp_path):
    root = _instance(tmp_path, {"en": {"results_title": "One"}})
    s = Strings(root)
    assert s.for_language("en")["results_title"] == "One"
    f = root / "content" / "guest-view" / "strings.json"
    f.write_text("{broken", encoding="utf-8")
    os.utime(f, (1, 1))
    assert s.for_language("en")["results_title"] == "One"


def test_instance_edit_is_read_without_restart(tmp_path):
    root = _instance(tmp_path, {"en": {"results_title": "One"}})
    s = Strings(root)
    s.for_language("en")
    f = root / "content" / "guest-view" / "strings.json"
    f.write_text(json.dumps({"en": {"results_title": "Two"}}), encoding="utf-8")
    os.utime(f, (2, 2))
    assert s.for_language("en")["results_title"] == "Two"
```

- [ ] **Step 3: Run, expect failure**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_strings.py`
Expected: FAIL, `ModuleNotFoundError`.

- [ ] **Step 4: Implement `surfaces/guest_view/strings.py`**

```python
# CoThinker — surfaces/guest_view/strings.py: the guest view's wording (issue #381)
# <copyright line: copy it verbatim from blocks/release/logic.py>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Wording of the results pages: `strings.json` next to this file is the neutral
default (no venue or event word); an instance overrides any key per language in
`content/guest-view/strings.json`. The instance file is re-read when it changes and a
broken edit keeps the last good copy, as the previous results server did."""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent / "strings.json"
DEFAULT = json.loads(DEFAULT_PATH.read_text(encoding="utf-8"))
KEYS = tuple(DEFAULT["en"])
INSTANCE_REL = Path("content") / "guest-view" / "strings.json"


class Strings:
    def __init__(self, instance_root: Path | None) -> None:
        self._path = Path(instance_root) / INSTANCE_REL if instance_root else None
        self._mtime: float | None = None
        self._good: dict = {}

    def _instance(self) -> dict:
        if self._path is None:
            return {}
        try:
            mtime = self._path.stat().st_mtime
        except OSError:
            return self._good
        if mtime != self._mtime:
            self._mtime = mtime
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._good = data
            except (OSError, ValueError):
                pass
        return self._good

    def for_language(self, language: str) -> dict[str, str]:
        base = DEFAULT.get(language) or DEFAULT["en"]
        own = self._instance().get(language)
        own = own if isinstance(own, dict) else {}
        return {k: own[k] if isinstance(own.get(k), str) else base.get(k, DEFAULT["en"][k])
                for k in KEYS}
```

- [ ] **Step 5: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_strings.py`
Expected: `6 passed`.

- [ ] **Step 6: Example instance content (invented wording only)**

`instances/example-workshop/content/guest-view/strings.json`:

```json
{"en": {"results_kicker": "Example Workshop · 1 March",
        "results_footer": "An example workshop, 1 March.",
        "txt_footer": "From the example workshop, 1 March."},
 "de": {"results_kicker": "Beispiel-Workshop · 1. März",
        "results_footer": "Ein Beispiel-Workshop, 1. März.",
        "txt_footer": "Aus dem Beispiel-Workshop, 1. März."}}
```

`instances/example-workshop/content/guest-view/landing.json` (the shape `landing.py` reads in Task 8):

```json
{"lang": "en",
 "title_tag": "Example Workshop",
 "kicker": "Example Workshop · 1 March",
 "title": "The Harbour of Tomorrow",
 "sub": ["Laboratory", "“Listening Rooms”", "Sat 1 March, 14:00"],
 "paragraphs": ["Five people, five roles, one table: you interview each other about a harbour ten years from now.",
                "CoThinker listens in, sorts what is said and shows where the group agrees and where it clashes.",
                "Please bring a smartphone with a working microphone."],
 "photo": null,
 "footer": ["Example Collective"]}
```

- [ ] **Step 7: Commit**

Run: `git add surfaces/guest_view/strings.json surfaces/guest_view/strings.py surfaces/guest_view/tests/test_strings.py instances/example-workshop`
Run: `git commit -s -m "feat(guest-view): wording from a neutral default and instance content (#381)" -m "Reason: venue and event words move to instance content; the pages keep the previous key set."`

---

### Task 4: Entries and the phase rule

**Files:**
- Create: `surfaces/guest_view/entries.py`, `surfaces/guest_view/tests/test_entries.py`

**Interfaces:**
- Consumes: the record v2 (Task 2) as `release:<nn>` intent payload `{"target", "released"}`.
- Produces:
  - `entries(intents: Sequence[ViewIntent]) -> list[dict]`. Each entry has keys `table`, `version`, `language`, `narration`, `lines`, `ending`, `poster` (`None` or `{"title", "titled": True, "served", "width", "height", "version"}`), `graph`.
  - `served_name(table: str, version) -> str`, giving `tisch-NN-vV-titled.png`.
  - `phase_reached(intents, from_id: str) -> bool`.

Mutants: a withdrawn record shows; a record under `release:02` with `table: "01"` shows as 01; entries are ordered by release time; the phase rule holds without a `phase:bar`; the phase rule compares ids as strings (`"10" < "8"`); a poster record without `artefact` becomes an entry poster.

- [ ] **Step 1: Write the failing tests**

```python
"""Released records -> guest view entries; the landing switch's phase rule (issue #381)."""
from __future__ import annotations

from blocks.release.logic import build_release, build_withdrawal
from shared.surface import ViewIntent
from surfaces.guest_view.entries import entries, phase_reached, served_name

P = {"narration": "n", "lines": [{"role": "A", "text": "t", "verbatim": []}], "ending": "…"}
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def rel(table, *, poster=True, at=1, intent_table=None):
    poster_rec = {"artefact": f"poster-{table}.png", "title": "T", "w": 768, "h": 1088, "version": 2} if poster else None
    r = build_release(version=2, quote=None, prologue=P, table=table, poster=poster_rec, at_ms=at)
    return ViewIntent(id=f"release:{intent_table or table}", block="release", kind="artefact",
                      audience="room", payload={"target": "guest-view", "released": r})


def bar(current):
    return ViewIntent(id="phase:bar", block="phase", kind="status", audience="room",
                      payload={"current": current, "phases": [{"id": p, "titles": {}} for p in PHASES]})


def test_entries_are_ordered_by_table_not_release_time():
    assert [e["table"] for e in entries([rel("03", at=1), rel("01", at=9)])] == ["01", "03"]


def test_withdrawn_table_is_no_entry():
    w = rel("01")
    w = ViewIntent(id=w.id, block=w.block, kind=w.kind, audience=w.audience,
                   payload={"target": "guest-view", "released": build_withdrawal(w.payload["released"], 5)})
    assert entries([w]) == []


def test_record_under_another_tables_id_is_ignored():
    assert entries([rel("01", intent_table="02")]) == []


def test_entry_poster_is_the_titled_served_file():
    e = entries([rel("01")])[0]
    assert e["poster"]["served"] == served_name("01", 2) == "tisch-01-v2-titled.png"
    assert e["poster"]["titled"] is True


def test_no_poster_is_none():
    assert entries([rel("01", poster=False)])[0]["poster"] is None


def test_phase_rule_needs_a_phase_bar():
    assert phase_reached([], "8") is False


def test_phase_rule_uses_the_phase_order():
    assert phase_reached([bar("9")], "8") is True
    assert phase_reached([bar("8")], "8") is True
    assert phase_reached([bar("7")], "8") is False
    assert phase_reached([bar("0")], "8") is False
```

- [ ] **Step 2: Run, expect failure**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_entries.py`
Expected: FAIL, `ModuleNotFoundError`.

- [ ] **Step 3: Implement `surfaces/guest_view/entries.py`**

```python
# CoThinker — surfaces/guest_view/entries.py: released records -> page entries (issue #381)
# <copyright line: copy it verbatim from blocks/release/logic.py>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Reads only the `release:<nn>` intents (ADR 0034) and `phase:bar`. Same "public"
test as the previous results server: released, not withdrawn, a two-digit table
matching its own intent id, a well-formed prologue. Ordered by table number."""
from __future__ import annotations

import re
from typing import Mapping, Sequence

from shared.surface import ViewIntent

TABLE_RE = re.compile(r"^\d{2}$")


def served_name(table: str, version) -> str:
    return f"tisch-{table}-v{version}-titled.png"


def _poster(table: str, p: object) -> dict | None:
    if not isinstance(p, Mapping) or not isinstance(p.get("artefact"), str) or not p["artefact"]:
        return None
    w, h = p.get("w"), p.get("h")
    ok = lambda v: isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 8192
    title = p.get("title") if isinstance(p.get("title"), str) and p.get("title") else None
    return {"title": title, "titled": True, "version": p.get("version"),
            "served": served_name(table, p.get("version")),
            "width": w if ok(w) else None, "height": h if ok(h) else None}


def entries(intents: Sequence[ViewIntent]) -> list[dict]:
    latest: dict[str, Mapping] = {}
    for i in intents:
        if i.block != "release" or i.kind != "artefact" or not i.id.startswith("release:"):
            continue
        r = i.payload.get("released") if isinstance(i.payload, Mapping) else None
        if isinstance(r, Mapping) and r.get("table") == i.id[len("release:"):]:
            latest[r["table"]] = r
    out = []
    for nn in sorted(latest):
        r = latest[nn]
        p = r.get("prologue")
        if r.get("withdrawn_at") is not None or not TABLE_RE.match(nn) or not isinstance(p, Mapping):
            continue
        out.append({"table": nn, "version": r.get("version"), "language": r.get("language"),
                    "narration": p.get("narration", ""), "lines": list(p.get("lines") or []),
                    "ending": p.get("ending", ""), "poster": _poster(nn, r.get("poster")),
                    "graph": r.get("graph") or {"terms": [], "themes": [], "persons": []}})
    return out


def phase_reached(intents: Sequence[ViewIntent], from_id: str) -> bool:
    bar = next((i.payload for i in intents if i.id == "phase:bar"), None)
    if not isinstance(bar, Mapping):
        return False
    ids = [p.get("id") for p in bar.get("phases") or [] if isinstance(p, Mapping)]
    cur = bar.get("current")
    return cur in ids and from_id in ids and ids.index(cur) >= ids.index(from_id)
```

- [ ] **Step 4: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_entries.py`
Expected: `7 passed`.

- [ ] **Step 5: Commit**

Run: `git add surfaces/guest_view/entries.py surfaces/guest_view/tests/test_entries.py`
Run: `git commit -s -m "feat(guest-view): entries from release records and the phase rule (#381)" -m "Reason: the pages read only the release block's public snapshot and the phase bar."`

---

### Task 5: The overview page

**Files:**
- Create: `surfaces/guest_view/pages.py` (first part), `surfaces/guest_view/tests/test_pages_overview.py`

**Interfaces:**
- Consumes: `entries` (Task 4), the `Strings(...).for_language(...)` dict (Task 3).
- Produces: `render_results_page(entries, s: dict, language: str) -> str`, `render_results_slide(entry, s, index) -> str`, `results_title(entry, s) -> str`, `results_head(title, language, prefix) -> str`.

The port: `original:conference_app.py:411-500`, with these changes:
- `strings[...]` becomes `s[...]`;
- `_results_img` becomes `f"{prefix}plakat/{poster['served']}"`;
- the head links `tokens.css` before `guest_view.css` (instead of `app.css` + `results.css`);
- the script tag becomes `<script src="results.js"></script>`.

Markup, class names, ids, `aria-*`, `loading` eager for the first three slides, the `←`/`→` arrows and the "nav only for more than one entry" rule stay byte-for-byte as the original.

Mutants:
- the carousel without dots;
- the nav rendered for a single entry;
- the CTA dropped;
- the title repeated in the caption of a titled poster;
- the empty text not hidden when entries exist;
- the footer dropped;
- the kicker dropped;
- the slide link not pointing to `tisch/NN/`;
- the placeholder without `story_heading`.

- [ ] **Step 1: Write the failing tests**

```python
"""Overview page /results/ (port of the previous results server's gallery, issue #381)."""
from __future__ import annotations

import re

from surfaces.guest_view.pages import render_results_page
from surfaces.guest_view.strings import Strings

S = Strings(None).for_language("en")


def e(nn, poster=True):
    return {"table": nn, "version": 2, "language": "en", "narration": "n", "lines": [], "ending": "",
            "poster": {"title": "T", "titled": True, "version": 2, "served": f"tisch-{nn}-v2-titled.png",
                       "width": 768, "height": 1088} if poster else None,
            "graph": {"terms": [], "themes": [], "persons": []}}


def page(*es):
    return render_results_page(list(es), S, "en")


def test_header_kicker_title_intro_and_footer():
    html = page()
    for cls, key in (("rg-kicker", "results_kicker"), ("rg-title", "results_title"),
                     ("rg-intro", "results_intro")):
        assert f'class="{cls}">' in html, cls
    assert '<footer class="rg-footer"><p>' in html
    assert S["results_title"] in html and S["results_intro"] in html


def test_empty_text_shown_only_without_entries():
    assert '<p class="rg-empty">' + S["results_empty"] in page()
    assert '<p class="rg-empty" hidden>' in page(e("01"))


def test_one_slide_per_entry_linking_to_its_prologue():
    html = page(e("01"), e("03"))
    assert re.findall(r'<li class="rg-slide" id="t-(\d\d)"', html) == ["01", "03"]
    assert '<a class="rg-link" href="tisch/01/"' in html


def test_cta_on_every_slide():
    assert page(e("01"), e("02")).count('<span class="rg-cap-cta">' + S["results_open"]) == 2


def test_nav_arrows_and_one_dot_per_entry_only_with_more_than_one():
    many = page(e("01"), e("02"), e("03"))
    assert 'class="rg-arrow rg-prev"' in many and 'class="rg-arrow rg-next"' in many
    assert len(re.findall(r'<a class="rg-dot" href="#t-\d\d" data-i="\d"', many)) == 3
    assert "rg-nav" not in page(e("01"))


def test_titled_poster_caption_does_not_repeat_the_title():
    assert "rg-cap-title" not in page(e("01"))


def test_poster_image_is_the_served_file():
    assert 'src="plakat/tisch-01-v2-titled.png"' in page(e("01"))


def test_placeholder_slide_without_poster_shows_table_and_story_heading():
    html = page(e("01", poster=False))
    assert '<span class="rg-ph-table">Table 01</span>' in html
    assert f'<span class="rg-ph-title">{S["story_heading"]}</span>' in html


def test_page_loads_tokens_before_its_css_and_the_carousel_script():
    html = page()
    assert html.index('href="tokens.css"') < html.index('href="guest_view.css"')
    assert '<script src="results.js"></script>' in html
```

- [ ] **Step 2: Run, expect failure**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_pages_overview.py`
Expected: FAIL, `ModuleNotFoundError`.

- [ ] **Step 3: Implement the first part of `surfaces/guest_view/pages.py`**

```python
# CoThinker — surfaces/guest_view/pages.py: the public results pages (issue #381)
# <copyright line: copy it verbatim from blocks/release/logic.py>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Port of the previous results server's page renderers: the overview (poster
carousel), the prologue page, the prologue as text and the thought map page.
Markup, class names and links are kept as they were; every word comes from the
strings dict `s`, every image from the entry's served poster name."""
from __future__ import annotations

import html


def _img(entry: dict, prefix: str) -> str | None:
    p = entry.get("poster")
    return f'{prefix}plakat/{p["served"]}' if p else None


def results_title(entry: dict, s: dict) -> str:
    p = entry.get("poster")
    if p and p.get("title"):
        return p["title"]
    return s["table"].format(nn=entry["table"])


def results_head(title: str, language: str, prefix: str) -> str:
    return f'''<!DOCTYPE html>
<html lang="{html.escape(language)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="{prefix}tokens.css">
<link rel="stylesheet" href="{prefix}guest_view.css">
</head>'''


def render_results_slide(entry: dict, s: dict, index: int) -> str:
    nn = entry["table"]
    poster = entry.get("poster")
    table_label = html.escape(s["table"].format(nn=nn))
    title = html.escape(results_title(entry, s))
    parts = [f'<li class="rg-slide" id="t-{nn}" data-table="{nn}">',
             f'  <a class="rg-link" href="tisch/{nn}/" aria-label="'
             + (f'{title} – {table_label}' if title != table_label else table_label) + '">']
    if poster:
        w = poster.get("width") or 768
        h = poster.get("height") or 1088
        src = html.escape(_img(entry, ""))
        lazy = "eager" if index < 3 else "lazy"
        parts.append(f'    <img class="rg-img" src="{src}" alt="{title}" width="{w}" height="{h}" '
                     f'loading="{lazy}" decoding="async">')
    else:
        parts.append('    <span class="rg-placeholder" role="img" aria-label="' + title + '">'
                     f'<span class="rg-ph-table">{table_label}</span>'
                     f'<span class="rg-ph-title">{html.escape(s["story_heading"])}</span></span>')
    cap = [f'<span class="rg-cap-table">{table_label}</span>']
    if poster and poster.get("title") and not poster.get("titled"):
        cap.append(f'<span class="rg-cap-title">{title}</span>')
    cap.append(f'<span class="rg-cap-cta">{html.escape(s["results_open"])}</span>')
    parts.append(f'    <span class="rg-cap">{"".join(cap)}</span>')
    parts.append("  </a>")
    parts.append("</li>")
    return "\n".join(parts)


def render_results_page(entries: list[dict], s: dict, language: str) -> str:
    slides = [render_results_slide(e, s, i) for i, e in enumerate(entries)]
    dots = "".join(
        f'<a class="rg-dot" href="#t-{e["table"]}" data-i="{i}" '
        f'aria-label="{html.escape(s["table"].format(nn=e["table"]))}"></a>'
        for i, e in enumerate(entries))
    empty_hidden = " hidden" if entries else ""
    nav = ""
    if len(entries) > 1:
        nav = (f'<div class="rg-nav">'
               f'<button type="button" class="rg-arrow rg-prev" aria-label="{html.escape(s["results_prev"])}">'
               f'<span aria-hidden="true">←</span></button>'
               f'<nav class="rg-dots">{dots}</nav>'
               f'<button type="button" class="rg-arrow rg-next" aria-label="{html.escape(s["results_next"])}">'
               f'<span aria-hidden="true">→</span></button></div>')
    return f'''{results_head(s["results_title"], language, "")}
<body class="rg-gallery">
<header class="rg-header">
<p class="rg-kicker">{html.escape(s["results_kicker"])}</p>
<h1 class="rg-title">{html.escape(s["results_title"])}</h1>
<p class="rg-intro">{html.escape(s["results_intro"])}</p>
</header>
<main class="rg-main">
<ul class="rg-track" id="rg-track" tabindex="0" aria-label="{html.escape(s["results_title"])}">
{"".join(x + chr(10) for x in slides)}</ul>
{nav}
<p class="rg-empty"{empty_hidden}>{html.escape(s["results_empty"])}</p>
</main>
<footer class="rg-footer"><p>{html.escape(s["results_footer"])}</p></footer>
<script src="results.js"></script>
</body>
</html>
'''
```

- [ ] **Step 4: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_pages_overview.py`
Expected: `9 passed`.

- [ ] **Step 5: Commit**

Run: `git add surfaces/guest_view/pages.py surfaces/guest_view/tests/test_pages_overview.py`
Run: `git commit -s -m "feat(guest-view): overview page with carousel markup, ported 1:1 (#381)" -m "Reason: the overview is the previous gallery page; only data, wording and look sources change."`

---

### Task 6: The prologue page and the text file

**Files:**
- Modify: `surfaces/guest_view/pages.py` (append)
- Create: `surfaces/guest_view/tests/test_pages_prologue.py`

**Interfaces:**
- Produces: `wrap_verbatim(text, ranges) -> str`, `render_entry(entry, s, page_language, link_prefix, img_src) -> str`, `render_results_prologue_page(entry, s, language) -> str`, `render_text(entry, s) -> str`.

The port: `original:conference_app.py:247-331` and `:503-527`. Changes:
- `fingerprint`/`data-fp` is dropped: it only fed the token page's polling (G5);
- `strings` becomes `s`;
- the head prefix stays `../../`;
- the image comes from `_img(entry, "../../")`.

Mutants:
- the role prefix dropped from a line;
- the ending dropped;
- the verbatim span not wrapped;
- overlapping verbatim ranges both wrapped;
- the top nav without the "Thought map" link;
- the bottom "All posters" dropped;
- "All posters" not linking to `../../#t-NN`;
- `rg-titled` missing on a titled poster;
- the h1 not using the poster title;
- the save link missing;
- the text file missing role lines.

- [ ] **Step 1: Write the failing tests**

```python
"""Prologue page /results/tisch/NN/ and its text file (issue #381)."""
from __future__ import annotations

from surfaces.guest_view.pages import render_results_prologue_page, render_text, wrap_verbatim
from surfaces.guest_view.strings import Strings

S = Strings(None).for_language("en")
E = {"table": "01", "version": 2, "language": "en", "narration": "At dawn.",
     "lines": [{"role": "KEEPER", "text": "Someone will come.", "verbatim": [[0, 7]]},
               {"role": "WEAVER", "text": "We wait.", "verbatim": []}],
     "ending": "…",
     "poster": {"title": "Harbour", "titled": True, "version": 2, "served": "tisch-01-v2-titled.png",
                "width": 768, "height": 1088},
     "graph": {"terms": [], "themes": [], "persons": []}}


def page(entry=E):
    return render_results_prologue_page(entry, S, "en")


def test_every_line_has_its_role_prefix():
    html = page()
    assert '<p class="app-line"><span class="app-role">KEEPER:</span> ' in html
    assert '<span class="app-role">WEAVER:</span> We wait.</p>' in html


def test_narration_and_ending():
    assert '<p class="app-narration">At dawn.</p>' in page()
    assert '<p class="app-ending">…</p>' in page()


def test_verbatim_range_is_wrapped_and_overlaps_are_skipped():
    assert wrap_verbatim("Someone will", [[0, 7]]) == '<span class="app-verbatim">Someone</span> will'
    assert wrap_verbatim("abcdef", [[0, 4], [2, 6]]) == '<span class="app-verbatim">abcd</span>ef'


def test_top_nav_back_to_posters_and_to_the_thought_map():
    html = page()
    assert '<a class="rg-back" href="../../#t-01">← All posters</a>' in html
    assert '<a class="rg-back rg-graph-link" href="graph/">Thought map →</a>' in html


def test_bottom_nav_and_footer():
    html = page()
    assert html.count('href="../../#t-01"') == 2
    assert '<footer class="rg-footer">' in html


def test_heading_is_the_poster_title_and_kicker_names_table_and_story():
    html = page()
    assert '<h1 class="rg-ptitle">Harbour</h1>' in html
    assert '<p class="rg-kicker">Table 01 · Prologue</p>' in html


def test_titled_poster_marks_the_body():
    assert '<body class="rg-prologue rg-titled">' in page()
    assert '<body class="rg-prologue">' in page({**E, "poster": None})


def test_poster_pending_placeholder():
    assert 'class="app-poster-placeholder" role="img" aria-label="Poster still coming"' in page({**E, "poster": None})


def test_save_link_points_to_the_text_file():
    assert '<p class="app-actions"><a href="../01.txt" download>Save as text</a></p>' in page()


def test_text_file_has_heading_narration_role_lines_ending_title_footer():
    txt = render_text(E, S)
    assert txt.splitlines()[:3] == ["Table 01 – prologue", "", "At dawn."]
    assert "KEEPER: Someone will come." in txt and txt.rstrip().endswith(S["txt_footer"])
    assert "Poster title: Harbour" in txt
```

- [ ] **Step 2: Run, expect failure**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_pages_prologue.py`
Expected: FAIL, `ImportError: cannot import name 'render_results_prologue_page'`.

- [ ] **Step 3: Append to `pages.py`**

```python
def wrap_verbatim(text: str, ranges) -> str:
    valid = []
    for r in ranges or []:
        if isinstance(r, list) and len(r) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in r):
            a, b = r
            if 0 <= a < b <= len(text):
                valid.append((a, b))
    valid.sort()
    accepted, last_end = [], -1
    for a, b in valid:
        if a >= last_end:
            accepted.append((a, b))
            last_end = b
    out, pos = [], 0
    for a, b in accepted:
        out.append(html.escape(text[pos:a]))
        out.append('<span class="app-verbatim">' + html.escape(text[a:b]) + "</span>")
        pos = b
    out.append(html.escape(text[pos:]))
    return "".join(out)


def render_entry(entry: dict, s: dict, page_language: str, link_prefix: str, img_src: str | None) -> str:
    nn = entry["table"]
    lang = html.escape(entry.get("language") or page_language)
    table_label = html.escape(s["table"].format(nn=nn))
    poster = entry.get("poster")
    parts = [f'<article class="app-entry" id="tisch-{nn}" data-table="{nn}" lang="{lang}">',
             '  <figure class="app-poster">']
    if poster:
        alt = html.escape(poster.get("title") or s["table"].format(nn=nn))
        parts.append(f'    <img class="app-poster-img" src="{html.escape(img_src)}" alt="{alt}" loading="lazy">')
    else:
        pending = html.escape(s["poster_pending"])
        parts.append(f'    <div class="app-poster-placeholder" role="img" aria-label="{pending}"></div>')
    parts.append("  </figure>")
    cap = [f'<span class="app-card-table">{table_label}</span>']
    if poster and poster.get("title"):
        cap.append(f'<span class="app-card-title">{html.escape(poster["title"])}</span>')
    parts.append(f'  <figcaption class="app-card-cap">{"".join(cap)}</figcaption>')
    parts.append('  <div class="app-story">')
    parts.append(f'    <p class="app-story-kicker">{table_label}</p>')
    parts.append(f'    <h2 class="app-story-heading">{html.escape(s["story_heading"])}</h2>')
    parts.append(f'    <p class="app-narration">{wrap_verbatim(entry["narration"], None)}</p>')
    for ln in entry["lines"]:
        parts.append(f'    <p class="app-line"><span class="app-role">{html.escape(ln["role"])}:</span> '
                     f'{wrap_verbatim(ln["text"], ln.get("verbatim"))}</p>')
    parts.append(f'    <p class="app-ending">{wrap_verbatim(entry["ending"], None)}</p>')
    parts.append(f'    <p class="app-actions"><a href="{link_prefix}{nn}.txt" download>{html.escape(s["save"])}</a></p>')
    parts.append(f'    <button type="button" class="app-back" data-action="back">{html.escape(s["back"])}</button>')
    parts.append("  </div>")
    parts.append("</article>")
    return "\n".join(parts)


def render_results_prologue_page(entry: dict, s: dict, language: str) -> str:
    nn = entry["table"]
    article = render_entry(entry, s, language, link_prefix="../", img_src=_img(entry, "../../"))
    title = results_title(entry, s)
    poster = entry.get("poster")
    cls = " rg-titled" if poster and poster.get("titled") else ""
    back = html.escape(s["results_back"])
    head = results_head(f'{title} – {s["results_title"]}', language, "../../")
    return f'''{head}
<body class="rg-prologue{cls}">
<nav class="rg-top"><a class="rg-back" href="../../#t-{nn}">← {back}</a>
<a class="rg-back rg-graph-link" href="graph/">{html.escape(s["results_graph"])} →</a></nav>
<header class="rg-pheader">
<p class="rg-kicker">{html.escape(s["table"].format(nn=nn))} · {html.escape(s["story_heading"])}</p>
<h1 class="rg-ptitle">{html.escape(title)}</h1>
</header>
<main id="entries" data-mode="single">
{article}
</main>
<nav class="rg-bottom"><a class="rg-back" href="../../#t-{nn}">← {back}</a></nav>
<footer class="rg-footer"><p>{html.escape(s["results_footer"])}</p></footer>
</body>
</html>
'''


def render_text(entry: dict, s: dict) -> str:
    nn = entry["table"]
    parts = [s["txt_heading"].format(nn=nn), "", entry["narration"], ""]
    parts.extend(f'{ln["role"]}: {ln["text"]}' for ln in entry["lines"])
    parts.append("")
    parts.append(entry["ending"])
    poster = entry.get("poster")
    if poster and poster.get("title"):
        parts.append("")
        parts.append(s["txt_poster_title"].format(title=poster["title"]))
    parts.append("")
    parts.append(s["txt_footer"])
    return "\n".join(parts) + "\n"
```

- [ ] **Step 4: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_pages_prologue.py`
Expected: `10 passed`.

- [ ] **Step 5: Commit**

Run: `git add surfaces/guest_view/pages.py surfaces/guest_view/tests/test_pages_prologue.py`
Run: `git commit -s -m "feat(guest-view): prologue page with speaker roles, ending and text file (#381)" -m "Reason: the full prologue with roles was missing from the guest view."`

---

### Task 7: The thought map (layout, SVG, page)

**Files:**
- Create: `surfaces/guest_view/graph_svg.py`, `surfaces/guest_view/tests/test_graph_page.py`
- Modify: `surfaces/guest_view/pages.py` (append `render_results_graph_page`)

**Interfaces:**
- Consumes: `entry["graph"]` (`terms`, `themes`, `persons`) from Task 4.
- Produces:
  - `render_svg(graph: dict, title: str, icon: Callable[[int], str | None]) -> str`. `icon(seat)` returns the inner SVG text of the seat's object icon, or None.
  - `layout(graph) -> dict`.
  - `render_results_graph_page(entry, s, language, icon) -> str`.

Port `original:results_graph.py:152-431` (constants, `_font`, `_text_w`, `_pill_w`, `_ring`, `_deoverlap`, `_clusters`, `_perimeter`, `layout`, `_f`, `_symbol`, `render_svg`) unchanged, with exactly these changes:

1. Delete `ROLE_COLORS` and `ICON_DIR`.
2. `_symbol(seat, x, y, icon)` writes `<circle class="tg-seat tg-seat-{seat}" ...>` without `fill`, `stroke` or `stroke-width` attributes; CSS colours it. The icon text comes from `icon(seat)` instead of reading a file. Its `#000` becomes `currentColor`, and the CSS sets `color` to the token ink.
3. The person edge drops its `stroke="..."` attribute and gains the class `tg-seat-{n}`.
4. `data["terms"]` items use `persons` (always present in the v2 record).
5. Keep `SYMBOL_VISIBLE_BBOX` and the viewBox math.

`render_results_graph_page` ports `original:conference_app.py:530-563`:
- the data is `entry["graph"]`, not `results_graph.graph_data(run, nn)`;
- the head prefix is `../../../`;
- the script tag is `<script src="../../../results-graph.js"></script>`.

Mutants:
- the graph page without themes when themes exist;
- a term→theme edge dropped;
- the hub edge drawn when there are no themes (the original draws hub edges only when a hub exists, i.e. with themes);
- a seat symbol carrying a literal colour;
- the empty text not shown without terms;
- the hint dropped;
- "← Prologue" not linking to `../`;
- the kicker without the poster title;
- the layout not deterministic.

- [ ] **Step 1: Write the failing tests**

```python
"""Thought map page /results/tisch/NN/graph/ (issue #381)."""
from __future__ import annotations

import re

from surfaces.guest_view.graph_svg import render_svg
from surfaces.guest_view.pages import render_results_graph_page
from surfaces.guest_view.strings import Strings

S = Strings(None).for_language("en")
T = [{"id": "t:a", "label": "Lantern", "weight": 3, "persons": ["P1"]},
     {"id": "t:b", "label": "Bell", "weight": 1, "persons": ["P2"]},
     {"id": "t:c", "label": "Rope", "weight": 1, "persons": []}]
G = {"terms": T, "themes": [{"id": "th0", "name": "Light", "term_ids": ["t:a", "t:b"]}], "persons": ["P1", "P2"]}
E = {"table": "01", "version": 2, "language": "en", "narration": "", "lines": [], "ending": "",
     "poster": {"title": "Harbour", "titled": True, "version": 2, "served": "x", "width": 1, "height": 1},
     "graph": G}
NO_ICON = lambda seat: None


def page(entry=E):
    return render_results_graph_page(entry, S, "en", NO_ICON)


def test_themes_terms_and_edges_are_drawn():
    svg = render_svg(G, "map", NO_ICON)
    assert '<g class="tg-node tg-theme tg-c0" data-id="th0"' in svg and ">Light</text>" in svg
    assert len(re.findall(r'class="tg-edge tg-c0" data-a="t:[ab]" data-b="th0"', svg)) == 2
    assert 'data-a="t:c" data-b="hub"' in svg


def test_without_themes_terms_and_seats_still_draw_and_no_hub():
    svg = render_svg({**G, "themes": []}, "map", NO_ICON)
    assert ">Rope</text>" in svg and "tg-theme" not in svg and "tg-hub" not in svg
    assert 'class="tg-node tg-person" data-id="pe1"' in svg


def test_seat_symbols_carry_classes_not_colours():
    svg = render_svg(G, "map", NO_ICON)
    assert 'class="tg-seat tg-seat-1"' in svg and 'class="tg-edge tg-edge-person tg-seat-2"' in svg
    assert not re.search(r'(fill|stroke)="#', svg)


def test_layout_is_deterministic():
    assert render_svg(G, "map", NO_ICON) == render_svg(G, "map", NO_ICON)


def test_page_nav_kicker_heading_intro_hint_footer():
    html = page()
    assert '<a class="rg-back" href="../">← Prologue</a>' in html
    assert '<a class="rg-back" href="../../../#t-01">All posters</a>' in html
    assert '<p class="rg-kicker">Table 01 · Harbour</p>' in html
    assert '<h1 class="rg-ptitle">Thought map</h1>' in html
    assert S["results_graph_intro"] in html and S["results_graph_hint"] in html
    assert '<footer class="rg-footer">' in html and 'src="../../../results-graph.js"' in html


def test_page_without_terms_shows_the_empty_text():
    html = page({**E, "graph": {"terms": [], "themes": [], "persons": []}})
    assert '<p class="rg-empty tg-empty">' + S["results_graph_empty"] in html
    assert "tg-svg" not in html


def test_kicker_is_only_the_table_without_a_poster_title():
    assert '<p class="rg-kicker">Table 01</p>' in page({**E, "poster": None})
```

- [ ] **Step 2: Run, expect failure**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_graph_page.py`
Expected: FAIL, `ModuleNotFoundError: surfaces.guest_view.graph_svg`.

- [ ] **Step 3: Write `graph_svg.py`** as the port described above. Give the file the license header and a docstring: "Layout and inline SVG of one table's thought map, ported from the previous results graph; colours are CSS classes only (tokens, CSP style-src 'self')."

- [ ] **Step 4: Append `render_results_graph_page` to `pages.py`**

```python
def render_results_graph_page(entry: dict, s: dict, language: str, icon) -> str:
    from .graph_svg import render_svg
    nn = entry["table"]
    data = entry.get("graph") or {"terms": [], "themes": [], "persons": []}
    label = s["results_graph"]
    table = s["table"].format(nn=nn)
    title = results_title(entry, s)
    kicker = table if title == table else f"{table} · {title}"
    head = results_head(f'{label} – {title} – {s["results_title"]}', language, "../../../")
    if data.get("terms"):
        svg = render_svg(data, f"{label} – {table}", icon)
        body = (f'<div class="tg-frame" id="tg-frame">{svg}</div>'
                f'<p class="tg-hint">{html.escape(s["results_graph_hint"])}</p>')
    else:
        body = f'<p class="rg-empty tg-empty">{html.escape(s["results_graph_empty"])}</p>'
    return f'''{head}
<body class="rg-prologue rg-graph">
<nav class="rg-top"><a class="rg-back" href="../">← {html.escape(s["results_prologue"])}</a>
<a class="rg-back" href="../../../#t-{nn}">{html.escape(s["results_back"])}</a></nav>
<header class="rg-pheader">
<p class="rg-kicker">{html.escape(kicker)}</p>
<h1 class="rg-ptitle">{html.escape(label)}</h1>
<p class="rg-intro tg-intro">{html.escape(s["results_graph_intro"])}</p>
</header>
<main class="tg-main">
{body}
</main>
<footer class="rg-footer"><p>{html.escape(s["results_footer"])}</p></footer>
<script src="../../../results-graph.js"></script>
</body>
</html>
'''
```

Move the `render_svg` import to the top of the module once `graph_svg.py` exists; the local import above is only there so the snippet stands alone.

- [ ] **Step 5: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_graph_page.py`
Expected: `7 passed`.

- [ ] **Step 6: Commit**

Run: `git add surfaces/guest_view/graph_svg.py surfaces/guest_view/pages.py surfaces/guest_view/tests/test_graph_page.py`
Run: `git commit -s -m "feat(guest-view): thought map page per table, ported layout and SVG (#381)" -m "Reason: the terms and themes a group collected were not shown anywhere for guests."`

---

### Task 8: The landing page

**Files:**
- Create: `surfaces/guest_view/landing.py`, `surfaces/guest_view/tests/test_landing.py`

**Interfaces:**
- Produces:
  - `load_landing(instance_root: Path | None) -> dict | None`: None when there is no `content/guest-view/landing.json` or it is not an object;
  - `render_landing(data: dict) -> str`;
  - `landing_photo(instance_root, name) -> Path | None`: only the exact `photo.file` name.

Port `original:landing-index.html:1-49`. The markup stays as the original (`header` > `p.kicker`, `h1`, `p.sub` with `<br>` between the lines; `main.text` > `p` per paragraph; `figure` > `img` with width/height/alt; `footer` > one `span` per line). The page gets `body class="lp"`. The inline `<style>` goes away (G8): the page links `/results/tokens.css` and `/results/guest_view.css`, and its rules live in `guest_view.css` under `.lp` (Task 10).

Mutants:
- a venue word hard-coded in `landing.py`;
- the footer lines joined into one span;
- the photo rendered without alt text;
- the sub-heading lines not separated;
- a `photo.file` with `/` served.

- [ ] **Step 1: Write the failing tests**

```python
"""Landing page from instance content (issue #381)."""
from __future__ import annotations

import json
from pathlib import Path

from surfaces.guest_view import landing

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"


def test_example_instance_landing_renders_its_content():
    data = landing.load_landing(EXAMPLE)
    html = landing.render_landing(data)
    assert f'<p class="kicker">{data["kicker"]}</p>' in html
    assert f"<h1>{data['title']}</h1>" in html
    assert '<p class="sub">' + "<br>".join(data["sub"]) + "</p>" in html
    assert html.count("<main class=\"text\">") == 1
    assert all(f"<p>{p}</p>" in html for p in data["paragraphs"])
    assert "".join(f"<span>{x}</span>" for x in data["footer"]) in html


def test_no_word_of_the_page_lives_in_the_module():
    src = (REPO / "surfaces" / "guest_view" / "landing.py").read_text(encoding="utf-8")
    data = landing.load_landing(EXAMPLE)
    for word in (data["title"], data["kicker"], data["footer"][0]):
        assert word not in src


def test_photo_with_alt_and_size(tmp_path):
    d = tmp_path / "content" / "guest-view"
    d.mkdir(parents=True)
    (d / "landing.json").write_text(json.dumps({**json.loads((EXAMPLE / "content" / "guest-view" / "landing.json").read_text()),
                                                "photo": {"file": "room.jpg", "width": 1600, "height": 889, "alt": "The room"}}))
    (d / "room.jpg").write_bytes(b"jpg")
    html = landing.render_landing(landing.load_landing(tmp_path))
    assert '<figure><img src="room.jpg" width="1600" height="889" alt="The room"></figure>' in html
    assert landing.landing_photo(tmp_path, "room.jpg") == d / "room.jpg"
    assert landing.landing_photo(tmp_path, "../room.jpg") is None
    assert landing.landing_photo(tmp_path, "other.jpg") is None


def test_no_landing_content_is_none(tmp_path):
    assert landing.load_landing(tmp_path) is None
    assert landing.load_landing(None) is None


def test_landing_links_token_css_before_page_css():
    html = landing.render_landing(landing.load_landing(EXAMPLE))
    assert html.index('href="/results/tokens.css"') < html.index('href="/results/guest_view.css"')
    assert "<style" not in html
```

- [ ] **Step 2: Run, expect failure**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_landing.py`
Expected: FAIL, `ImportError`.

- [ ] **Step 3: Implement `landing.py`**

```python
# CoThinker — surfaces/guest_view/landing.py: the landing page before the results (issue #381)
# <copyright line: copy it verbatim from blocks/release/logic.py>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The landing page `/` shows until the feedback phase (port of the previous static
landing page). Every word and the photo are instance content
(`content/guest-view/landing.json` + the photo file next to it); this module only
carries the page's structure."""
from __future__ import annotations

import html
import json
from pathlib import Path

REL = Path("content") / "guest-view"


def load_landing(instance_root: Path | None) -> dict | None:
    if instance_root is None:
        return None
    try:
        data = json.loads((Path(instance_root) / REL / "landing.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def landing_photo(instance_root: Path | None, name: str) -> Path | None:
    data = load_landing(instance_root)
    photo = data.get("photo") if data else None
    if not isinstance(photo, dict) or photo.get("file") != name or "/" in name or name.startswith("."):
        return None
    path = Path(instance_root) / REL / name
    return path if path.is_file() else None


def render_landing(data: dict) -> str:
    e = html.escape
    sub = "<br>".join(e(x) for x in data.get("sub") or [])
    paras = "\n".join(f"<p>{e(p)}</p>" for p in data.get("paragraphs") or [])
    photo = data.get("photo")
    fig = ""
    if isinstance(photo, dict) and photo.get("file"):
        fig = (f'<figure><img src="{e(photo["file"])}" width="{int(photo.get("width") or 0)}" '
               f'height="{int(photo.get("height") or 0)}" alt="{e(photo.get("alt") or "")}"></figure>')
    foot = "".join(f"<span>{e(x)}</span>" for x in data.get("footer") or [])
    return f'''<!DOCTYPE html>
<html lang="{e(data.get("lang") or "en")}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{e(data.get("title_tag") or "")}</title>
<link rel="stylesheet" href="/results/tokens.css">
<link rel="stylesheet" href="/results/guest_view.css">
</head>
<body class="lp">
<header>
<p class="kicker">{e(data.get("kicker") or "")}</p>
<h1>{e(data.get("title") or "")}</h1>
<p class="sub">{sub}</p>
</header>
<main class="text">
{paras}
</main>
{fig}
<footer>{foot}</footer>
</body>
</html>
'''
```

The original wraps one sub line in a no-wrap span (`.nw`). Port it as data, not code: a `sub` item may itself be the list `["text", "nowrap"]`, which renders as `<span class="nw">text</span>`. Add a test for that, and add the branch `e(x) if isinstance(x, str) else f'<span class="nw">{e(x[0])}</span>'` in `sub`.

- [ ] **Step 4: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_landing.py`
Expected: `6 passed` (with the no-wrap test).

- [ ] **Step 5: Commit**

Run: `git add surfaces/guest_view/landing.py surfaces/guest_view/tests/test_landing.py`
Run: `git commit -s -m "feat(guest-view): landing page from instance content (#381)" -m "Reason: the event intro before any release was missing; its words belong to the instance."`

---

### Task 9: Router, room source, fixture source, launcher

**Files:**
- Rewrite: `surfaces/guest_view/app.py`, `surfaces/guest_view/__init__.py`
- Create: `surfaces/guest_view/room_source.py`, `surfaces/guest_view/fixture.py`, `surfaces/guest_view/__main__.py`, `surfaces/guest_view/tests/test_routes.py`, `surfaces/guest_view/tests/test_room_source.py`

**Interfaces:**
- Consumes: Tasks 3-8.
- Produces:
  - `create_router(source: Callable[[], Sequence[ViewIntent]], *, instance_root: Path | None = None, language: str = "en", poster_source: Callable[[str], bytes | None] = lambda nn: None, icon_dir: Path | None = None, results_from_phase: str = "8", frame_ancestors: str = "'none'") -> APIRouter`;
  - `GuestViewSurface` (`name = "guest_view"`, `kinds = frozenset({"artefact", "status"})`, `render(intents) -> str` = the overview HTML with English defaults, `actions()` empty);
  - `room_intents(room) -> list[ViewIntent]`;
  - `fixture.load(path: Path, phase: str | None = None) -> tuple[Callable[[], list[ViewIntent]], Callable[[str], bytes | None]]`.

Fixture file format (JSON):

```json
{"language": "en", "phase": "5",
 "phases": ["0","0b","1","1b","2","3","4","5","6","7","8","9"],
 "releases": [<record v2>, ...],
 "posters": {"01": "posters/poster-01.png"}}
```

`releases` are records as `build_release` returns them. Poster paths are relative to the fixture file. `phase` may be overridden by the `phase` argument.

Routes and headers are as spec §4.4. The icon for seat K comes from `icon_dir / f"icon-object-{K-1}.svg"`. Read the inner SVG; if the file is missing, the icon is None (disc only).

Mutants:
- the redirect without the "at least one entry" condition;
- the redirect without the phase condition;
- the prologue page served for a withdrawn table;
- the poster served for a stale version;
- the `.txt` without `Content-Disposition`;
- a POST answered 200;
- the CSP header missing;
- `/results` not redirected to `/results/`;
- a static name outside the allow-list served;
- the room source passing a `release:02` intent from table 01's board.

- [ ] **Step 1: Write the failing route tests** `surfaces/guest_view/tests/test_routes.py`

```python
"""Guest view routes (spec §4.4), through FastAPI's TestClient (issue #381)."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from blocks.release.logic import build_release, build_withdrawal
from shared.surface import ViewIntent
from surfaces.guest_view.app import create_router

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]
P = {"narration": "n", "lines": [{"role": "A", "text": "t", "verbatim": []}], "ending": ""}


def rec(nn, withdrawn=False):
    r = build_release(version=2, quote=None, prologue=P, table=nn, at_ms=1,
                      poster={"artefact": "p.png", "title": "T", "w": 1, "h": 1, "version": 2})
    return build_withdrawal(r, 2) if withdrawn else r


def intents(phase=None, *records):
    out = [ViewIntent(id=f"release:{r['table']}", block="release", kind="artefact", audience="room",
                      payload={"target": "guest-view", "released": r}) for r in records]
    if phase:
        out.append(ViewIntent(id="phase:bar", block="phase", kind="status", audience="room",
                              payload={"current": phase, "phases": [{"id": p, "titles": {}} for p in PHASES]}))
    return out


def client(items, **kw):
    app = FastAPI()
    app.include_router(create_router(lambda: items, instance_root=EXAMPLE,
                                     poster_source=lambda nn: b"PNG" if nn == "01" else None, **kw))
    return TestClient(app, follow_redirects=False)


def test_root_is_landing_before_phase_8_even_with_releases():
    r = client(intents("7", rec("01"))).get("/")
    assert r.status_code == 200 and '<body class="lp">' in r.text


def test_root_redirects_from_phase_8_with_a_release():
    r = client(intents("8", rec("01"))).get("/")
    assert (r.status_code, r.headers["location"]) == (302, "/results/")


def test_root_stays_landing_from_phase_8_without_a_release():
    assert client(intents("9")).get("/").status_code == 200


def test_root_without_landing_content_is_404():
    app = FastAPI()
    app.include_router(create_router(lambda: intents("5"), instance_root=None))
    assert TestClient(app).get("/").status_code == 404


def test_results_without_slash_redirects():
    r = client(intents()).get("/results")
    assert (r.status_code, r.headers["location"]) == (301, "/results/")


def test_prologue_and_graph_only_for_a_shown_table():
    c = client(intents("6", rec("01"), rec("02", withdrawn=True)))
    assert c.get("/results/tisch/01/").status_code == 200
    assert c.get("/results/tisch/01/graph/").status_code == 200
    assert c.get("/results/tisch/02/").status_code == 404
    assert c.get("/results/tisch/03/graph/").status_code == 404
    assert c.get("/results/tisch/01").headers["location"] == "/results/tisch/01/"


def test_text_file_is_an_attachment():
    r = client(intents("6", rec("01"))).get("/results/tisch/01.txt")
    assert r.headers["content-disposition"] == 'attachment; filename="prolog-tisch-01.txt"'


def test_poster_only_its_current_version():
    c = client(intents("6", rec("01")))
    assert c.get("/results/plakat/tisch-01-v2-titled.png").content == b"PNG"
    assert c.get("/results/plakat/tisch-01-v1-titled.png").status_code == 404


def test_static_allow_list():
    c = client(intents())
    assert c.get("/results/results.js").status_code == 200
    assert c.get("/results/app.py").status_code == 404


def test_html_headers():
    h = client(intents()).get("/results/").headers
    assert "default-src 'self'" in h["content-security-policy"]
    assert h["cache-control"] == "no-store" and h["x-robots-tag"].startswith("noindex")


def test_no_write_method():
    assert client(intents()).post("/results/").status_code in (404, 405)
```

- [ ] **Step 2: Write the failing room source test** `surfaces/guest_view/tests/test_room_source.py`

```python
"""room_intents: only phase:bar from the room board and each table's own release record."""
from __future__ import annotations

from types import SimpleNamespace

from shared.surface import ViewIntent
from surfaces.guest_view.room_source import room_intents


def board(*items):
    return SimpleNamespace(intents=SimpleNamespace(current=lambda: list(items)))


def i(id_, block="x"):
    return ViewIntent(id=id_, block=block, kind="status", audience="room", payload={})


def test_reads_phase_bar_and_own_release_only():
    room = SimpleNamespace(
        room_runtime=board(i("phase:bar", "phase"), i("queue:room")),
        tables={"01": SimpleNamespace(runtime=board(i("release:01", "release"), i("release:02", "release"),
                                                    i("poster:01")))})
    assert [x.id for x in room_intents(room)] == ["phase:bar", "release:01"]


def test_table_without_runtime_is_skipped():
    room = SimpleNamespace(room_runtime=board(), tables={"01": SimpleNamespace()})
    assert room_intents(room) == []
```

- [ ] **Step 3: Run, expect failure**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_routes.py surfaces/guest_view/tests/test_room_source.py`
Expected: FAIL (`ImportError: cannot import name 'create_router'`, `ModuleNotFoundError: room_source`).

- [ ] **Step 4: Implement `room_source.py`**

```python
# CoThinker — surfaces/guest_view/room_source.py: intents from a running workshop room (issue #381)
# <copyright line: copy it verbatim from blocks/release/logic.py>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`room_intents(room)`: the room's `phase:bar` and, per table, that table's own
`release:<nn>` record. Duck-typed over a running workshop room (nothing imported
from there), same pattern and lock order as the external display's room source;
a guest view fed this way is not registered in the room runtime's surfaces."""
from __future__ import annotations

import contextlib

from shared.surface import ViewIntent


def _board(runtime) -> list[ViewIntent]:
    if runtime is None:
        return []
    with getattr(runtime, "_lock", None) or contextlib.nullcontext():
        return list(runtime.intents.current())


def room_intents(room) -> list[ViewIntent]:
    out = [i for i in _board(getattr(room, "room_runtime", None)) if i.id == "phase:bar"]
    for nn, table in sorted(room.tables.items()):
        try:
            board = _board(getattr(table, "runtime", None))
        except Exception:  # noqa: BLE001 -- one broken table never blanks the page
            continue
        out.extend(i for i in board if i.id == f"release:{nn}")
    return out
```

- [ ] **Step 5: Implement `app.py`**

The router is a port of `original:conference_app.py:813-912`. Concrete shape:

```python
# CoThinker — surfaces/guest_view/app.py: the public results pages (issue #381)
# (license header as in the other files)
"""Guest view (issue #381): the previous implementation's public results pages,
ported 1:1 onto release records (ADR 0034) and the phase bar. Read-only: no write
verb, no action. Paths: ADR 0035."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Iterator, Sequence

from fastapi import APIRouter
from fastapi.responses import Response

from shared.surface import UserAction, ViewIntent

from .entries import entries, phase_reached, served_name
from .landing import landing_photo, load_landing, render_landing
from .pages import render_results_graph_page, render_results_page, render_results_prologue_page, render_text
from .strings import Strings

HERE = Path(__file__).resolve().parent
STATIC = {"guest_view.css": (HERE / "static" / "guest_view.css", "text/css; charset=utf-8"),
          "results.js": (HERE / "static" / "results.js", "text/javascript; charset=utf-8"),
          "results-graph.js": (HERE / "static" / "results-graph.js", "text/javascript; charset=utf-8"),
          "tokens.css": (HERE / "tokens.css", "text/css; charset=utf-8")}
FONT_RE = re.compile(r"^[a-z0-9-]+\.woff2$")
NN = re.compile(r"^\d{2}$")


def _html_headers(frame_ancestors: str) -> dict:
    return {"Content-Security-Policy": (f"frame-ancestors {frame_ancestors}; default-src 'self'; img-src 'self'; "
                                        "style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'"),
            "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex, nofollow",
            "Referrer-Policy": "no-referrer"}


def _plain(ctype: str) -> dict:
    return {"Content-Type": ctype, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}


def _not_found() -> Response:
    return Response(b"not found", status_code=404, headers=_plain("text/plain; charset=utf-8"))
```

Then `create_router(...)` with the closures `html_page(body)`, `entry_for(nn)` and `icon(seat)`, and these `@router.get` routes in this order:
- `"/"`;
- `"/results"`;
- `"/results/"` and `"/results/index.html"`;
- `"/results/tisch/{name}"`, which dispatches `NN` → 301 and `NN.txt` → text;
- `"/results/tisch/{nn}/"` and `"/results/tisch/{nn}/index.html"`;
- `"/results/tisch/{nn}/graph"` → 301; `"/results/tisch/{nn}/graph/"` and `"/results/tisch/{nn}/graph/index.html"`;
- `"/results/plakat/{name}"`;
- `"/results/fonts/{name}"` (the tokens copy's font link, files from `HERE / "fonts"`);
- `"/results/{name}"` (allow-list `STATIC`);
- `"/{name}"` (the landing photo via `landing_photo`, else 404).

Rules:
- every handler calls `source()` once per request;
- `Strings(instance_root)` is created once per router;
- `poster_source(nn)` bytes are served as `image/png` only when `name == served_name(nn, entry["poster"]["version"])`;
- landing pages are sent with `Cache-Control: no-cache` (the original `landing_headers`).

`GuestViewSurface.render(intents)` returns `render_results_page(entries(intents), Strings(None).for_language("en"), "en")`. `make_surface()` stays.

- [ ] **Step 6: Implement `fixture.py` and `__main__.py`**

`fixture.load(path, phase=None)` builds the intents as in `test_routes.py` (`release:<nn>` with `{"target": "guest-view", "released": rec}` per record, plus `phase:bar` from `phases`/`phase` when a phase is given). It returns `(lambda: items, poster_source)`, where `poster_source(nn)` reads `path.parent / posters[nn]` or returns None.

`__main__.py`:
- argparse with `--fixture` (required), `--phase`, `--language` (default from the fixture), `--instance` (default `instances/example-workshop`), `--icons` (optional dir), `--host 127.0.0.1`, `--port 8790`;
- builds `FastAPI()`, includes the router, runs `uvicorn.run`;
- prints one line `guest_view: http://<host>:<port>/` (no token exists).

- [ ] **Step 7: Update `__init__.py`**

Export `GuestViewSurface`, `make_surface`, `create_router`. Remove `render_index`, `render_page`, `render_story` (they are deleted with the old `app.py`).

- [ ] **Step 8: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_routes.py surfaces/guest_view/tests/test_room_source.py tests/test_import_boundaries.py`
Expected: all pass.

- [ ] **Step 9: Commit**

Run: `git add surfaces/guest_view`
Run: `git commit -s -m "feat(guest-view): results router, room source and fixture launcher (#381)" -m "Reason: the pages need the original URL layout and a source that works both in a live room and from fixtures."`

---

### Task 10: Look and scripts (CSS from tokens, carousel, pan/zoom); remove the grid

**Files:**
- Rewrite: `surfaces/guest_view/static/guest_view.css`
- Create: `surfaces/guest_view/static/results.js`, `surfaces/guest_view/static/results-graph.js`
- Delete: `surfaces/guest_view/static/guest_view.js`, `surfaces/guest_view/tests/golden/index.expected.html`, `story-0[1-3].expected.html`, `tables.input.json`
- Rewrite: `surfaces/guest_view/tests/test_guest_view_css.py`, `surfaces/guest_view/tests/test_guest_view.py`
- Create: `surfaces/guest_view/tests/test_scripts_browser.py`

**Interfaces:** Consumes the class names of Tasks 5-8.

CSS port. Copy `original:results.css:33-569` and `original:app.css:165-242` (the rules of `.app-story`, `.app-story-kicker`, `.app-story-heading`, `.app-narration`, `.app-role`, `.app-verbatim`, `.app-ending`, `.app-actions`, `.app-back`, `#entries[data-mode="single"] .app-story`, `#entries[data-mode="single"] .app-back`). Add the landing page rules of `original:landing-index.html:16-31`, scoped under `body.lp`. Then apply exactly these replacements:

| original | replacement |
|---|---|
| `@font-face` blocks (`results.css:5-31`), `landing-index.html:12-15` | deleted (the tokens copy declares the faces) |
| `:root { --bg… --accent… --heading-font… --body-font… }` (`:33-38`), landing `:root` (`:16`) | deleted |
| `var(--bg)` | `var(--ct-surface)` |
| `var(--card-bg)` | `var(--ct-sheet)` |
| `var(--border)` | `var(--ct-rule)` |
| `var(--text)` | `var(--ct-ink)` |
| `var(--muted)` | `var(--ct-muted)` |
| `var(--accent)` | `var(--ct-accent)` |
| `var(--heading-font)`, `var(--body-font)`, `Archivo,system-ui,sans-serif`, `Unbounded,system-ui,sans-serif` | `var(--ct-font-sans)` (headings keep their `font-weight: 800`) |
| `#4a3f86` (`:126`) | `color-mix(in srgb, var(--ct-accent) 45%, var(--ct-surface))` |
| `#5d5480` (`:310`) | `color-mix(in srgb, var(--ct-accent) 40%, var(--ct-rule))` |
| `#1d1930` (`:468`) | `var(--ct-grid)` |
| `#221d36` (`:532`, `:542`) | `var(--ct-accent-tint)` |
| `.tg-c0..5 { --tg-hue: #… }` (`:494-499`) | `--ct-accent`, `--ct-ok`, `--ct-signal`, `--ct-warn`, `--ct-transition-3`, `--ct-muted` |
| every `rgba(…)` | `color-mix(in srgb, <the matching token> <alpha as %>, transparent)` |
| `font-size: <n>rem/em/px` | the nearest `var(--ct-size-xs..xxl)` (14/18/20/26/30/40 px; 1 rem = 16 px) |
| `padding`/`margin`/`gap: <n>rem/px` | the nearest `var(--ct-space-4..64)` per value |
| `border-radius: <n>px/rem` | the nearest `var(--ct-radius-4..999)` |
| new | `.tg-seat-1 { --tg-seat: var(--ct-signal) }`, `-2 muted`, `-3 accent`, `-4 ok`, `-5 warn`; `.tg-seat { fill: var(--tg-seat); stroke: var(--tg-seat); stroke-width: 3.6 }`; `.tg-edge-person { stroke: var(--tg-seat) }`; `.tg-person { color: var(--ct-ink) }` |

Keep widths, `vw`, `svh`, aspect ratios, `--rg-w`, scroll-snap, transitions, media queries and SVG stroke widths as they are.

Scripts: copy `original:results.js:5-146` and `original:results-graph.js:5-110` unchanged. Replace the header comments with an English license header and one line of purpose; leave no name and no card reference.

Mutants:
- a literal colour in the CSS;
- the `.rg-js .rg-track` without `scroll-snap-type`;
- the carousel without dots (the script never sets `aria-current`);
- the prev arrow not disabled on the first slide;
- the pan/zoom double-tap not resetting the viewBox.

- [ ] **Step 1: Rewrite `test_guest_view_css.py`**

Keep `test_every_declared_token_exists`, `test_no_colour_literals`, `test_no_font_literals` and `test_no_pixel_or_rem_literals_for_type_and_spacing` as they are. Delete `:53-150` (grid, overlay, the rendered left-edge test). Add:

```python
def test_carousel_track_snaps_on_one_row():
    block = _rule(".rg-js .rg-track")
    assert "scroll-snap-type: x mandatory" in block and "overflow-x: auto" in block


def test_prologue_page_hides_the_repeated_kicker_heading_and_caption():
    for sel in (".rg-prologue .app-story-kicker", ".rg-prologue .app-story-heading", ".rg-prologue .app-card-cap"):
        assert "display: none" in _rule(sel), sel


def test_single_mode_shows_the_story_and_hides_the_back_button():
    assert "display: block" in _rule('#entries[data-mode="single"] .app-story')
    assert "display: none" in _rule('#entries[data-mode="single"] .app-back')


def test_role_label_is_accent_and_capitals():
    assert "var(--ct-accent)" in _rule(".rg-prologue .app-role")
    assert "text-transform: uppercase" in _rule(".app-role")


def test_six_theme_hues_and_five_seat_colours_come_from_tokens():
    for k in range(6):
        assert "var(--ct-" in _rule(f".tg-c{k}"), k
    for k in range(1, 6):
        assert "var(--ct-" in _rule(f".tg-seat-{k}"), k


def test_poster_image_is_never_cropped():
    assert "object-fit: cover" not in _rule(".rg-prologue #entries[data-mode=\"single\"] .app-poster-img")
    assert "object-fit: contain" in _rule(".rg-prologue #entries[data-mode=\"single\"] .app-poster-img")


def test_landing_rules_are_scoped():
    assert re.search(r"body\.lp\s+footer", CODE)
```

Adjust `_rule`'s selector matching only if a selector in the ported CSS spans lines. Keep `_rule` as is when that is not needed.

- [ ] **Step 2: Rewrite `test_guest_view.py`**

Keep the rules "only published tables are shown", "withdrawing one table leaves the others" and "no action endpoint" through `GuestViewSurface.render` and the new record. Replace the golden tests with `test_render_is_the_overview` (asserts `rg-gallery` and one `rg-slide` per published table). Update `test_static_files_listed_and_clean` to the new list (`guest_view.css`, `results.js`, `results-graph.js`, the state pages and posters of Task 11). In `test_no_action_endpoint_exists`, also assert that no `@router.post`/`put`/`delete`/`patch` appears in `app.py`.

- [ ] **Step 3: Write the browser tests** `test_scripts_browser.py`

The chromium pattern of the old `test_guest_view_css.py:87-106`: `pytest.importorskip("playwright.sync_api")`, skip when chromium is missing. The tests start the router with `uvicorn` in a thread on a free port, using `fixture.load(surfaces/guest_view/fixtures/example.json, phase="8")` (Task 11 creates the fixture; until then the tests use a temporary fixture written by the test). Each test asserts one rule:

```python
def test_next_arrow_moves_the_current_dot(page_at):
    page = page_at("/results/", 390)
    page.click(".rg-next")
    page.wait_for_timeout(600)
    assert page.eval_on_selector_all(".rg-dot", "ds => ds.map(d => d.getAttribute('aria-current'))") == ["false", "true", "false"]


def test_prev_arrow_is_disabled_on_the_first_slide(page_at):
    assert page_at("/results/", 390).is_disabled(".rg-prev")


def test_arrow_key_moves_the_carousel(page_at):
    page = page_at("/results/", 1440)
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(600)
    assert page.get_attribute(".rg-dot[data-i='1']", "aria-current") == "true"


def test_hash_starts_on_its_slide(page_at):
    page = page_at("/results/#t-03", 390)
    assert page.get_attribute(".rg-dot[data-i='2']", "aria-current") == "true"


def test_double_tap_resets_the_map(page_at):
    page = page_at("/results/tisch/01/graph/", 390)
    home = page.get_attribute("#tg-svg", "data-view")
    page.mouse.wheel(0, -400)
    page.dblclick("#tg-svg")
    assert page.get_attribute("#tg-svg", "viewBox") == home
```

`page_at(path, width)` is a fixture that opens `http://127.0.0.1:<port><path>` at `width`x844 and waits for `networkidle`.

- [ ] **Step 4: Run, expect failures**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_guest_view_css.py surfaces/guest_view/tests/test_guest_view.py surfaces/guest_view/tests/test_scripts_browser.py`
Expected: FAIL (rules not found in the old CSS; `results.js` missing).

- [ ] **Step 5: Write the CSS and the scripts as described; delete the grid files**

Run: `git rm -q surfaces/guest_view/static/guest_view.js surfaces/guest_view/tests/golden/index.expected.html surfaces/guest_view/tests/golden/story-01.expected.html surfaces/guest_view/tests/golden/story-02.expected.html surfaces/guest_view/tests/golden/story-03.expected.html surfaces/guest_view/tests/golden/tables.input.json`

- [ ] **Step 6: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view surfaces/design/tests`
Expected: all pass. Browser tests may report as skipped when chromium is missing; say so in the PR.

- [ ] **Step 7: Commit**

Run: `git add -A surfaces/guest_view`
Run: `git commit -s -m "feat(guest-view): original look from tokens, carousel and pan/zoom scripts; grid removed (#381)" -m "Reason: the 1:1 port replaces the grid and overlay; look only through tokens (ADR 0023)."`

---

### Task 11: States, example fixture, design gate pages, a fixture render test per state

**Files:**
- Create: `surfaces/guest_view/fixtures/example.json`, `surfaces/guest_view/fixtures/posters/poster-0[1-3].png` (moved from `static/states/`), `surfaces/guest_view/build_states.py`, `surfaces/guest_view/tests/test_states.py`
- Rewrite: `surfaces/guest_view/states.toml`, `surfaces/guest_view/static/states/*.html` (generated), `surfaces/guest_view/tests/test_state_pages.py`, `surfaces/guest_view/tests/test_poster_fixtures.py` (path only)

**Interfaces:**
- Produces:
  - `build_states.STATES: dict[str, tuple[str, str | None, str]]`, mapping state id → (path, phase, fixture variant);
  - `build_states.render_state(state_id) -> str`;
  - `build_states.main()`, which writes `static/states/<id>/index.html` plus the assets each page links, relatively.

Example fixture content: tables 01-03 with invented prologues. The roles come from the example roster (`WEAVER`, `COURIER`, `GARDENER`, `MAPPER`, `KEEPER`). Each table has 6-10 invented terms, 2-3 themes, and seats P1-P5. Posters are the three existing example posters. No real names.

The states (spec §9), each with a defining assertion:

| state | path | fixture variant | defining assertion |
|---|---|---|---|
| `landing` | `/` | phase `5`, no release | `<body class="lp">` |
| `overview-empty` | `/results/` | no release | `rg-empty"` not hidden |
| `overview-one` | `/results/` | table 01 with poster | one `rg-slide`, no `rg-nav` |
| `overview-pending` | `/results/` | 01-03, posters null | three `rg-placeholder`, `rg-nav` |
| `overview-all` | `/results/` | 01-03 with posters | three `rg-img`, three dots |
| `root-overview` | `/` (redirect followed) | phase `8`, 01-03 | `rg-gallery` |
| `prologue-pending` | `/results/tisch/01/` | 01 without poster | `app-poster-placeholder` |
| `prologue` | `/results/tisch/01/` | 01 with poster | `rg-titled` and `app-role` |
| `graph` | `/results/tisch/01/graph/` | full | `tg-theme` |
| `graph-no-themes` | same | themes removed | `tg-term`, no `tg-theme` |
| `graph-empty` | same | terms removed | `tg-empty` |

Mutants: a state renders without its defining element; a committed state page drifts from a fresh build.

- [ ] **Step 1: Write the failing tests** `test_states.py`

```python
"""Every guest view state renders from fixture data (issue #381 acceptance)."""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from surfaces.guest_view import build_states

HERE = Path(__file__).resolve().parents[1]
DEFINING = {
    "landing": ['<body class="lp">'],
    "overview-empty": ['<p class="rg-empty">'],
    "overview-one": ['class="rg-slide"'],
    "overview-pending": ['class="rg-placeholder"', 'class="rg-nav"'],
    "overview-all": ['class="rg-img"', 'class="rg-dot"'],
    "root-overview": ['<body class="rg-gallery">'],
    "prologue-pending": ['class="app-poster-placeholder"'],
    "prologue": ['rg-titled', 'class="app-role"', 'class="app-ending"'],
    "graph": ['tg-theme', 'tg-person'],
    "graph-no-themes": ['tg-term'],
    "graph-empty": ['tg-empty'],
}
ABSENT = {"overview-one": ["rg-nav"], "graph-no-themes": ["tg-theme"], "overview-all": ["rg-placeholder"]}


def test_states_toml_lists_every_state():
    doc = tomllib.loads((HERE / "states.toml").read_text(encoding="utf-8"))
    assert doc["states"] == list(DEFINING)


@pytest.mark.parametrize("state", list(DEFINING))
def test_state_renders_with_its_defining_elements(state):
    html = build_states.render_state(state)
    for needle in DEFINING[state]:
        assert needle in html, needle
    for needle in ABSENT.get(state, []):
        assert needle not in html, needle


@pytest.mark.parametrize("state", list(DEFINING))
def test_committed_state_page_equals_a_fresh_build(state):
    committed = (HERE / "static" / "states" / state / "index.html").read_text(encoding="utf-8")
    assert committed == build_states.relativize(state, build_states.render_state(state))
```

- [ ] **Step 2: Run, expect failure**

Run: `python3 -m pytest -q surfaces/guest_view/tests/test_states.py`
Expected: FAIL, `ImportError`.

- [ ] **Step 3: Implement `build_states.py`**

- `render_state` uses `TestClient` over `create_router(fixture source of the variant, instance_root=instances/example-workshop)` and returns the response text, following one redirect for `root-overview`.
- `relativize(state, html)` rewrites the absolute `/results/` asset links and the relative `../../` links so the page opens as `file://` from `static/states/<id>/index.html`, pointing at `../../guest_view.css`, `../../../tokens.css`, `../../results.js`, `../../results-graph.js`, and at `../../../fixtures/posters/…` for posters.
- `main()` writes all eleven pages.

`states.toml`: the `states` array in the order of `DEFINING`, and one `[[state]]` per id with `url = "surfaces/guest_view/static/states/<id>/index.html"` and a `note` naming the old checkpoints it stands for (M§1: `landing` 0-7; `overview-empty` 0-5-nach-12; `overview-pending` 6; `overview-all` 6-fertig-9; `root-overview` 8-9; `prologue-pending` 6; `prologue` 6-fertig-9; `graph` 6-9; `overview-one`, `graph-no-themes`, `graph-empty`: no old render).

- [ ] **Step 4: Generate the pages**

Run: `python3 -m surfaces.guest_view.build_states`
Expected: eleven lines `wrote static/states/<id>/index.html`.

- [ ] **Step 5: Update `test_state_pages.py` and `test_poster_fixtures.py`**

- `test_state_pages.py`: eleven pages under `static/states/*/index.html`; token link before page CSS; local images exist.
- `test_poster_fixtures.py`: the posters' new folder `fixtures/posters/`.

- [ ] **Step 6: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/guest_view`
Expected: all pass.

- [ ] **Step 7: Commit**

Run: `git add -A surfaces/guest_view`
Run: `git commit -s -m "test(guest-view): one fixture-rendered state per page state, design gate pages (#381)" -m "Reason: issue acceptance asks for a test per state that the page renders from fixture data."`

---

### Task 12: Feedback recorder surface

**Files:**
- Create: `surfaces/feedback_recorder/__init__.py`, `README.md`, `store.py`, `tokens.py`, `app.py`, `__main__.py`, `strings.json`, `states.toml`
- Create: `surfaces/feedback_recorder/static/feedback.html`, `feedback.js`, `feedback.css`, `states/feedback.html`
- Create: `surfaces/feedback_recorder/tokens.css` (generated: `python3 -m surfaces.design.build --out-dir surfaces/feedback_recorder`)
- Create: `surfaces/feedback_recorder/tests/test_store.py`, `test_tokens.py`, `test_app.py`, `test_page_browser.py`, `test_css.py`
- Modify (append): `surfaces/design/tests/test_no_hardcoded_colors.py:46-47`, adding `"feedback_recorder"` to `GENERATED_SURFACE_COPIES`

**Interfaces:**
- Produces:
  - `FeedbackStore(run_dir).save(table: str, seat: str, content_type: str, body: bytes, received_at_ms: int) -> dict`;
  - `table_token(secret: str, nn: str) -> str`;
  - `token_ok(t: str, table: str, room_token: str, secret: str) -> bool`;
  - `create_router(run_dir: Path, *, token: str, secret: str = "") -> APIRouter`.

Port `original:feedback_rec.py:54-205` and `original:feedback.html:1-142`. Changes:
- the server becomes a FastAPI router;
- the inline script goes to `feedback.js` and the inline style to `feedback.css` (G8);
- the words come from `strings.json` (`info` = `"Table {table} · Seat {seat}"`, `speak`, `done`, `saved` = `"Saved ({n})"`, `retry`, `uploading`, `saved_ok`, `upload_failed`, `recording`, `mic_denied`, `unsupported`), handed to the page as `data-*` attributes on `<body>` rendered by the router. The script reads them; it holds no literal word.
- `TABLE_RE` becomes `^\d{2}$` (the original's `0[1-9]|10` was its ten-table room; the workshop's tables are any two digits, `surfaces/inscribe_workshop/links.py:41-45` `parse_tables`). This is behaviour-neutral for tables 01-10. `ANNAHME:` the maintainer accepts it; it is not a visible difference.

Mutants:
- two concurrent saves picking the same name (no lock);
- the index line missing;
- a wrong token answering 200;
- the table token accepted for another table;
- seat `6` accepted;
- an oversized body read;
- the page without the Retry button;
- Done shown before Speak;
- a literal colour in `feedback.css`;
- the HMAC diverging from `links.table_token`.

- [ ] **Step 1: Write the failing tests**

`test_tokens.py`:

```python
from surfaces.feedback_recorder.tokens import table_token, token_ok
from surfaces.inscribe_workshop.links import table_token as phone_token


def test_table_token_equals_the_phone_token():
    assert table_token("s3cret", "04") == phone_token("s3cret", "04")


def test_room_token_or_own_table_token_only():
    t = table_token("s", "01")
    assert token_ok("room", "01", "room", "s")
    assert token_ok(t, "01", "room", "s")
    assert not token_ok(t, "02", "room", "s")
    assert not token_ok("", "01", "room", "s")
    assert not token_ok(t, "01", "room", "")
```

`test_store.py`:

```python
import json
import threading

from surfaces.feedback_recorder.store import FeedbackStore


def test_one_file_and_one_index_line_per_upload(tmp_path):
    row = FeedbackStore(tmp_path).save("01", "2", "audio/webm;codecs=opus", b"abc", 1_700_000_000_123)
    assert row["file"] == "feedback/tisch-01/platz-2-20231114-221320-123.webm"
    assert (tmp_path / row["file"]).read_bytes() == b"abc"
    lines = (tmp_path / "feedback" / "index.jsonl").read_text().splitlines()
    assert [json.loads(x)["seat"] for x in lines] == [2]


def test_parallel_uploads_never_share_a_name(tmp_path):
    store = FeedbackStore(tmp_path)
    rows = []
    ts = [threading.Thread(target=lambda: rows.append(store.save("01", "1", "audio/mp4", b"x", 5))) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len({r["file"] for r in rows}) == 8
    assert len((tmp_path / "feedback" / "index.jsonl").read_text().splitlines()) == 8


def test_unknown_type_falls_back_to_webm(tmp_path):
    assert FeedbackStore(tmp_path).save("01", "1", "", b"x", 5)["file"].endswith(".webm")
```

`test_app.py` (TestClient):
- GET `/feedback/?t=room&table=01&seat=1` gives 200; the body has `id="speak"`, `id="done" hidden`, `id="retry" hidden`, `id="saved"`, and the `data-info` attribute with "Table 01 · Seat 1".
- A wrong token gives 404 and the same body as an unknown path.
- POST `/feedback/upload?...seat=6` gives 400.
- A POST with a `Content-Length` above `MAX_UPLOAD_BYTES` gives 400 without reading the body.
- A good POST gives 200 `{"ok": true, "file": ...}`.

`test_page_browser.py` (chromium, skip when absent):
- stub `navigator.mediaDevices.getUserMedia` and `MediaRecorder` via `page.add_init_script`;
- click `#speak`; assert `#done` visible and `#speak` hidden;
- click `#done`; assert `#saved` reads "Saved (1)".

`test_css.py`: the four literal rules of `surfaces/guest_view/tests/test_guest_view_css.py:29-51`, pointed at `feedback.css`.

- [ ] **Step 2: Run, expect failure**

Run: `python3 -m pytest -q surfaces/feedback_recorder`
Expected: FAIL, `ModuleNotFoundError: surfaces.feedback_recorder`.

- [ ] **Step 3: Implement.**

- `store.py` is the original `FeedbackStore`, `ext_for_content_type`, `file_stamp` and `unique_path`, unchanged except for type hints.
- `tokens.py` holds `table_token` (the 3-line HMAC, with a comment that it duplicates the phone's derivation on purpose and that a test pins the equality) and `token_ok`.
- `app.py` routes:
  - GET `/feedback/` renders `feedback.html` with the `data-*` strings;
  - GET `/feedback/{name}` serves `feedback.js`, `feedback.css`, `tokens.css` and fonts by allow-list;
  - POST `/feedback/upload` behaves as the original `do_POST`, reading the body via `await request.body()` only after the length check.
- `__main__.py` takes `--run`, `--port` (default 8791), `--host`. The token comes from `COTHINKER_FEEDBACK_TOKEN`, else random; the secret comes from `COTHINKER_WORKSHOP_SECRET`, the name `surfaces/inscribe_workshop/links.py:20` uses. It prints the URL with the token only when the token was generated.
- `states.toml` has one state `feedback` → `static/states/feedback.html`, a copy of the page with the strings filled for table 01 seat 1, links made relative.

- [ ] **Step 4: Generate the tokens copy and append the design test entry**

Run: `python3 -m surfaces.design.build --out-dir surfaces/feedback_recorder`
Expected: writes `surfaces/feedback_recorder/tokens.css` and `tokens.json`.
Then add `"feedback_recorder"` at the end of `GENERATED_SURFACE_COPIES` in `surfaces/design/tests/test_no_hardcoded_colors.py` (append only).

- [ ] **Step 5: Run, expect a pass**

Run: `python3 -m pytest -q surfaces/feedback_recorder surfaces/design/tests tests/test_import_boundaries.py`
Expected: all pass.

- [ ] **Step 6: Commit**

Run: `git add surfaces/feedback_recorder surfaces/design/tests/test_no_hardcoded_colors.py`
Run: `git commit -s -m "feat(feedback-recorder): the feedback recording page the seat phone links to (#381)" -m "Reason: the phone's /feedback/ link had no page; ported as its own small surface, as before."`

---

### Task 13: README, ADR references, docs

**Files:** `surfaces/guest_view/README.md`, `surfaces/feedback_recorder/README.md`

- [ ] **Step 1: Rewrite `surfaces/guest_view/README.md`**

Same five sections as today:
- **What it does:** the four pages and the landing switch.
- **API / entry points:** `create_router`, `room_intents`, `python -m surfaces.guest_view --fixture surfaces/guest_view/fixtures/example.json --phase 8`, `python -m surfaces.guest_view.build_states`.
- **Governing ADRs:** 0006, 0023, 0033, and the two new ADRs by number.
- **Tests:** `python3 -m pytest -q surfaces/guest_view`.
- **Start here:** `app.py`.

Add one paragraph for instances: `content/guest-view/strings.json`, `landing.json`, the photo, and seat icons in `content/external-display/icons/`.

- [ ] **Step 2: Write `surfaces/feedback_recorder/README.md`** in the same layout. Note that the front proxy routes `/feedback/` to its process.

- [ ] **Step 3: Commit**

Run: `git add surfaces/guest_view/README.md surfaces/feedback_recorder/README.md`
Run: `git commit -s -m "docs(guest-view): README for the ported results pages and the feedback recorder (#381)" -m "Reason: entry points, instance content and governing ADRs in one place."`

---

### Task 14: Comparison sheets (private instance repository; evidence, never committed here)

Runs in the private instance repository's reference rig and its comparison code (`shoot_new.py --part guest` is #381's code path; `compose_comparison.py` only gets new functions). Nothing of this task is committed to this repository.

Why a new converter script: no existing tool turns a reference run's run folder into a guest view fixture. The rig only writes the run folder, and `shoot_new.py` only shoots fixtures.

- [ ] **Step 1: Re-run the reference rig with the run folder kept** (all cues) into a new output folder. Check `manifest.json`: `cues_covered` = all 12, `errors` empty, `prologue_path` "real", the desktop results pages' `full_page`. If the re-run is impossible, use the 2026-12-07 renders and write the content difference into every sheet's subtitle (D5 fallback).

- [ ] **Step 2: Private override content.** In the private instance repository write:
  - `content/guest-view/strings.json` (`en` and `de` values of `original:app_strings.json` at `2da3bf02`);
  - `landing.json` (the original landing text, its three-line sub-heading with the no-wrap item, the footer lines, `photo` with the original file name and size; the photo file only if it is available, else `photo: null`, named per sheet);
  - the seat icons under `content/external-display/icons/`.

- [ ] **Step 3: Converter** (private, next to `shoot_new.py`): `run_to_fixture.py <run> <checkpoint> <out.json>`. It reads `tisch-NN/freigabe.json` (released, not withdrawn), `plakate/tisch-NN.json` and the image, and the wall's term and theme files for each table. For each table it writes a release record exactly as `blocks.release.logic.build_release` would build it (import it from this repository's checkout; the private script may import public code). The phase per checkpoint follows spec §14.2; posters only from checkpoints where the run had them.

- [ ] **Step 4: Shoot the new side.** Extend `part_guest`:
  - per checkpoint, start `python -m surfaces.guest_view --fixture <converted> --instance <private instance> --icons <private icons>`;
  - shoot `/`, `/results/`, `/results/tisch/01/`, `/results/tisch/01/graph/` at 390x844 dsf 2 full page and 1440x900 dsf 1 full page;
  - start `python -m surfaces.feedback_recorder --run <tmp>` and shoot `/feedback/?t=…&table=01&seat=1` at 390x844 dsf 2 full page.

- [ ] **Step 5: Compose.** Add one function `guest_sheets(old, new, out)` to `compose_comparison.py`, without changing existing ones. It writes one two-column sheet (old | new) per checkpoint x page x viewport. Consecutive checkpoints whose old PNGs are byte-identical may share one sheet; the sheet title names every checkpoint it covers. Where no old render exists (404 pages before 6, the one-table overview, the graph without themes), the placeholder says why.

- [ ] **Step 6: Fill the comparison table** (skeleton below) with a verdict per row. Put the sheets in the private deliverables folder named by the build card. Attach to #381 every sheet except the G2 ones.

**Comparison table skeleton (PR body):**

| checkpoint(s) | page | viewport | old state (M§1) | new state | verdict | reason |
|---|---|---|---|---|---|---|
| 0, 0b-open, 0b-login, 0b, 1, 1b, 1b-speak-P1..P5, 2, 3, 3-ask, 3-picked, 3-answer, 3-listen, 3-terms, 4, 5, 5-nach-12 | landing | phone / desktop | L | `landing` | | (G2: not attached) |
| same | overview | phone / desktop | E | `overview-empty` | | |
| same | prologue, graph | — | 404 | 404 | same | no released table |
| 6 | landing | phone / desktop | L | `landing` | | |
| 6 | overview | phone / desktop | P | `overview-pending` | | |
| 6 | prologue | phone / desktop | R | `prologue-pending` | | |
| 6 | graph | phone / desktop | G | `graph` | | |
| 6-fertig, 7 | landing | phone / desktop | L | `landing` | | |
| 6-fertig, 7 | overview | phone / desktop | A | `overview-all` | | |
| 6-fertig, 7, 8, 8-graph, 8-queue, 9 | prologue | phone / desktop | RP | `prologue` | | |
| same | graph | phone / desktop | GT | `graph` | | |
| 8, 8-graph, 8-queue, 9 | landing (`/`) | phone / desktop | A | `root-overview` | | |
| 8, 8-graph, 8-queue, 9 | overview | phone / desktop | A | `overview-all` | | |
| all 28 | feedback | phone | F | `feedback` | | |
| — | overview, one table | phone / desktop | none | `overview-one` | not in old renders | issue item 3; the rig released all tables at once |

Verdicts: `same`, `differs (look)` (change b only: font face, colour mix, spacing scale), `differs` (needs a gate item), `missing`, `not ported` + reason.

---

### Task 15: Hand-offs (issue comments, no code)

- [ ] **Step 1: Comment on #383.** Give the router signature, the mount line and the room source:

```python
from surfaces.guest_view.app import create_router as create_guest_router
from surfaces.guest_view.room_source import room_intents as guest_intents
app.include_router(create_guest_router(lambda: guest_intents(room), instance_root=room.instance.root if room.instance else None,
                                       language=room.language, poster_source=room._poster_for))
```

Add the release action contract: ADR 0034 and `blocks/release/tests/fixtures/accept-payload.json`, sent when `write-text:scene_state` becomes `ready` and again when `poster:<nn>` arrives. Name gate G1 (the release block's phases) as pending the maintainer's decision. Use `gh issue comment 383 --body-file <file>`; write the file under the worktree, never `/tmp` paths in the text.

- [ ] **Step 2: Comment on #381.** Link the ADR PR and the gate list; set the board column to *In review* when the PR is ready (AGENTS.md rule 10).

---

### Task 16: Final verification

- [ ] **Step 1: Full suite (once)**

Run: `python3 -m pytest -q`
Expected: all pass (browser tests may be skipped without chromium; report the count).

- [ ] **Step 2: Publish check**

Run: `python3 tools/publish_check.py`
Expected: clean.

- [ ] **Step 3: Hygiene grep over everything this PR adds**

Run: `git diff --name-only origin/main`
Then grep the listed files for venue, person and id patterns:

Run: `grep -rnEi 't[_][0-9a-f]{8}|/m[n]t/|/h[o]me/' surfaces/guest_view surfaces/feedback_recorder blocks/release instances/example-workshop/content/guest-view docs/adr`
Expected: no output.

- [ ] **Step 4: PR body**

Plain English, with:
- `Closes #381`;
- what changed and why (three allowed changes);
- the gate list G1-G9;
- the hand-offs;
- the conflict with ADR 0020 §4 (G6);
- the filled comparison table;
- the replaced tests (M§9) named as deliberate.

No internal tool or task ids.
