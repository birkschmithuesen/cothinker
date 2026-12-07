# InScribe production: group page and per-group progress monitor (issue #347) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the original long-format group page (intro message per phase, working interview recording with write-up, Workbench and Script tabs) and replace the operator count dashboard with a per-group progress monitor, with design-gate states for all 7 phases and the #347 acceptance test.

**Architecture:** The surface reads what already exists (spec §3, approach A). A new pure module `progress.py` reads the group's `room` intents in the payload shapes the blocks emit; the Workbench, the Script tab and the monitor all render from it. The interview flow acts `start_interview` / `end_interview` on the real `interview-round` block (template `mode = "recording"`), and `condense` writes an interview up as soon as it ends (additive payload). A fixture module seeds the same intent shapes for the design gate and the tests.

**Tech Stack:** Python 3.11, FastAPI + `TestClient`, `pytest`, playwright Chromium (skips cleanly when absent), stdlib `html.parser`, `tomllib`, PyYAML (already a dependency of `shared/profiles.py`).

**Spec:** `docs/superpowers/specs/2026-12-07-inscribe-production-port-design.md` (cited as §n). Measurements: `docs/superpowers/specs/2026-12-07-inscribe-production-port-measurements.md` (cited as M§n).

## Global Constraints

- Branch `347-inscribe-production-port-the-group-page`; one PR, body in plain English, `Closes #347`, no internal tool or task ids (AGENTS.md rules 1, 2).
- Every commit: `git commit -s` with the project's commit identity, no `Co-Authored-By:` naming a real mailbox, no task ids in messages (AGENTS.md rule 5).
- Everything in English: code, comments, commit messages, docs (AGENTS.md rule 8).
- No new hex colour literal anywhere. The monitor reads only `var(--ct-*)`; the group page's new rules go into `look-dark.css` and read page tokens only (AGENTS.md rule 11, ADR 0023, ADR 0033, spec §7).
- No wording in Python: every user-visible word comes from `surfaces/inscribe_production/page-text.toml` or the template (spec §4.2, §8).
- No dual structure (D3): `INTERVIEW_TOOL`, the 409 path and the design-gate fixture tool are removed in the same PR that adds the act path; the count dashboard is replaced, not kept beside the monitor.
- Additive only on shared contracts (D5): `condense` payload gains keys, `SessionHost` gains a keyword with a default that keeps today's behaviour, the template gains one `mode` line on the production `interview-round` entry. No new intent kind, no ADR.
- `templates/inscribe/template.toml`: the workshop half is append-only and untouched; only the production `interview-round` entry changes.
- Surfaces never import `blocks.*` in production code (`tests/test_import_boundaries.py::test_no_cross_block_imports_under_blocks_templates_surfaces`). Tests under any `tests/` directory may.
- Example data uses invented neutral names only (`group-a`, `group-b`, invented terms) (AGENTS.md rule 7).
- Static files under `surfaces/inscribe_production/static/` stay byte-identical (`static/SOURCES.toml`); new authored files go in `surfaces/inscribe_production/` itself.
- Renders are evidence only, written outside the repository, never committed.

## Coder loop

- Per task: the exact command in the task.
- Loop command: `python3 -m pytest -q surfaces/inscribe_production` plus, when touched, `python3 -m pytest -q blocks/condense blocks/interview_round surfaces/design/tests tests/test_inscribe_production_dashboard.py tests/test_import_boundaries.py`.
- Final (Task 16 only): full suite once, `python3 tools/publish_check.py`.
- `stt/` is not touched by this plan, so the stt suite does not run.

## Hotspots (spec §12, plus findings while planning)

- `surfaces/inscribe_production/page.py`, `app.py`, `group_view.py`, `dashboard.py`, `design_gate.py`, `states.toml`, `page-text.toml`: no open PR touches them (M§7).
- `blocks/condense/__init__.py`: PR #209 (tracked `__pycache__`) and PR #165 (moves `blocks/condense/tests`). The new condense test goes where `main` keeps condense tests at merge time (today `blocks/condense/tests/`).
- `templates/inscribe/template.toml`: workshop half append-only; only the production `interview-round` entry changes.
- Issue #256 (page tokens) will later touch `look-dark.css` and `TOKENS_B`; new rules use page tokens only.
- **Planning finding A (deviation from spec §9.2):** spec §9.2 has `fixture.py` call `blocks.choice_list.views.build_view` and `blocks.piece_model.views.piece_summary`. `fixture.py` is production code under `surfaces/`, and the import-boundary test forbids any `blocks.*` import there. The plan keeps the boundary: `fixture.py` builds the payloads literally, and a test under `surfaces/inscribe_production/tests/` (exempt from the boundary) asserts they equal what those two view functions return. Name this in the PR body.
- **Planning finding B:** the phase intro adds one bot message at the first sync of every group. Existing tests that count chat messages (`surfaces/inscribe_production/tests/test_inscribe_production_surface.py`, search `letzte`, `nachrichten`, `.messages`) may need their expected counts shifted by the intro. Adjust only the count, never drop the assertion.
- **Planning finding C:** the interview-round status intent is put on the board under the id `status` (`blocks/interview_round/__init__.py:214-219`, `INTENT_KIND`), one intent per id. `is_recording` therefore filters on `block == "interview-round"` as well as the payload key.

## File structure

| file | status | responsibility |
|---|---|---|
| `surfaces/inscribe_production/page-text.toml` | modify | complete `[en]` table; new sections in `de` and `en` |
| `surfaces/inscribe_production/progress.py` | create | pure readers over a group's intents; `GroupProgress` for the monitor |
| `surfaces/inscribe_production/fixtures/progress.toml` | create | example content of `group-a` and `group-b` |
| `surfaces/inscribe_production/fixture.py` | create | `load`, `seed`, `seed_notes`, `FixtureLlm`, `fixture_loader` |
| `surfaces/inscribe_production/intro.py` | create | `phase_intro(...)` text of one phase |
| `surfaces/inscribe_production/group_view.py` | modify | appends the intro on every phase entry |
| `surfaces/inscribe_production/workbench.py` | create | Workbench body and Script body |
| `surfaces/inscribe_production/page.py` | modify | `TABS`, tab labels, the two new panels, stale docstring |
| `surfaces/inscribe_production/app.py` | modify | `parts/stand`, `parts/textbuch`, interview act path, `interviewmodus`, docstring |
| `surfaces/inscribe_production/look-dark.css` | modify | Workbench, Script, intro rules (page tokens only) |
| `surfaces/inscribe_production/session_host.py` | modify | `llm_for=None` keyword |
| `templates/inscribe/template.toml` | modify | `mode = "recording"` on the production `interview-round` |
| `blocks/condense/__init__.py` | modify | `interview_ended` trigger, `interviews[]`, `condense_no_llm` |
| `surfaces/inscribe_production/dashboard.py` | rewrite | progress monitor and ticker |
| `surfaces/inscribe_production/tokens.css` | create (generated) | token copy for the monitor |
| `surfaces/inscribe_production/monitor.css` | create | monitor look, `var(--ct-*)` only |
| `surfaces/inscribe_production/monitor.js` | create | soft reload, keeps open `<details>` |
| `surfaces/design/tests/test_no_hardcoded_colors.py` | modify | `"inscribe_production"` in `GENERATED_SURFACE_COPIES` |
| `surfaces/inscribe_production/states.toml` | modify | 44 states |
| `surfaces/inscribe_production/design_gate.py` | modify | two groups, monitor server, seeding, `--all` |
| `surfaces/inscribe_production/tests/conftest.py` | modify | `make_host` builder fixture |
| tests | create/modify | listed per task |

---

### Task 1: Text tables — complete `[en]`, new sections in both languages

**Files:**
- Modify: `surfaces/inscribe_production/page-text.toml`
- Create: `surfaces/inscribe_production/tests/test_page_text.py`

**Interfaces:**
- Produces: `page.page_text("en")` returns every section with English values, including the new sections `phase_intro`, `phase_needs`, `workbench`, `script`, `monitor` and the keys `page.tab_workbench`, `page.tab_script`. Later tasks read exactly these keys:
  - `page`: `tab_workbench`, `tab_script`
  - `phase_intro`: `head` (fields `{number}`, `{total}`, `{name}`), `needs` (field `{needs}`)
  - `phase_needs`: one key per production phase id
  - `workbench`: `hint`, `empty`, `interview_short` (`{name}`, `{shorts}`), `interview_fallback` (`{n}`), `place`, `time`, `cast`, `scenes`, `card` (`{n}`, `{title}`)
  - `script`: `heading` (`{title}`), `empty`, `downloads`, `scenes`
  - `monitor`: `heading`, `as_of` (`{time}`), `ticker_link`, `act` (`{number}`, `{total}`, `{name}`), `interviews`, `terms`, `questions`, `log`, `counts` (`{interviews}`, `{terms}`, `{questions}`), `phase_change` (`{time}`, `{from}`, `{to}`, `{cause}`), `tool_ok` / `tool_failed` (`{time}`, `{tool}`, `{block}`), `bots`, `bot_columns` (pipe-separated), `no_model`, `nothing_yet`, `no_groups`, `ticker_heading`, `ticker_empty`

- [ ] **Step 1: Write the failing test**

`surfaces/inscribe_production/tests/test_page_text.py`:

```python
# CoThinker — InScribe production surface: the text tables are complete in English
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_page_text.py"""
from __future__ import annotations

import re
import string
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TEXT = tomllib.loads((REPO / "surfaces" / "inscribe_production" / "page-text.toml").read_text(encoding="utf-8"))
TEMPLATE = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
PRODUCTION_PHASES = [p["id"] for p in TEMPLATE["phases"] if p["format"] == "production"]

# Values that are the same word in both languages.
SAME_IN_BOTH = {
    ("page", "tab_chat"), ("page", "tab_cothinker"),
    ("chat", "interview_pause"), ("js_chat", "interview_pause"),
    ("js_selection", "card_yes"), ("script", "downloads"),
    ("workbench", "interview_short"), ("monitor", "no_model"),
    ("js_chat", "sprache_text"), ("js_chat", "uhr"),
}
GERMAN = re.compile(r"Zuh(oe|ö)ren|H(oe|ö)rt|Beenden|aufnehmen|Handy|bitte|nicht|noch|Gruppe|Seite|Rueckgaengig|Abkürzung|Schließen")

NEW_KEYS = {
    "phase_intro": {"head", "needs"},
    "phase_needs": set(PRODUCTION_PHASES),
    "workbench": {"hint", "empty", "interview_short", "interview_fallback", "place", "time",
                  "cast", "scenes", "card"},
    "script": {"heading", "empty", "downloads", "scenes"},
    "monitor": {"heading", "as_of", "ticker_link", "act", "interviews", "terms", "questions",
                "log", "counts", "phase_change", "tool_ok", "tool_failed", "bots", "bot_columns",
                "no_model", "nothing_yet", "no_groups", "ticker_heading", "ticker_empty"},
}


def _fields(value: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(value) if name}


def test_every_german_key_has_an_english_value():
    missing = [f"{sec}.{key}" for sec, vals in TEXT["de"].items() for key in vals
               if key not in TEXT.get("en", {}).get(sec, {})]
    assert missing == []


def test_english_and_german_tables_have_the_same_keys():
    de = {(s, k) for s, v in TEXT["de"].items() for k in v}
    en = {(s, k) for s, v in TEXT["en"].items() for k in v}
    assert de == en


def test_english_values_are_not_the_german_ones():
    same = [f"{sec}.{key}" for sec, vals in TEXT["de"].items() for key, value in vals.items()
            if (sec, key) not in SAME_IN_BOTH and TEXT["en"][sec][key] == value]
    assert same == []


def test_no_known_german_word_in_the_english_table():
    hits = [f"{sec}.{key}" for sec, vals in TEXT["en"].items() for key, value in vals.items()
            if GERMAN.search(value)]
    assert hits == []


def test_english_values_keep_the_format_fields_of_the_german_ones():
    differ = [f"{sec}.{key}" for sec, vals in TEXT["de"].items() for key, value in vals.items()
              if _fields(value) != _fields(TEXT["en"][sec][key])]
    assert differ == []


def test_new_sections_exist_in_both_languages_with_exactly_their_keys():
    for language in ("de", "en"):
        for section, keys in NEW_KEYS.items():
            assert set(TEXT[language][section]) == keys, (language, section)
        assert {"tab_workbench", "tab_script"} <= set(TEXT[language]["page"]), language


def test_interview_labels_follow_the_original_english_wording():
    en = TEXT["en"]
    assert en["chat"]["interview_on"] == "Start interview"
    assert en["js_chat"]["interview_an"] == "Start interview"
    assert en["js_chat"]["interview_weiter"] == "▶ Continue"
    assert en["js_chat"]["interview_fremd"] == "Interview open · this phone isn't recording"
    assert en["page"]["tab_workbench"] == "Workbench"
    assert en["page"]["tab_script"] == "Script"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_page_text.py`
Expected: FAIL — `KeyError: 'en'` / missing keys.

- [ ] **Step 3: Implement**

In `page-text.toml`:

1. Update the header comment: the file now holds a German table (the previous application's wording) and an English table; a missing key falls back to `de`.
2. Add to `[de.page]`: `tab_workbench = "Werkbank"`, `tab_script = "Textbuch"`.
3. Append these German sections after `[de.js_selection]`:

```toml
[de.phase_intro]
head = "Phase {number} von {total} · {name}"
needs = "Was es braucht: {needs}"

[de.phase_needs]
terms = "die im Plenum gesammelten Begriffe"
questions = "die Begriffe aus Phase 1"
interviews = "die Fragenliste und ein Handy, das aufnehmen kann"
frame = "die Auswertungen der Interviews"
selection = "der Rahmen und die Auswertungen der Interviews"
cards = "die Szenen des Rahmens"
script = "die Szenenkarten"

[de.workbench]
hint = "Um etwas zu ändern, sagt es einfach dem Bot im Chat."
empty = "Hier ist noch nichts."
interview_short = "{name} · {shorts}"
interview_fallback = "Interview {n}"
place = "Ort"
time = "Zeit"
cast = "Figuren"
scenes = "Szenen"
card = "Karte {n} · {title}"

[de.script]
heading = "{title} — Probenansicht"
empty = "Noch keine Szene — das Stück erscheint hier, sobald es eine gibt."
downloads = "Downloads"
scenes = "Szenen"

[de.monitor]
heading = "Fortschritt aller Gruppen"
as_of = "Stand {time}"
ticker_link = "Ticker"
act = "Akt {number}/{total} · {name}"
interviews = "Aus den Interviews"
terms = "Begriffe"
questions = "Fragen"
log = "Protokoll"
counts = "Ausgewertete Interviews: {interviews} · Begriffe: {terms} · Fragen: {questions}"
phase_change = "{time} {from} → {to} ({cause})"
tool_ok = "{time} {tool} ({block}) ok"
tool_failed = "{time} {tool} ({block}) fehlgeschlagen"
bots = "Bot-Zuordnung"
bot_columns = "Gruppe|Agent|Modell|Letzter Phasenwechsel"
no_model = "—"
nothing_yet = "Noch nichts entschieden."
no_groups = "Noch keine Gruppe gestartet."
ticker_heading = "Regie-Ticker"
ticker_empty = "Noch keine Einträge."
```

4. Append the complete English table (every `de` key, same sections, same format fields):

```toml
[en.chat]
title = "Chat with the theatre bot"
empty = "Nothing here yet. Write to me what you want to start with."
input = "Just write or speak – or tap a shortcut"
input_question = "Say what should change about the question …"
input_setting = "Tell us your idea …"
send = "Send"
shortcut = "Shortcut:"
undo = "Undo"
to_group_page = "To the group page"
close_image = "Close"
interview_on = "Start interview"
interview_end = "■ Stop"
interview_pause = "⏸ Pause"
interview_foreign = "Interview open · this phone isn't recording"
interview_here = "▶ Record on this phone"
listen_on = "Start listening"
listen_on_cothinker = "Start listening for CoThinker"
listen_done = "Discussion done"
listen_blocked = "An interview is still open - tap {beenden} first."
ptt = "Hold to talk"
ptt_swipe = "swipe left to cancel"
ptt_discard = "Discard recording"
no_script = "Chat and recording need JavaScript on this page. The group page and the script work without it."
rest_submit = "Submit the rest as an interview"
rest_discard = "Discard the rest"
calibration_again = "Measure again"
calibration_meter = "Your voice compared with the room"
calibration_start = "Start measuring"
calibration_speak = "Start speaking"
calibration_retry = "Try again"
calibration_continue = "Continue anyway"
calibration_yes = "Yes, that's right"
calibration_no = "No, again"
calibration_skip = "Skip"
error_empty = "There is nothing there."
error_long = "That is too long for one message."
error_stale = "The page is out of date — please reload it once."
error_request = "Invalid request."
error_button = "I no longer know this button here — please reload."
too_fast = "That was too much at once — wait a moment, then again."
error_network = "No connection — that did not arrive."

[en.page]
tab_chat = "Chat"
tab_workbench = "Workbench"
tab_script = "Script"
tab_cothinker = "CoThinker"
stepper_hint = "Tap a phase to switch."
sheet_stay = "Stay here"
invalid_phase = "This phase does not exist."
unconfirmed_phase = "Please confirm once."
invalid_selection = "This selection is not possible."

[en.js_phase]
missing_hint = "{was} is still missing – continue anyway?"
network_error = "No connection — that did not arrive."
sheet_status_open = "Still open: {was}"
sheet_status_ready = "Ready"
sheet_go_to = "Go to {bezeichnung}"

[en.cothinker]
empty = "Talk in the chat — the thoughts appear here."
listening = "Listening … nothing to add so far."
recording = "A recording is running right now."
back = " — back to the current view"
new_prefix = "new: "
age = "{minuten} min ago"
selection_counter = "{ja} kept · {nein} dropped · {schaerfen} to rephrase · {offen} open"
selection_yes = "Keep"
selection_no = "Drop"
selection_sharpen = "Rephrase"
selection_done = "Done sorting – open ones count as kept"
sharpening_counter = "{ja} in · {nein} dropped · {offen} open"

[en.cothinker_state]
listens = "listening"
transcribes = "transcribing"
thinks = "thinking"
silent = "listened, nothing to add right now"
buffer = "{n} segments buffered on the phone"

[en.js_chat]
tippt = "typing …"
sprache = "Voice message ({dauer})"
sprache_laeuft = "{dauer} · being transcribed …"
sprache_text = "🎤 {dauer} · {text}"
datei = "File: {name}"
interview_an = "Start interview"
interview_aus = "Stop recording"
interview_pause = "⏸ Pause"
interview_weiter = "▶ Continue"
interview_laeuft = "● Interview running · {zeit}"
interview_pausiert = "Paused · {zeit}"
interview_enden = "■ Stop"
interview_fremd = "Interview open · this phone isn't recording"
interview_hier = "▶ Record on this phone"
interview_hier_sicher = "Is another phone already recording? If not, tap again"
interview_enden_sicher = "Stop the interview for everyone? Tap again"
interview_startet = "● Starting mic … · {zeit}"
diskussion_an = "Start listening"
diskussion_an_cothinker = "Start listening for CoThinker"
diskussion_laeuft = "Listening ({zeit})"
diskussion_gesperrt = "An interview is still open - tap ■ Stop first."
warte_eins = "One piece is uploading …"
warte_mehr = "{n} pieces are uploading …"
warte_modus = "Recording — {n} piece(s) waiting until the bot has opened the interview."
warte_netz = "No connection — {n} open, I keep trying …"
fehler_netz = "No connection — that did not arrive."
upload_warnung = "The recording does not reach the server — your audio stays on this phone, do not close the page."
fehler_mikro = "This does not work without a microphone — please allow access."
verlassen = "Something is still recording or uploading."
uhr = "● {zeit}"
modus_weg = "The interview was ended, the recording has stopped. {n} piece(s) have not arrived yet."
modus_weg_leer = "The interview was ended, the recording has stopped."
nachreichen_spaeter = "Another interview is running right now — you can submit this once it has ended."
mitlauf_hinweis = "Check the transcript in the chat — if words are missing, hold the phone closer."
ptt_hinweis = "Press and hold to talk, slide up to lock."
abkuerzung = "Shortcut:"
undo = "Undo"
kal_ankuendigung = "Put this phone in the middle of the table, where it will stay during the conversation. Sit the way you will sit while talking — do not lean in and do not speak into the phone. We test it exactly like the real situation. When you press the button below, please be completely quiet for 5 seconds — then one of you says a sentence at normal volume."
kal_start_knopf = "Start measuring"
kal_stille = "Quiet for {s} more seconds — we are measuring the room …"
kal_sprechen_ankuendigung = "Silence measured. Now one of you says a sentence at normal volume — ideally the person sitting furthest from the phone. Speak from your seat, at normal volume, not into the phone. Press the button, then start speaking."
kal_sprechen_knopf = "Start speaking"
kal_hoeren = "I am listening … start whenever you are ready."
kal_nichts_gehoert = "We heard nothing — try again?"
kal_messen_knopf = "Measure again"
kal_zu_leise = "That was too quiet to be understood reliably."
kal_zu_leise_1 = "Put the phone closer to the middle and speak a little louder — then try again."
kal_zu_leise_2 = "The room is too big or too loud for one phone in the middle. Pass the phone around: whoever speaks holds it (or puts it next to them). Then try again."
kal_nochmal_knopf = "Try again"
kal_weiter_trotzdem = "Continue anyway"
kal_transkribiert_warten = "The test sentence is being transcribed …"
kal_bestaetigung = "We heard: “{transkript}”. Is that right?"
kal_ja_knopf = "Yes, that's right"
kal_nein_knopf = "No, again"
kal_floor_hinweis = "The room is loud, or the phone is far away — put it closer to the speakers."
kal_erfolg = "Room measured ✓ — you are ready."
kal_erfolg_diskussion = "Room measured ✓ — now discuss your terms. Say one sentence per term on why you chose it; that way I understand it correctly."
kal_skip_knopf = "Skip"
kal_balken_label = "Your voice compared with the room"
kal_herumreichen_erinnerung = "Remember: pass the phone to the person who is speaking."
ziel_buehne_knopf = "🗂 Sort passages"

[en.js_effects]
rec_ruht = "Tap once to start."
rec_startet = "The microphone is being opened …"
rec_laeuft = "Recording."
rec_laedt = "The last pieces are still going out."
rec_pausiert = "Paused – nothing is being recorded."
rec_fremd = "Is another phone recording? Then do not tap anything here."
leitfaden = "Guide"
naechstes = "Next: {was}"
naechste_phase = "Phase {bezeichnung}"
belohnung_akt = "Act complete."
belohnung_akt_satz = "{akt} is done. On we go."
belohnung_aufnahme = "The interview is in."
belohnung_aufnahme_satz = "Recorded and on its way to the write-up."

[en.js_selection]
card_yes = "Yes, save card"

[en.phase_intro]
head = "Phase {number} of {total} · {name}"
needs = "What it takes: {needs}"

[en.phase_needs]
terms = "the terms collected in the plenary"
questions = "the terms of phase 1"
interviews = "the question list and a phone that can record"
frame = "the interview write-ups"
selection = "the frame and the interview write-ups"
cards = "the scenes of the frame"
script = "the scene cards"

[en.workbench]
hint = "To change something, just tell the bot in the chat."
empty = "Nothing here yet."
interview_short = "{name} · {shorts}"
interview_fallback = "Interview {n}"
place = "Place"
time = "Time"
cast = "Cast"
scenes = "Scenes"
card = "Card {n} · {title}"

[en.script]
heading = "{title} — rehearsal view"
empty = "No scene yet — the play will be here as soon as there is one."
downloads = "Downloads"
scenes = "Scenes"

[en.monitor]
heading = "Progress of all groups"
as_of = "As of {time}"
ticker_link = "Ticker"
act = "Act {number}/{total} · {name}"
interviews = "From the interviews"
terms = "Terms"
questions = "Questions"
log = "Log"
counts = "Interviews written up: {interviews} · Terms: {terms} · Questions: {questions}"
phase_change = "{time} {from} → {to} ({cause})"
tool_ok = "{time} {tool} ({block}) ok"
tool_failed = "{time} {tool} ({block}) failed"
bots = "Bot assignment"
bot_columns = "Group|Agent|Model|Last phase change"
no_model = "—"
nothing_yet = "Nothing decided yet."
no_groups = "No group has started yet."
ticker_heading = "Director's ticker"
ticker_empty = "No entries yet."
```

If `test_english_values_are_not_the_german_ones` names a key whose English word really equals the German one, add the pair to `SAME_IN_BOTH` (and say so in the commit message); never copy German into `en`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_page_text.py`
Expected: `7 passed`

Run: `python3 -m pytest -q surfaces/inscribe_production`
Expected: all pass. A failure where a test asserted a German label on an `en` group: change the assertion to the English value of the same key.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/page-text.toml surfaces/inscribe_production/tests/test_page_text.py
git commit -s -m "feat(inscribe-production): complete English text table and the new page sections"
```

---

### Task 2: `progress.py` — pure readers over a group's intents

**Files:**
- Create: `surfaces/inscribe_production/progress.py`
- Create: `surfaces/inscribe_production/tests/test_progress_readers.py`

**Interfaces:**
- Consumes: `shared.surface.ViewIntent(id, block, kind, audience, payload)`, `shared.session_runtime.ARTEFACT_NAME`.
- Produces (all take `intents: Sequence[ViewIntent]`):
  - `terms_of(intents) -> list[str]`
  - `questions_of(intents) -> list[str]`
  - `interviews_of(intents) -> list[dict]` — each `{"id": str|None, "name": str|None, "summary": str, "findings": [{"topic","short","quote"}]}`
  - `piece_of(intents) -> Mapping | None` — a `piece_summary` payload
  - `script_of(intents, exists: Callable[[str], bool]) -> list[ScriptFile]`, `ScriptFile(language: str, format: str, name: str)` frozen dataclass
  - `is_recording(intents) -> bool`
  - `interview_label(entry: Mapping, index: int, text: Mapping[str, str]) -> str` (`index` 1-based; uses `text["interview_fallback"]`)
  - `short_forms(entry: Mapping, limit: int = 3) -> list[str]`
  - constants `TERMS_BOARD = "terms:board"`, `WORDS_CONFIRMED = "words-confirmed"`, `QUESTIONS = "choices:questions"`, `INTERVIEWS = "condense:interview"`, `PIECE_PREFIX = "piece:"`, `SCRIPT_PREFIX = "export:script:"`, `RECORDING_BLOCK = "interview-round"`, `RECORDING_KEY = "interview:recording"`

- [ ] **Step 1: Write the failing test**

`surfaces/inscribe_production/tests/test_progress_readers.py`:

```python
# CoThinker — InScribe production surface: readers over a group's intents
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Payloads are built by the blocks' own view functions where one exists
(allowed here: tests are outside the import boundary).

python3 -m pytest -q surfaces/inscribe_production/tests/test_progress_readers.py
"""
from __future__ import annotations

from blocks.choice_list.views import build_view
from blocks.piece_model.views import piece_summary
from shared.surface import ViewIntent
from surfaces.inscribe_production import progress


def _intent(intent_id, payload, kind="artefact", block="b"):
    return ViewIntent(id=intent_id, block=block, kind=kind, audience="room", payload=payload)


def _questions(rows):
    items = {f"q{n}": {"text": text, "state": state} for n, (text, state) in enumerate(rows, 1)}
    data = {"title": "Questions", "groups": [{"heading": "", "items": list(items)}],
            "items": items, "allow_edit": True, "done_label": "Done"}
    return _intent("choices:questions", build_view("questions", data), kind="choice_list")


def test_terms_come_from_the_board_first():
    board = _intent("terms:board", {"terms": [{"term": "harbour"}, {"term": "night shift"}],
                                    "selectable": False}, kind="choice_list")
    confirmed = _intent("words-confirmed", {"confirmed": ["other"]})
    assert progress.terms_of([confirmed, board]) == ["harbour", "night shift"]


def test_terms_fall_back_to_the_confirmed_words_then_to_nothing():
    assert progress.terms_of([_intent("words-confirmed", {"confirmed": ["a", "b"]})]) == ["a", "b"]
    assert progress.terms_of([]) == []


def test_questions_keep_order_and_drop_rejected_rows():
    intent = _questions([("Who opens?", "accepted"), ("Why?", "rejected"), ("When?", "open")])
    assert progress.questions_of([intent]) == ["Who opens?", "When?"]


def test_interviews_read_the_list_and_the_older_single_shape():
    listed = _intent("condense:interview", {
        "mode": "interview", "summary": "S2", "findings": [],
        "interview": {"id": "iv-2", "name": "Interview 2"},
        "interviews": [
            {"id": "iv-1", "name": "Interview 1", "summary": "S1",
             "findings": [{"topic": "t", "short": "work", "quote": "q"}]},
            {"id": "iv-2", "name": "Interview 2", "summary": "S2", "findings": []}]})
    got = progress.interviews_of([listed])
    assert [i["id"] for i in got] == ["iv-1", "iv-2"]
    assert got[0]["findings"] == [{"topic": "t", "short": "work", "quote": "q"}]
    single = _intent("condense:interview", {"mode": "interview", "summary": "S", "findings": []})
    assert progress.interviews_of([single]) == [
        {"id": None, "name": None, "summary": "S", "findings": []}]
    assert progress.interviews_of([]) == []


def test_interview_label_and_short_forms():
    text = {"interview_fallback": "Interview {n}"}
    entry = {"name": None, "findings": [{"short": s} for s in ("a", "", "b", "c", "d")]}
    assert progress.interview_label(entry, 2, text) == "Interview 2"
    assert progress.interview_label({"name": "Baker"}, 2, text) == "Baker"
    assert progress.short_forms(entry) == ["a", "b", "c"]


def test_piece_is_any_piece_artefact():
    piece = {"rev": 1, "title": "Night harbour", "frame": {"place": "a quay", "time": "dawn"},
             "cast": [{"id": "c1", "name": "Ada"}],
             "scenes": [{"order": 1, "phase": "opening", "title": "Arrival"}]}
    intent = _intent("piece:summary", piece_summary(piece))
    assert progress.piece_of([intent])["title"] == "Night harbour"
    assert progress.piece_of([_intent("piece:summary", "not a mapping")]) is None


def test_script_lists_only_existing_files():
    a = _intent("export:script:en:md", {"name": "script-en.md", "artefact": "script-en.md",
                                        "kind": "script", "language": "en", "format": "md"})
    b = _intent("export:script:de:md", {"name": "script-de.md", "artefact": "script-de.md",
                                        "kind": "script", "language": "de", "format": "md"})
    got = progress.script_of([a, b], lambda name: name == "script-en.md")
    assert got == [progress.ScriptFile("en", "md", "script-en.md")]


def test_recording_needs_the_interview_round_block():
    on = ViewIntent(id="status", block="interview-round", kind="status", audience="room",
                    payload={"interview:recording": True})
    other = ViewIntent(id="status", block="status-line", kind="status", audience="room",
                       payload={"interview:recording": True})
    off = ViewIntent(id="status", block="interview-round", kind="status", audience="room",
                     payload={"interview:recording": False})
    assert progress.is_recording([on]) is True
    assert progress.is_recording([other]) is False
    assert progress.is_recording([off]) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_progress_readers.py`
Expected: FAIL — `ImportError: cannot import name 'progress'`.

- [ ] **Step 3: Implement**

`surfaces/inscribe_production/progress.py`:

```python
# CoThinker — InScribe production surface: what a group has produced so far
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Pure readers over a group's board, in the payload shapes the blocks emit
(issue #347). The Workbench, the Script tab and the operator monitor all
read through here, so the three never disagree about a group's terms,
questions or interviews. Nothing here writes to the board."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping, Sequence

from shared.session_runtime import ARTEFACT_NAME
from shared.surface import ViewIntent

TERMS_BOARD = "terms:board"
WORDS_CONFIRMED = "words-confirmed"
QUESTIONS = "choices:questions"
INTERVIEWS = "condense:interview"
PIECE_PREFIX = "piece:"
SCRIPT_PREFIX = "export:script:"
RECORDING_BLOCK = "interview-round"
RECORDING_KEY = "interview:recording"


def _payload(intent: ViewIntent) -> Mapping:
    return intent.payload if isinstance(intent.payload, Mapping) else {}


def _by_id(intents: Sequence[ViewIntent], intent_id: str) -> ViewIntent | None:
    return next((i for i in intents if i.id == intent_id), None)


def _term(item: object) -> str | None:
    if isinstance(item, Mapping):
        item = item.get("term")
    return item.strip() or None if isinstance(item, str) else None


def terms_of(intents: Sequence[ViewIntent]) -> list[str]:
    for intent_id, key in ((TERMS_BOARD, "terms"), (WORDS_CONFIRMED, "confirmed")):
        found = _by_id(intents, intent_id)
        if found is not None:
            return [t for t in (_term(x) for x in _payload(found).get(key) or []) if t]
    return []


def questions_of(intents: Sequence[ViewIntent]) -> list[str]:
    listing = _by_id(intents, QUESTIONS)
    out: list[str] = []
    for group in _payload(listing).get("groups") or [] if listing else []:
        for row in group.get("rows") or [] if isinstance(group, Mapping) else []:
            if (isinstance(row, Mapping) and row.get("state") != "rejected"
                    and isinstance(row.get("text"), str)):
                out.append(row["text"])
    return out


def _interview(entry: Mapping) -> dict:
    findings = [{"topic": str(f.get("topic") or ""), "short": str(f.get("short") or ""),
                 "quote": str(f.get("quote") or "")}
                for f in entry.get("findings") or [] if isinstance(f, Mapping)]
    return {"id": entry.get("id"), "name": entry.get("name"),
            "summary": str(entry.get("summary") or ""), "findings": findings}


def interviews_of(intents: Sequence[ViewIntent]) -> list[dict]:
    written = _by_id(intents, INTERVIEWS)
    if written is None:
        return []
    payload = _payload(written)
    listed = payload.get("interviews")
    if isinstance(listed, list):
        return [_interview(e) for e in listed if isinstance(e, Mapping)]
    if payload.get("summary") or payload.get("findings"):   # written before `interviews` existed
        return [_interview({**payload, "id": None, "name": None})]
    return []


def interview_label(entry: Mapping, index: int, text: Mapping[str, str]) -> str:
    name = entry.get("name")
    return name if isinstance(name, str) and name else text["interview_fallback"].format(n=index)


def short_forms(entry: Mapping, limit: int = 3) -> list[str]:
    return [f["short"] for f in entry.get("findings") or []
            if isinstance(f, Mapping) and f.get("short")][:limit]


def piece_of(intents: Sequence[ViewIntent]) -> Mapping | None:
    for intent in intents:
        if (intent.id.startswith(PIECE_PREFIX) and intent.kind == "artefact"
                and isinstance(intent.payload, Mapping)):
            return intent.payload
    return None


@dataclass(frozen=True)
class ScriptFile:
    language: str
    format: str
    name: str


def script_of(intents: Sequence[ViewIntent], exists: Callable[[str], bool]) -> list[ScriptFile]:
    out = []
    for intent in intents:
        if not intent.id.startswith(SCRIPT_PREFIX) or intent.kind != "artefact":
            continue
        payload = _payload(intent)
        name = payload.get("name") or payload.get("artefact")
        if isinstance(name, str) and ARTEFACT_NAME.match(name) and exists(name):
            out.append(ScriptFile(str(payload.get("language") or ""),
                                  str(payload.get("format") or ""), name))
    return out


def is_recording(intents: Sequence[ViewIntent]) -> bool:
    return any(i.block == RECORDING_BLOCK and i.kind == "status"
               and _payload(i).get(RECORDING_KEY) is True for i in intents)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_progress_readers.py tests/test_import_boundaries.py`
Expected: all pass (`8 passed` for the new file).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/progress.py surfaces/inscribe_production/tests/test_progress_readers.py
git commit -s -m "feat(inscribe-production): read terms, questions, interviews, piece and script from the board"
```

---

### Task 3: Fixture data and seeding (`fixtures/progress.toml`, `fixture.py`)

**Files:**
- Create: `surfaces/inscribe_production/fixtures/progress.toml`
- Create: `surfaces/inscribe_production/fixture.py`
- Create: `surfaces/inscribe_production/tests/test_fixture.py`
- Modify: `surfaces/inscribe_production/tests/conftest.py` (add `make_host`)

**Interfaces:**
- Consumes: `progress.*` constants (Task 2), `Group` (`session_host.py`), `group.runtime.intents.put/remove/current`.
- Produces:
  - `fixture.FIXTURE: Path`, `fixture.load(path=FIXTURE) -> dict` (top-level keys `group-a`, `group-b`)
  - `fixture.SECTION_PHASE = {"terms": "terms", "questions": "questions", "interviews": "interviews", "piece": "frame", "script": "script"}`
  - `fixture.seed(group, phase_id: str, data: Mapping) -> None` — idempotent; puts the intents of every section whose phase is at or before `phase_id`, removes the others, writes/removes the script artefact file
  - `fixture.seed_notes(group, notes: Sequence[str]) -> None` — operator `prompt` intents `note:1..n`
  - payload builders `terms_payload(terms)`, `questions_payload(questions)`, `interviews_payload(interviews)`, `piece_payload(piece)`, `script_payload(language)`
  - `fixture.FixtureLlm` — an `LlmPort` (`complete(system, user, *, timeout_s=60) -> str`) answering the interview prompt with a JSON write-up whose quote is the first six words of the first segment
  - `fixture.fixture_loader(real=frozenset({"interview-round", "condense"}))` -> `Callable[[str], Block]`: real block for those packages, a no-op block otherwise
- conftest fixture `make_host(**kw) -> SessionHost` (a builder; defaults `load=NullBlock`, `operator_token="operator-token"`, `tool_url="http://127.0.0.1:9"`; any other keyword, e.g. `llm_for` from Task 10 on, is passed through unchanged)

- [ ] **Step 1: Write the failing test**

Add to `surfaces/inscribe_production/tests/conftest.py`:

```python
@pytest.fixture
def make_host(tmp_path):
    """A builder: `make_host(load=..., operator_token=..., **more)` -> SessionHost
    on temporary directories with the example instance."""
    from shared import instance as shared_instance
    from surfaces.inscribe_production.session_host import SessionHost

    def build(**kw) -> SessionHost:
        options = {"load": NullBlock, "operator_token": "operator-token",
                   "tool_url": "http://127.0.0.1:9", "log": lambda m: None}
        options.update(kw)
        return SessionHost(data_root=tmp_path / "data",
                           instance=shared_instance.load(REPO / "instances" / "example"),
                           **options)
    return build
```

`surfaces/inscribe_production/tests/test_fixture.py`:

```python
# CoThinker — InScribe production surface: the example data of the design gate
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The fixture writes payloads literally (surfaces may not import blocks);
these tests pin them to what the blocks' own view functions return.

python3 -m pytest -q surfaces/inscribe_production/tests/test_fixture.py
"""
from __future__ import annotations

import json
from pathlib import Path

from blocks.choice_list.views import build_view
from blocks.piece_model.views import piece_summary
from surfaces.inscribe_production import fixture, progress

PHASES = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]


def _ids(group):
    return {i.id for i in group.runtime.intents.current()}


def test_fixture_has_two_groups_with_different_content():
    data = fixture.load()
    assert set(data) == {"group-a", "group-b"}
    assert data["group-a"]["terms"] != data["group-b"]["terms"]
    assert data["group-a"]["questions"] != data["group-b"]["questions"]


def test_questions_payload_is_the_choice_list_view():
    qs = fixture.load()["group-a"]["questions"]
    payload = fixture.questions_payload(qs)
    items = {row["id"]: {"text": row["text"], "state": row["state"]}
             for row in payload["groups"][0]["rows"]}
    data = {"title": payload["title"], "groups": [{"heading": "", "items": list(items)}],
            "items": items, "allow_edit": payload["allow_edit"], "done_label": payload["done_label"]}
    assert payload == build_view("questions", data)


def test_piece_payload_is_the_piece_summary_view():
    piece = fixture.load()["group-a"]["piece"]
    store_shape = {"rev": 1, "title": piece["title"], "frame": dict(piece["frame"]),
                   "cast": [dict(c) for c in piece["cast"]],
                   "scenes": [{"order": s["order"], "phase": s["phase"], "title": s["title"]}
                              for s in piece["scenes"]]}
    assert fixture.piece_payload(piece) == piece_summary(store_shape)


def test_interviews_payload_has_the_condense_keys():
    payload = fixture.interviews_payload(fixture.load()["group-a"]["interviews"])
    assert set(payload) == {"mode", "summary", "findings", "interview", "interviews"}
    assert payload["interview"]["id"] == payload["interviews"][-1]["id"]


def test_seed_puts_sections_up_to_the_phase_and_is_idempotent(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    fixture.seed(group, "interviews", data)
    fixture.seed(group, "interviews", data)
    intents = group.runtime.intents.current()
    assert progress.terms_of(intents) == data["terms"]
    assert progress.questions_of(intents) == data["questions"]
    assert len(progress.interviews_of(intents)) == len(data["interviews"])
    assert progress.piece_of(intents) is None
    assert not any(i.id.startswith("export:script:") for i in intents)


def test_seed_removes_later_phases(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    fixture.seed(group, "script", data)
    artefact = Path(group.runtime.cfg.session_dir) / "artefacts" / "script-en.md"
    assert artefact.is_file() and "export:script:en:md" in _ids(group)
    fixture.seed(group, "terms", data)
    assert _ids(group) & {"choices:questions", "condense:interview", "piece:summary",
                          "export:script:en:md"} == set()
    assert not artefact.exists()


def test_fixture_llm_quotes_the_first_segment():
    reply = json.loads(fixture.FixtureLlm().complete(
        "system", json.dumps({"segments": [{"id": 1, "text": "We open the harbour gate at five every morning"}]})))
    assert reply["findings"][0]["quote"] == "We open the harbour gate at"
    assert reply["summary"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_fixture.py`
Expected: FAIL — `ImportError: cannot import name 'fixture'`.

- [ ] **Step 3: Implement**

`surfaces/inscribe_production/fixtures/progress.toml` (invented content only):

```toml
# CoThinker — InScribe production surface: example content for the design
# gate and the tests (issue #347). Invented groups, invented words.

["group-a"]
terms = ["harbour", "night shift", "waiting", "handover"]
questions = ["What does a normal night look like?", "Who do you hand over to?", "What do you wait for?"]
notes = ["group-a has finished its question list.", "group-a asks for a second phone."]
script_md = """**Scene 1 — Arrival**

The quay before dawn. ADA waits with a lamp.

- ADA: The boat is late again.
- BEN: It always is on Tuesdays.
"""

[["group-a".interviews]]
id = "iv-1"
name = "Interview 1"
summary = "The interviewee described the night shift at the harbour and the long waits between ships."
findings = [
  { topic = "routine", short = "night routine", quote = "We open the gate at five" },
  { topic = "waiting", short = "waiting", quote = "most of the night is waiting" },
]

[["group-a".interviews]]
id = "iv-2"
name = "Interview 2"
summary = "A second voice talked about handing the shift over and what gets lost in it."
findings = [
  { topic = "handover", short = "handover", quote = "you never tell everything" },
]

["group-a".piece]
title = "Night harbour"
frame = { place = "a quay", time = "before dawn" }
cast = [{ id = "c1", name = "Ada" }, { id = "c2", name = "Ben" }]
scenes = [
  { order = 1, phase = "opening", title = "Arrival", has_gap = false },
  { order = 2, phase = "middle", title = "The late boat", has_gap = false },
  { order = 3, phase = "ending", title = "Handover", has_gap = false },
]

["group-b"]
terms = ["market", "early light", "bargaining"]
questions = ["When does your day start?", "What do people argue about?"]
notes = ["group-b is recording its first interview."]
script_md = """**Scene 1 — Stalls**

Morning at the market. CLEO counts crates.
"""

[["group-b".interviews]]
id = "iv-1"
name = "Interview 1"
summary = "A trader explained how prices are set in the first hour of the market."
findings = [
  { topic = "prices", short = "first prices", quote = "the first hour sets the price" },
]

["group-b".piece]
title = "Early market"
frame = { place = "a market square", time = "morning" }
cast = [{ id = "c1", name = "Cleo" }]
scenes = [
  { order = 1, phase = "opening", title = "Stalls", has_gap = false },
  { order = 2, phase = "ending", title = "Closing time", has_gap = false },
]
```

If `test_piece_payload_is_the_piece_summary_view` shows a different `has_gap` for a scene, set that scene's `has_gap` in the TOML to what `piece_summary` returns — the TOML mirrors the block's view, never the reverse.

`surfaces/inscribe_production/fixture.py`:

```python
# CoThinker — InScribe production surface: example content on a group's board
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Seeds a group's board with the intents the production blocks emit, in
their payload shapes, for the design gate and the tests (issue #347).

The payloads are written literally: a surface may not import `blocks.*`
(tests/test_import_boundaries.py). `tests/test_fixture.py` pins each one to
the block's own view function. `FixtureLlm` and `fixture_loader` let the
design gate and the tests run the real interview-round and condense blocks
without a model."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Callable, Mapping, Sequence

from shared.block_registry import load_block
from shared.surface import ViewIntent

from . import progress

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "progress.toml"
FIXTURE_BLOCK = "fixture"
QUESTIONS_LIST_ID = "questions"
PIECE_INTENT = "piece:summary"
#: Section of the fixture -> the production phase that produces it.
SECTION_PHASE = {"terms": "terms", "questions": "questions", "interviews": "interviews",
                 "piece": "frame", "script": "script"}


def load(path: Path = FIXTURE) -> dict:
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))


def terms_payload(terms: Sequence[str]) -> dict:
    return {"terms": [{"term": t} for t in terms], "selectable": False}


def questions_payload(questions: Sequence[str]) -> dict:
    rows = [{"id": f"q{n}", "text": q, "state": "accepted"} for n, q in enumerate(questions, 1)]
    return {"list_id": QUESTIONS_LIST_ID, "title": "Questions",
            "groups": [{"heading": "", "rows": rows}],
            "counter": {"open": 0, "accepted": len(rows), "rejected": 0, "edited": 0,
                        "total": len(rows)},
            "allow_edit": True, "done_label": "Done"}


def interviews_payload(interviews: Sequence[Mapping]) -> dict:
    listed = [{"id": iv["id"], "name": iv["name"], "summary": iv["summary"],
               "findings": [dict(f) for f in iv["findings"]]} for iv in interviews]
    last = listed[-1]
    return {"mode": "interview", "summary": last["summary"], "findings": last["findings"],
            "interview": {"id": last["id"], "name": last["name"]}, "interviews": listed}


def piece_payload(piece: Mapping) -> dict:
    return {"rev": 1, "title": piece["title"], "frame": dict(piece["frame"]),
            "cast": [{"id": c["id"], "name": c.get("name", "")} for c in piece["cast"]],
            "scenes": [{"order": s["order"], "phase": s["phase"], "title": s["title"],
                        "has_gap": bool(s.get("has_gap", False))} for s in piece["scenes"]]}


def script_name(language: str) -> str:
    return f"script-{language}.md"


def script_payload(language: str) -> dict:
    name = script_name(language)
    return {"name": name, "artefact": name, "kind": "script", "language": language, "format": "md"}


def _phase_index(group, phase_id: str) -> int:
    return [p.id for p in group.runtime.cfg.template.phases].index(phase_id)


def seed(group, phase_id: str, data: Mapping) -> None:
    """Puts every section produced at or before `phase_id` on the group's
    board and removes the others; safe to call in any order, any number of
    times."""
    board = group.runtime.intents
    upto = _phase_index(group, phase_id)
    language = group.language
    artefacts = Path(group.runtime.cfg.session_dir) / "artefacts"
    sections = {
        "terms": (progress.TERMS_BOARD, "choice_list", lambda: terms_payload(data["terms"])),
        "questions": (progress.QUESTIONS, "choice_list", lambda: questions_payload(data["questions"])),
        "interviews": (progress.INTERVIEWS, "artefact", lambda: interviews_payload(data["interviews"])),
        "piece": (PIECE_INTENT, "artefact", lambda: piece_payload(data["piece"])),
        "script": (f"{progress.SCRIPT_PREFIX}{language}:md", "artefact", lambda: script_payload(language)),
    }
    for section, (intent_id, kind, build) in sections.items():
        if _phase_index(group, SECTION_PHASE[section]) <= upto:
            board.put(ViewIntent(id=intent_id, block=FIXTURE_BLOCK, kind=kind,
                                 audience="room", payload=build()))
        else:
            board.remove(intent_id)
    script_file = artefacts / script_name(language)
    if _phase_index(group, SECTION_PHASE["script"]) <= upto:
        artefacts.mkdir(parents=True, exist_ok=True)
        script_file.write_text(data["script_md"], encoding="utf-8")
    elif script_file.exists():
        script_file.unlink()


def seed_notes(group, notes: Sequence[str]) -> None:
    for n, text in enumerate(notes, 1):
        group.runtime.intents.put(ViewIntent(id=f"note:{n}", block=FIXTURE_BLOCK, kind="prompt",
                                             audience="operator", payload={"text": text}))


class FixtureLlm:
    """An `LlmPort` for the interview write-up: a fixed English summary and
    one finding whose quote is the first six words of the first segment (a
    verbatim substring, so condense keeps it)."""

    SUMMARY = ("The group talked with the interviewee about their daily work "
               "and the moments that matter to them.")

    def complete(self, system: str, user: str, *, timeout_s: float = 60) -> str:
        segments = json.loads(user).get("segments") or [{"text": ""}]
        quote = " ".join(str(segments[0].get("text", "")).split()[:6])
        return json.dumps({"summary": self.SUMMARY, "findings": [
            {"topic": "daily work", "short": "daily work", "quote": quote}]})


class _Idle:
    api_version = 1

    def __init__(self, block_id: str) -> None:
        self.id = block_id

    def start(self, ctx, config) -> None:
        pass

    def on_event(self, ev):
        return ()

    def stop(self) -> None:
        pass


def fixture_loader(real: frozenset[str] = frozenset({"interview-round", "condense"})
                   ) -> Callable[[str], object]:
    """The block loader of the design gate and the flow tests: the real
    block for each package in `real`, an idle one for every other."""
    return lambda package: load_block(package) if package in real else _Idle(package)
```

Note: `FixtureLlm.complete` parses `user` as JSON; check `blocks/condense/interview.py:84-89` (`_user_message`) — it sends `{"segments": [{"id","text"}], ...}`. If the key differs, follow that function.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_fixture.py tests/test_import_boundaries.py`
Expected: all pass (`7 passed` for the new file).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/fixtures/progress.toml surfaces/inscribe_production/fixture.py surfaces/inscribe_production/tests/test_fixture.py surfaces/inscribe_production/tests/conftest.py
git commit -s -m "feat(inscribe-production): example progress fixture seeded in the blocks' payload shapes"
```

---

### Task 4: Phase intro message on every phase entry (§4.2)

**Files:**
- Create: `surfaces/inscribe_production/intro.py`
- Modify: `surfaces/inscribe_production/group_view.py` (`__init__`, `sync`)
- Modify: `surfaces/inscribe_production/look-dark.css` (no rule needed unless the coder styles the head; if added, page tokens only)
- Create: `surfaces/inscribe_production/tests/test_phase_intro.py`

**Interfaces:**
- Consumes: `page.page_text`, `page._title`, `PhaseSpec.titles/goal`, `phase:bar` payload `current`.
- Produces: `intro.phase_intro(phases: Sequence[PhaseSpec], current: str, language: str) -> str` — `"**{head}**\n\n{goal}\n\n{needs}"`, empty string for an unknown phase. `GroupView` appends one bot message (`von="bot"`, `typ="text"`, `intent_id=None`) each time `phase:bar.current` differs from the last introduced phase.

- [ ] **Step 1: Write the failing test**

`surfaces/inscribe_production/tests/test_phase_intro.py`:

```python
# CoThinker — InScribe production surface: the intro message of every phase
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_phase_intro.py"""
from __future__ import annotations

import copy
import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import page

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
PHASES = [p for p in TEMPLATE["phases"] if p["format"] == "production"]
TOKEN = "tok-a"


def _bot_texts(client):
    state = client.get(f"/g/{TOKEN}/chat/state").json()
    return [m["text"] for m in state["nachrichten"] if m["von"] == "bot"]


def _goto(client, phase_id):
    r = client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase_id})
    assert r.status_code == 200


@pytest.fixture
def client(make_host):
    host = make_host()
    host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host))


def test_phase_needs_keys_equal_the_template_phase_ids():
    text = tomllib.loads(page.PAGE_TEXT.read_text(encoding="utf-8"))
    ids = [p["id"] for p in PHASES]
    assert list(text["en"]["phase_needs"]) == ids
    assert list(text["de"]["phase_needs"]) == ids


def test_a_fresh_group_shows_the_first_phase_intro(client):
    texts = _bot_texts(client)
    assert texts and texts[0].startswith(f"**Phase 1 of {len(PHASES)} · Terms**")


@pytest.mark.parametrize("number,phase", list(enumerate(PHASES, 1)), ids=[p["id"] for p in PHASES])
def test_each_phase_entry_adds_its_intro(client, number, phase):
    _goto(client, phase["id"])
    last = _bot_texts(client)[-1]
    needs = page.page_text("en")["phase_needs"][phase["id"]]
    assert f"Phase {number} of {len(PHASES)} · {phase['titles']['en']}" in last
    assert phase["goal"]["en"] in last
    assert f"What it takes: {needs}" in last


def test_earlier_intros_stay_and_reentering_adds_a_new_one(client):
    _goto(client, "questions")
    _goto(client, "terms")
    heads = [t.split("**")[1] for t in _bot_texts(client) if t.startswith("**Phase")]
    assert heads == [f"Phase 1 of {len(PHASES)} · Terms", f"Phase 2 of {len(PHASES)} · Questions",
                     f"Phase 1 of {len(PHASES)} · Terms"]


def test_the_intro_words_come_from_the_text_table(client, monkeypatch):
    patched = copy.deepcopy(page._all_text())
    patched["en"]["phase_intro"]["head"] = "STEP {number}/{total} {name}"
    monkeypatch.setattr(page, "_all_text", lambda: patched)
    _goto(client, "questions")
    assert _bot_texts(client)[-1].startswith(f"**STEP 2/{len(PHASES)} Questions**")


def test_the_intro_head_renders_bold(client):
    state = client.get(f"/g/{TOKEN}/chat/state").json()
    assert state["nachrichten"][0]["html"].startswith("<b>Phase 1 of")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_phase_intro.py`
Expected: FAIL — no bot message (`IndexError` / assertion), `phase_needs` test passes already.

- [ ] **Step 3: Implement**

`surfaces/inscribe_production/intro.py`:

```python
# CoThinker — InScribe production surface: the intro message of a phase
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The bot message a group sees on entering a phase (issue #347): phase n
of 7, what the phase is for (the template's goal), what it takes (the
`phase_needs` text of page-text.toml). No words live here."""
from __future__ import annotations

from typing import Sequence

from shared.phases import PhaseSpec

from . import page


def phase_intro(phases: Sequence[PhaseSpec], current: str, language: str) -> str:
    ids = [p.id for p in phases]
    if current not in ids:
        return ""
    spec = phases[ids.index(current)]
    text = page.page_text(language)
    head = text["phase_intro"]["head"].format(
        number=ids.index(current) + 1, total=len(ids), name=page._title(spec.titles, language))
    needs = text["phase_intro"]["needs"].format(needs=text["phase_needs"].get(current, ""))
    return f"**{head}**\n\n{page._title(spec.goal, language)}\n\n{needs}"
```

In `group_view.py`:

- import `from .intro import phase_intro`;
- `__init__`: add `self._introduced: str | None = None`;
- `sync()`: call `self._introduce_phase()` first inside the lock, before the intent loop;
- add:

```python
    def _introduce_phase(self) -> None:
        """One intro bubble per phase entry: whenever the phase bar's current
        phase differs from the one introduced last (forward or back)."""
        bar = self.intent(PHASE_BAR)
        current = bar.payload.get("current") if bar and isinstance(bar.payload, Mapping) else None
        if not isinstance(current, str) or current == self._introduced:
            return
        self._introduced = current
        cfg = self._runtime.cfg
        text = phase_intro(cfg.template.phases, current, cfg.language)
        if text:
            self._append(BOT, text, [])
```

`self.intent(...)` calls `visible_intents()`, which `sync` already uses; the `RLock` allows the nested call.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_phase_intro.py`
Expected: `12 passed`

Run: `python3 -m pytest -q surfaces/inscribe_production`
Expected: all pass. If a test counted chat messages (planning finding B), shift its expected count by the intro and nothing else.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/intro.py surfaces/inscribe_production/group_view.py surfaces/inscribe_production/tests/test_phase_intro.py surfaces/inscribe_production/tests/test_inscribe_production_surface.py
git commit -s -m "feat(inscribe-production): an intro message on every phase entry, words from content"
```

---

### Task 5: Tabs and the Workbench tab (§4.1, §4.3)

**Files:**
- Create: `surfaces/inscribe_production/workbench.py`
- Modify: `surfaces/inscribe_production/page.py` (`TABS`, `tabs_html`, `group_page`)
- Modify: `surfaces/inscribe_production/app.py` (`part` route, `group_page`)
- Modify: `surfaces/inscribe_production/look-dark.css` (`.wb*` rules, page tokens only)
- Modify: `surfaces/inscribe_production/states.toml` comment only if a test needs it (no — states change in Task 13)
- Create: `surfaces/inscribe_production/tests/test_tabs_workbench.py`

**Interfaces:**
- Consumes: `progress.*` (Task 2), `fixture.seed`, `fixture.load` (Task 3), `page.page_text` keys (Task 1).
- Produces:
  - `page.TABS = ("chat", "stand", "textbuch", "buehne")`
  - `page.group_page(title, language, entries, chat, cothinker_html, workbench_html="", script_html="") -> str`
  - `workbench.SECTIONS = {"terms": "terms", "questions": "questions", "interviews": "interviews", "frame": "piece", "selection": "selection", "cards": "cards", "script": "script"}`
  - `workbench.workbench_html(group_id: str, phases: Sequence[PhaseSpec], current: str, language: str, intents: Sequence[ViewIntent], exists: Callable[[str], bool]) -> str`
  - `GET /g/{token}/parts/stand` -> 200, Workbench body

- [ ] **Step 1: Write the failing test**

`surfaces/inscribe_production/tests/test_tabs_workbench.py`:

```python
# CoThinker — InScribe production surface: the tabs and the Workbench
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_tabs_workbench.py"""
from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture

PHASES = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]
TOKEN = "tok-a"


class _Tabs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tabs, self._in = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "button" and a.get("role") == "tab":
            self._in = a["data-tab"]

    def handle_data(self, data):
        if self._in:
            self.tabs.append((self._in, data.strip()))
            self._in = None


class _Phases(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks, self._summary = [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "details" and a.get("class") == "wb-phase":
            self.blocks.append({"n": int(a["data-phase"]), "open": "open" in a, "done": False})
        if tag == "span" and a.get("class") == "wb-done":
            self.blocks[-1]["done"] = True


@pytest.fixture
def setup(make_host):
    host = make_host()
    group = host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host)), group, fixture.load()["group-a"]


def _goto(client, group, data, phase):
    assert client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase}).status_code == 200
    fixture.seed(group, phase, data)


def test_page_has_four_tabs_in_order_with_english_labels(setup):
    client, _group, _data = setup
    parser = _Tabs()
    parser.feed(client.get(f"/g/{TOKEN}/").text)
    assert parser.tabs == [("chat", "Chat"), ("stand", "Workbench"), ("textbuch", "Script"),
                           ("buehne", "CoThinker")]


def test_page_carries_the_two_new_panels_hidden(setup):
    client, _group, _data = setup
    body = client.get(f"/g/{TOKEN}/").text
    assert re.search(r'<section class="panel panel-stand" id="tab-stand" role="tabpanel" hidden>', body)
    assert re.search(r'<section class="panel panel-textbuch" id="tab-textbuch" role="tabpanel" hidden>', body)


@pytest.mark.parametrize("phase", PHASES)
def test_workbench_opens_the_current_phase_and_ticks_earlier_ones(setup, phase):
    client, group, data = setup
    _goto(client, group, data, phase)
    r = client.get(f"/g/{TOKEN}/parts/stand")
    assert r.status_code == 200
    parser = _Phases()
    parser.feed(r.text)
    now = PHASES.index(phase) + 1
    assert [b["n"] for b in parser.blocks] == list(range(1, 8))
    assert [b["n"] for b in parser.blocks if b["open"]] == [now]
    assert [b["n"] for b in parser.blocks if b["done"]] == list(range(1, now))
    assert "To change something, just tell the bot in the chat." in r.text


def test_workbench_shows_terms_questions_interviews_piece_and_cards(setup):
    client, group, data = setup
    _goto(client, group, data, "cards")
    body = client.get(f"/g/{TOKEN}/parts/stand").text
    assert ", ".join(data["terms"]) in body
    for q in data["questions"]:
        assert f"<li>{q}</li>" in body
    assert "Interview 1 · night routine · waiting" in body
    assert data["interviews"][0]["summary"] in body
    assert "Night harbour" in body and "Card 2 · The late boat" in body


def test_workbench_empty_blocks_say_so(setup):
    client, group, data = setup
    _goto(client, group, data, "terms")
    body = client.get(f"/g/{TOKEN}/parts/stand").text
    assert body.count("Nothing here yet.") == 6      # every block but terms


def test_unknown_part_is_still_404(setup):
    client, _group, _data = setup
    assert client.get(f"/g/{TOKEN}/parts/nothing").status_code == 404


def test_workbench_tab_opens_in_chromium(chromium, group_server):
    fixture.seed(group_server.group, "terms", fixture.load()["group-a"])
    page = chromium.new_page()
    try:
        page.goto(group_server.group_url)
        page.click('.tabs button[data-tab="stand"]')
        page.wait_for_selector('#tab-stand details.wb-phase[open][data-phase="1"]', timeout=10000)
    finally:
        page.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_tabs_workbench.py`
Expected: FAIL — tabs are `[("chat","Chat"),("buehne","CoThinker")]`, `parts/stand` 404.

- [ ] **Step 3: Implement**

`page.py`:

```python
TABS = ("chat", "stand", "textbuch", "buehne")   # internal keys of the byte-pinned page script
```

```python
def tabs_html(active: str, text: Mapping[str, str], cothinker_visible: bool) -> str:
    labels = {"chat": text["tab_chat"], "stand": text["tab_workbench"],
              "textbuch": text["tab_script"], "buehne": text["tab_cothinker"]}
    ...  # body unchanged
```

`group_page(..., cothinker_html: str, workbench_html: str = "", script_html: str = "")`: insert between the chat section and the buehne section:

```python
            f'<section class="panel panel-stand" id="tab-stand" role="tabpanel" hidden>\n'
            f'{workbench_html}\n</section>',
            f'<section class="panel panel-textbuch" id="tab-textbuch" role="tabpanel" hidden>\n'
            f'{script_html}\n</section>',
```

`surfaces/inscribe_production/workbench.py`:

```python
# CoThinker — InScribe production surface: the Workbench and Script tabs
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The bodies of the Workbench (`parts/stand`) and Script (`parts/textbuch`)
tabs (issue #347), read-only, from the group's room intents via
`progress.py`. Structure after the original long-format Workbench: a
heading, a hint, one `<details>` per phase, only the current one open."""
from __future__ import annotations

import hashlib
import html
from pathlib import Path
from typing import Callable, Mapping, Sequence

from shared.phases import PhaseSpec
from shared.surface import ViewIntent

from . import page, progress

#: production phase id -> the section its Workbench block shows
SECTIONS = {"terms": "terms", "questions": "questions", "interviews": "interviews",
            "frame": "piece", "selection": "selection", "cards": "cards", "script": "script"}

e = html.escape


def _terms(intents, exists, text) -> str:
    terms = progress.terms_of(intents)
    return f'<p class="wb-terms">{e(", ".join(terms))}</p>' if terms else ""


def _questions(intents, exists, text) -> str:
    qs = progress.questions_of(intents)
    return ('<ol class="wb-questions">' + "".join(f"<li>{e(q)}</li>" for q in qs) + "</ol>") if qs else ""


def _interviews(intents, exists, text) -> str:
    out = []
    for n, iv in enumerate(progress.interviews_of(intents), 1):
        label = progress.interview_label(iv, n, text)
        shorts = progress.short_forms(iv)
        summary = text["interview_short"].format(name=label, shorts=" · ".join(shorts)) if shorts else label
        findings = "".join(f'<li><b>{e(f["topic"])}</b> <q>{e(f["quote"])}</q></li>'
                           for f in iv["findings"] if f["topic"] or f["quote"])
        out.append(f'<details class="wb-interview"><summary>{e(summary)}</summary>'
                   f'<p>{e(iv["summary"])}</p>'
                   + (f'<ul class="wb-findings">{findings}</ul>' if findings else "")
                   + "</details>")
    return "".join(out)


def _piece(intents, exists, text) -> str:
    piece = progress.piece_of(intents)
    if not piece:
        return ""
    frame = piece.get("frame") or {}
    cast = ", ".join(c.get("name", "") for c in piece.get("cast") or [])
    scenes = "".join(f"<li>{e(s.get('title', ''))}</li>" for s in piece.get("scenes") or [])
    return (f'<h3 class="wb-piece-title">{e(piece.get("title", ""))}</h3>'
            f'<p>{e(text["place"])}: {e(frame.get("place", ""))} · '
            f'{e(text["time"])}: {e(frame.get("time", ""))}</p>'
            f'<p>{e(text["cast"])}: {e(cast)}</p>'
            + (f'<p>{e(text["scenes"])}:</p><ol class="wb-scenes">{scenes}</ol>' if scenes else ""))


def _selection(intents, exists, text) -> str:
    return ""        # no block emits the interview selection yet (spec §4.3)


def _cards(intents, exists, text) -> str:
    piece = progress.piece_of(intents)
    scenes = (piece or {}).get("scenes") or []
    items = "".join(f"<li>{e(text['card'].format(n=s.get('order'), title=s.get('title', '')))}</li>"
                    for s in scenes)
    return f'<ul class="wb-cards">{items}</ul>' if items else ""


def _script(intents, exists, text) -> str:
    files = progress.script_of(intents, exists)
    links = "".join(f'<li><a href="files/{e(f.name, quote=True)}">{e(f.name)}</a></li>' for f in files)
    return f'<ul class="wb-script">{links}</ul>' if links else ""


_RENDER = {"terms": _terms, "questions": _questions, "interviews": _interviews, "piece": _piece,
           "selection": _selection, "cards": _cards, "script": _script}


def workbench_html(group_id: str, phases: Sequence[PhaseSpec], current: str, language: str,
                   intents: Sequence[ViewIntent], exists: Callable[[str], bool]) -> str:
    text = page.page_text(language)["workbench"]
    now = [p.id for p in phases].index(current)
    blocks = []
    for index, phase in enumerate(phases):
        body = _RENDER[SECTIONS[phase.id]](intents, exists, text) \
            or f'<p class="wb-empty">{e(text["empty"])}</p>'
        done = '<span class="wb-done">✓</span>' if index < now else ""
        blocks.append(
            f'<details class="wb-phase" data-phase="{index + 1}"{" open" if index == now else ""}>'
            f'<summary>{index + 1} · {e(page._title(phase.titles, language))}{done}</summary>'
            f'{body}</details>')
    return (f'<div class="wb"><h2 class="wb-title">{e(group_id)}</h2>'
            f'<p class="wb-hint">{e(text["hint"])}</p>{"".join(blocks)}</div>')
```

`app.py`:

```python
from . import limits, page, progress, workbench
```

```python
    def artefact_dir(group: Group) -> Path:
        return Path(group.runtime.cfg.session_dir) / "artefacts"

    def workbench_body(group: Group, view: GroupView) -> str:
        view.sync()
        runtime = group.runtime
        return workbench.workbench_html(
            group.group_id, runtime.cfg.template.phases, runtime.phases.current().id,
            group.language, view.visible_intents(), lambda n: (artefact_dir(group) / n).is_file())
```

In `part()` add before the 404, and update the docstring ("the phase bar, the co-thinker view, the Workbench and the Script tab"):

```python
        if name == "stand":
            return html_response(workbench_body(group, view_of(group)))
```

In `group_page` pass `workbench_html=workbench_body(group, view)`.

`look-dark.css`: add `.wb`, `.wb-hint`, `.wb-phase`, `.wb-done`, `.wb-empty`, `.wb-interview`, `.wb-findings` rules. Colours, fonts and sizes only through the page tokens already used in that file (`var(--…)` names from `TOKENS_B`, `page.py:84-94`); spacing may use plain `rem`. No hex, no `rgb(`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_tabs_workbench.py`
Expected: `13 passed` (the Chromium test skips when playwright is absent: `12 passed, 1 skipped`).

Run: `python3 -m pytest -q surfaces/inscribe_production surfaces/design/tests`
Expected: all pass (`test_authored_look_file_writes_no_colour_literal` included).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/workbench.py surfaces/inscribe_production/page.py surfaces/inscribe_production/app.py surfaces/inscribe_production/look-dark.css surfaces/inscribe_production/tests/test_tabs_workbench.py
git commit -s -m "feat(inscribe-production): Workbench and Script tabs next to Chat and CoThinker, Workbench body per phase"
```

---

### Task 6: Script tab body (§4.4)

**Files:**
- Modify: `surfaces/inscribe_production/workbench.py` (add `script_html`)
- Modify: `surfaces/inscribe_production/app.py` (`parts/textbuch`, `group_page`)
- Modify: `surfaces/inscribe_production/look-dark.css` (`.tb*` rules, page tokens only)
- Create: `surfaces/inscribe_production/tests/test_script_tab.py`

**Interfaces:**
- Consumes: `progress.script_of`, `progress.piece_of`, `page.card_markdown`.
- Produces: `workbench.script_html(group_id: str, language: str, intents: Sequence[ViewIntent], artefact_dir: Path) -> str` — root `<div class="tb" data-stempel="<16 hex>">`; `GET /g/{token}/parts/textbuch` -> 200.

- [ ] **Step 1: Write the failing test**

`surfaces/inscribe_production/tests/test_script_tab.py`:

```python
# CoThinker — InScribe production surface: the Script tab
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_script_tab.py"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture

PHASES = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]
TOKEN = "tok-a"
EMPTY = "No scene yet — the play will be here as soon as there is one."


@pytest.fixture
def setup(make_host):
    host = make_host()
    group = host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host)), group, fixture.load()["group-a"]


def _at(client, group, data, phase):
    client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase})
    fixture.seed(group, phase, data)
    r = client.get(f"/g/{TOKEN}/parts/textbuch")
    assert r.status_code == 200
    return r.text


def _stamp(body):
    return re.search(r'data-stempel="([0-9a-f]{16})"', body).group(1)


@pytest.mark.parametrize("phase", PHASES[:-1])
def test_script_tab_is_empty_before_the_script_phase(setup, phase):
    client, group, data = setup
    body = _at(client, group, data, phase)
    assert "group-a — rehearsal view" in body and EMPTY in body


def test_script_tab_shows_the_text_and_the_download(setup):
    client, group, data = setup
    body = _at(client, group, data, "script")
    assert EMPTY not in body
    assert "The boat is late again." in body
    assert 'href="files/script-en.md"' in body
    assert "Arrival" in body                   # scene overview from the piece


def test_the_stamp_changes_with_the_content(setup):
    client, group, data = setup
    before = _stamp(_at(client, group, data, "script"))
    path = Path(group.runtime.cfg.session_dir) / "artefacts" / "script-en.md"
    path.write_text(data["script_md"] + "\n- ADA: One more line.\n", encoding="utf-8")
    after = _stamp(client.get(f"/g/{TOKEN}/parts/textbuch").text)
    assert before != after
    assert _stamp(client.get(f"/g/{TOKEN}/parts/textbuch").text) == after


def test_the_page_carries_the_script_body(setup):
    client, _group, _data = setup
    body = client.get(f"/g/{TOKEN}/").text
    assert re.search(r'id="tab-textbuch"[^>]*hidden>\s*<div class="tb" data-stempel=', body)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_script_tab.py`
Expected: FAIL — `parts/textbuch` 404.

- [ ] **Step 3: Implement**

Append to `workbench.py`:

```python
def script_html(group_id: str, language: str, intents: Sequence[ViewIntent],
                artefact_dir: Path) -> str:
    text = page.page_text(language)["script"]
    files = progress.script_of(intents, lambda n: (artefact_dir / n).is_file())
    md = [f for f in files if f.format == "md"]
    chosen = next((f for f in md if f.language == language), md[0] if md else None)
    content = f'<h2 class="tb-title">{e(text["heading"].format(title=group_id))}</h2>'
    if chosen is None:
        content += f'<p class="tb-empty">{e(text["empty"])}</p>'
    else:
        body = page.card_markdown((artefact_dir / chosen.name).read_text(encoding="utf-8"))
        links = "".join(f'<li><a href="files/{e(f.name, quote=True)}">{e(f.name)}</a></li>'
                        for f in files)
        content += (f'<div class="tb-text">{body}</div>'
                    f'<h3>{e(text["downloads"])}</h3><ul class="tb-downloads">{links}</ul>')
        scenes = ((progress.piece_of(intents) or {}).get("scenes")) or []
        if scenes:
            content += (f'<h3>{e(text["scenes"])}</h3><ol class="tb-scenes">'
                        + "".join(f"<li>{e(s.get('title', ''))}</li>" for s in scenes) + "</ol>")
    stamp = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    return f'<div class="tb" data-stempel="{stamp}">{content}</div>'
```

`app.py`:

```python
    def script_body(group: Group, view: GroupView) -> str:
        view.sync()
        return workbench.script_html(group.group_id, group.language,
                                     view.visible_intents(), artefact_dir(group))
```

In `part()`: `if name == "textbuch": return html_response(script_body(group, view_of(group)))`. In `group_page` pass `script_html=script_body(group, view)`.

`look-dark.css`: `.tb`, `.tb-title`, `.tb-empty`, `.tb-text`, `.tb-downloads`, `.tb-scenes` with page tokens only.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_script_tab.py`
Expected: `9 passed`

Run: `python3 -m pytest -q surfaces/inscribe_production`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/workbench.py surfaces/inscribe_production/app.py surfaces/inscribe_production/look-dark.css surfaces/inscribe_production/tests/test_script_tab.py
git commit -s -m "feat(inscribe-production): Script tab with the exported script, downloads and a change stamp"
```

---

### Task 7: `condense` writes an interview up as soon as it ends (§5.1 step 6, §5.3)

**Files:**
- Modify: `blocks/condense/__init__.py` (`__init__`, `start` interview branch, `_on_interview_event`, `_evaluate_interview`, module docstring)
- Create: `blocks/condense/tests/test_condense_interview_ended.py` (or wherever `main` keeps condense tests at merge time — hotspot PR #165)

**Interfaces:**
- Consumes: event `block_output {"from": "interview-round", "interview_ended": {"id", "name", "segments": [{"speaker", "text"}]}}` (`blocks/interview_round/recording.py:74-75`).
- Produces: artefact intent `condense:interview` payload `{"mode", "summary", "findings", "interview": {"id", "name"}, "interviews": [{"id", "name", "summary", "findings"}, ...]}`; `block_output {"from", "condensed": {"mode": "interview", "summary", "findings", "interview": {"id", "name"}}}`; trace `condense_no_llm` when `ctx.llm is None`.

- [ ] **Step 1: Write the failing test**

`blocks/condense/tests/test_condense_interview_ended.py`:

```python
# CoThinker — condense: an interview is written up as soon as it ends
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q blocks/condense/tests/test_condense_interview_ended.py"""
from __future__ import annotations

import json

from blocks.condense import CondenseBlock
from shared.blocks import BlockContext
from shared.modules import CoreEvent, StateStore

SUMMARY = "The interviewee described the work at the harbour and the long nights there."


class Llm:
    def __init__(self):
        self.calls = 0

    def complete(self, system, user, *, timeout_s=60):
        self.calls += 1
        first = json.loads(user)["segments"][0]["text"]
        return json.dumps({"summary": SUMMARY, "findings": [
            {"topic": "work", "short": f"work {self.calls}", "quote": " ".join(first.split()[:5])}]})


def _block(tmp_path, llm):
    emitted, traced = [], []
    ctx = BlockContext(instance=None, session_dir=tmp_path, state=StateStore(tmp_path / "s"),
                       agent=None, llm=llm, language="en", clock=lambda: 0.0,
                       emit=emitted.append, artefact=lambda n, t: None,
                       trace=lambda event, fields: traced.append(event))
    block = CondenseBlock()
    block.start(ctx, {"mode": "interview"})
    return block, emitted, traced


def _ended(iv_id, name, *texts):
    return CoreEvent("block_output", {"from": "interview-round", "interview_ended": {
        "id": iv_id, "name": name, "segments": [{"speaker": None, "text": t} for t in texts]}})


def test_interview_ended_is_written_up_at_once(tmp_path):
    block, emitted, _ = _block(tmp_path, Llm())
    out = block.on_event(_ended("iv-1", "Interview 1", "We open the harbour gate at five every morning."))
    payload = emitted[-1].payload
    assert emitted[-1].id == "condense:interview"
    assert payload["mode"] == "interview" and payload["summary"] == SUMMARY
    assert payload["findings"] == [{"topic": "work", "short": "work 1", "quote": "We open the harbour gate"}]
    assert payload["interview"] == {"id": "iv-1", "name": "Interview 1"}
    assert [i["id"] for i in payload["interviews"]] == ["iv-1"]
    assert out[0].payload["condensed"]["interview"] == {"id": "iv-1", "name": "Interview 1"}


def test_interviews_accumulate_and_the_existing_keys_show_the_latest(tmp_path):
    block, emitted, _ = _block(tmp_path, Llm())
    block.on_event(_ended("iv-1", "Interview 1", "We open the harbour gate at five every morning."))
    block.on_event(_ended("iv-2", "Interview 2", "Most of the night is waiting for the ships to come."))
    payload = emitted[-1].payload
    assert [(i["id"], i["name"]) for i in payload["interviews"]] == [
        ("iv-1", "Interview 1"), ("iv-2", "Interview 2")]
    assert payload["findings"][0]["short"] == "work 2"
    assert payload["interview"]["id"] == "iv-2"


def test_an_empty_interview_is_not_written_up(tmp_path):
    llm = Llm()
    block, emitted, _ = _block(tmp_path, llm)
    assert block.on_event(_ended("iv-1", "Interview 1")) == ()
    assert emitted == [] and llm.calls == 0


def test_without_a_model_it_traces_and_writes_nothing(tmp_path):
    block, emitted, traced = _block(tmp_path, None)
    assert block.on_event(_ended("iv-1", "Interview 1", "Some words said here today.")) == ()
    assert emitted == [] and traced == ["condense_no_llm"]


def test_the_tick_path_appends_an_unnamed_write_up(tmp_path):
    block, emitted, _ = _block(tmp_path, Llm())
    block.on_event(CoreEvent("segment", {"id": 1, "text": "We open the harbour gate at five every morning."}))
    block.on_event(CoreEvent("action", {"intent_id": "desk:evaluate"}))
    payload = emitted[-1].payload
    assert payload["interviews"][0]["id"] is None and payload["interview"] == {"id": None, "name": None}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q blocks/condense/tests/test_condense_interview_ended.py`
Expected: FAIL — `block_output` with `interview_ended` returns `()`, no emit.

- [ ] **Step 3: Implement**

In `CondenseBlock.__init__` add `self._interviews: list = []`; in the `start` interview branch add `self._interviews = []`.

Replace `_on_interview_event` / `_evaluate_interview`:

```python
    def _on_interview_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        ended = ev.payload.get("interview_ended") if ev.kind == "block_output" else None
        if isinstance(ended, Mapping):
            segments = [{"id": n, "text": str(s.get("text", "")).strip()}
                        for n, s in enumerate(ended.get("segments") or [], 1)
                        if isinstance(s, Mapping) and str(s.get("text", "")).strip()]
            if not segments:
                return ()
            return self._evaluate_interview(self._ctx.clock(), segments,
                                            {"id": ended.get("id"), "name": ended.get("name")})
        if ev.kind == "segment":
            ...  # unchanged
        ...      # tick and desk:evaluate unchanged

    def _evaluate_interview(self, now: float, segments: list | None = None,
                            interview: Mapping | None = None) -> Sequence[CoreEvent]:
        ctx = self._ctx
        if segments is None:
            segments, self._interview_segments = self._interview_segments, []
        self._last_sweep_at = now
        if ctx.llm is None:
            self._trace("condense_no_llm", {"mode": "interview"})
            return ()
        try:
            res = interview_mod.condense_interview(segments, ctx.language, ctx.llm, system=self._system,
                                                   log=lambda event: self._trace(event, {}))
        except Exception as e:  # noqa: BLE001 -- LLM failure: emit nothing
            self._trace("condense_llm_failed", {"mode": "interview", "kind": type(e).__name__})
            return ()
        findings = [{"topic": f.topic, "short": f.short, "quote": f.quote} for f in res.findings]
        which = {"id": (interview or {}).get("id"), "name": (interview or {}).get("name")}
        self._interviews.append({**which, "summary": res.summary, "findings": findings})
        ctx.emit(ViewIntent(id="condense:interview", block=self.id, kind="artefact", audience="room",
                            payload={"mode": "interview", "summary": res.summary, "findings": findings,
                                     "interview": which,
                                     "interviews": [dict(i) for i in self._interviews]}))
        return (CoreEvent("block_output", {"from": self.id, "condensed": {
            "mode": "interview", "summary": res.summary, "findings": findings, "interview": which}}),)
```

Extend the module docstring's `"interview"` bullet: also triggered by a `block_output` carrying `interview_ended` (written up at once); the artefact payload additionally carries `interview` and `interviews` (every write-up so far, in order); without a model it traces `condense_no_llm`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q blocks/condense tests/test_condense_long_wiring.py tests/test_condense_long_boundaries.py`
Expected: all pass (`5 passed` for the new file).

- [ ] **Step 5: Commit**

```bash
git add blocks/condense/__init__.py blocks/condense/tests/test_condense_interview_ended.py
git commit -s -m "feat(condense): write an interview up when it ends and keep every write-up in the payload"
```

---

### Task 8: Monitor data — `group_progress` (§6.1, §6.3, §6.4)

**Files:**
- Modify: `surfaces/inscribe_production/progress.py`
- Create: `surfaces/inscribe_production/tests/test_group_progress.py`

**Interfaces:**
- Consumes: `group.runtime.phases.current()`, `.history() -> [PhaseChange(from_id, to_id, cause, at)]`, `group.runtime.tool_calls_since(0) -> [{tool, block, ok, at}]`, `group.runtime.intents.current()`, `group.profile_dir / "config.yaml"`.
- Produces:

```python
@dataclass(frozen=True)
class GroupProgress:
    group_id: str
    number: int
    total: int
    phase_name: str
    interviews: list      # interviews_of
    terms: list           # terms_of
    questions: list       # questions_of
    phase_changes: list   # [{"from", "to", "cause", "at"}], newest first, <= LOG_LIMIT
    tool_calls: list      # [{"tool", "block", "ok", "at"}], newest first, <= LOG_LIMIT
    bot: dict             # {"role": "main", "model": str | None, "last_change": float | None}

LOG_LIMIT = 20
def room_intents(group) -> list[ViewIntent]          # audience "room" only
def group_progress(group, language: str = "en") -> GroupProgress
```

- [ ] **Step 1: Write the failing test**

`surfaces/inscribe_production/tests/test_group_progress.py`:

```python
# CoThinker — InScribe production surface: one group's progress for the monitor
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_group_progress.py"""
from __future__ import annotations

from shared.surface import ViewIntent
from surfaces.inscribe_production import fixture, progress


def test_progress_of_a_seeded_group(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    group.runtime.advance("interviews", "test")
    fixture.seed(group, "interviews", data)
    got = progress.group_progress(group)
    assert (got.group_id, got.number, got.total, got.phase_name) == ("group-a", 3, 7, "Interviews")
    assert got.terms == data["terms"] and got.questions == data["questions"]
    assert [i["id"] for i in got.interviews] == ["iv-1", "iv-2"]
    assert got.phase_changes[0]["to"] == "interviews"
    assert got.bot["role"] == "main"
    assert got.bot["last_change"] == got.phase_changes[0]["at"]


def test_the_model_comes_from_the_group_profile(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    # the example instance profile sets model.default (instances/example/profiles/main/config.yaml)
    assert progress.group_progress(group).bot["model"] == "example-model"
    (group.profile_dir / "config.yaml").write_text("other: 1\n", encoding="utf-8")
    assert progress.group_progress(group).bot["model"] is None


def test_operator_intents_never_count_as_room_data(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(ViewIntent(id="terms:board", block="x", kind="choice_list",
                                         audience="operator", payload={"terms": [{"term": "secret"}]}))
    assert progress.group_progress(group).terms == []


def test_logs_are_newest_first_and_capped(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    for _ in range(15):
        group.runtime.advance("questions", "test")
        group.runtime.advance("terms", "test")
    changes = progress.group_progress(group).phase_changes
    assert len(changes) == progress.LOG_LIMIT
    assert changes[0]["at"] >= changes[-1]["at"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_group_progress.py`
Expected: FAIL — `AttributeError: module ... has no attribute 'group_progress'`.

- [ ] **Step 3: Implement**

Append to `progress.py` (add `import yaml` and `from .page import _title` at the top):

```python
LOG_LIMIT = 20
AGENT_ROLE = "main"


@dataclass(frozen=True)
class GroupProgress:
    group_id: str
    number: int
    total: int
    phase_name: str
    interviews: list
    terms: list
    questions: list
    phase_changes: list
    tool_calls: list
    bot: dict


def room_intents(group) -> list[ViewIntent]:
    return [i for i in group.runtime.intents.current() if i.audience == "room"]


def _model(group) -> str | None:
    try:
        config = yaml.safe_load((group.profile_dir / "config.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    model = config.get("model") if isinstance(config, Mapping) else None
    value = model.get("default") if isinstance(model, Mapping) else None
    return value if isinstance(value, str) and value else None


def group_progress(group, language: str = "en") -> GroupProgress:
    runtime = group.runtime
    phases = runtime.cfg.template.phases
    current = runtime.phases.current()
    intents = room_intents(group)
    changes = [{"from": c.from_id, "to": c.to_id, "cause": c.cause, "at": c.at}
               for c in reversed(runtime.phases.history())][:LOG_LIMIT]
    calls = [{"tool": c.get("tool"), "block": c.get("block"), "ok": bool(c.get("ok")), "at": c.get("at")}
             for c in reversed(runtime.tool_calls_since(0))][:LOG_LIMIT]
    return GroupProgress(
        group_id=group.group_id, number=[p.id for p in phases].index(current.id) + 1,
        total=len(phases), phase_name=_title(current.titles, language),
        interviews=interviews_of(intents), terms=terms_of(intents), questions=questions_of(intents),
        phase_changes=changes, tool_calls=calls,
        bot={"role": AGENT_ROLE, "model": _model(group),
             "last_change": changes[0]["at"] if changes else None})
```

If `runtime.advance` is not the public name for a phase move, use `runtime.act(UserAction(intent_id=PHASE_BAR, kind="tap", person="test", payload={"to": phase}))` in the tests instead (`shared/session_runtime.py:247-255`). If `test_the_model_comes_from_the_group_profile` fails on the first assertion, check where `materialize_session` writes `config.yaml` (`shared/profiles.py`): if it is not `profile_dir/config.yaml`, read from where it is written; if the model is not copied at all, keep the `None` path and change the test to the `None` expectation, naming it in the PR as the open assumption of spec §11.1.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_group_progress.py`
Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/progress.py surfaces/inscribe_production/tests/test_group_progress.py
git commit -s -m "feat(inscribe-production): per-group progress for the operator monitor"
```

---

### Task 9: Monitor page, ticker, look and reload — replaces the count dashboard (§6.2, §6.5, §6.6, §7)

**Files:**
- Rewrite: `surfaces/inscribe_production/dashboard.py`
- Create: `surfaces/inscribe_production/tokens.css` (generated), `surfaces/inscribe_production/tokens.json` (generated by the same command; commit it only if the other surface copies commit theirs — check `git ls-files surfaces/room_display`)
- Create: `surfaces/inscribe_production/monitor.css`, `surfaces/inscribe_production/monitor.js`
- Modify: `surfaces/design/tests/test_no_hardcoded_colors.py` (`GENERATED_SURFACE_COPIES`)
- Rewrite: `tests/test_inscribe_production_dashboard.py`, `surfaces/inscribe_production/tests/test_dashboard_phase_name.py`

**Interfaces:**
- Consumes: `progress.group_progress`, `progress.GroupProgress` (Task 8), `page.page_text(lang)["monitor"]`.
- Produces:
  - `dashboard.create_app(host, *, operator_language=None, llm=None, state=None, clock=time.time) -> FastAPI` (routes unchanged: `/`, `/dashboard/{token}`, `/dashboard/{token}/ticker`; 404 for a wrong or missing token)
  - `dashboard.monitor_html(progresses: Sequence[GroupProgress], text: Mapping[str, str], as_of: str, workbench: Mapping[str, str] | None = None, language: str = "en", ticker_href: str = "ticker") -> str`
  - `dashboard.ticker_html(entries: Sequence[tuple[str, str]], text: Mapping[str, str]) -> str` — entries newest first
  - `dashboard.MONITOR_RELOAD_MS = 10_000`, `dashboard.TICKER_RELOAD_MS = 60_000`
  - card markup exactly as spec §6.2 (`li.monitor-card[data-group][data-act]`, `p.monitor-act`, `ol.monitor-bar > li.done|current|open`, `section.monitor-interviews|monitor-terms|monitor-questions`, `details.monitor-log`), page-level `details.monitor-bots`
  - `<body data-reload-ms="…">`

- [ ] **Step 1: Write the failing tests**

Rewrite `surfaces/inscribe_production/tests/test_dashboard_phase_name.py` to keep its one still-valid concern (the phase name comes from the template, and the group page labels every phase) on the new card:

```python
# CoThinker — InScribe production surface: phase names on the monitor and the page
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_dashboard_phase_name.py"""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import dashboard

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
PHASES = [p for p in TEMPLATE["phases"] if p["format"] == "production"]


@pytest.mark.parametrize("number,phase", list(enumerate(PHASES, 1)), ids=[p["id"] for p in PHASES])
def test_monitor_card_names_the_phase_from_the_template(make_host, number, phase):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.advance(phase["id"], "test")
    body = TestClient(dashboard.create_app(host)).get("/dashboard/operator-token").text
    assert f'<p class="monitor-act">Act {number}/{len(PHASES)} · {phase["titles"]["en"]}</p>' in body
```

Rewrite `tests/test_inscribe_production_dashboard.py` (keep its `FixedLlm`, `_no_blocks`, `_host`, `_put` helpers and `test_dashboard_requires_operator_token`, `test_translated_operator_text_from_cache` as they are; replace the rest):

```python
def test_monitor_shows_one_card_per_group_in_id_order(tmp_path):
    host = _host(tmp_path)
    host.start_group("group-b", "tok-b", language="en")
    host.start_group("group-a", "tok-a", language="en")
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}").text
    assert body.index('data-group="group-a"') < body.index('data-group="group-b"')
    assert body.count('class="monitor-card"') == 2
    assert "Progress of all groups" in body and "Nothing decided yet." in body
    assert 'href="' in body and "Ticker" in body
    assert body.count('<details class="monitor-bots">') == 1


def test_monitor_without_groups(tmp_path):
    body = TestClient(dashboard.create_app(_host(tmp_path))).get(f"/dashboard/{OPERATOR_TOKEN}").text
    assert "No group has started yet." in body


def test_monitor_reads_room_intents_never_acts(tmp_path, monkeypatch):
    host = _host(tmp_path)
    group = host.start_group("group-a", "tok-a", language="en")
    _put(group, "terms:board", "choice_list", "room", {"terms": [{"term": "harbour"}]})
    monkeypatch.setattr(group.runtime, "act", lambda *a, **k: (_ for _ in ()).throw(AssertionError("acted")))
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}").text
    assert '<section class="monitor-terms"><h3>Terms</h3><p>harbour</p></section>' in body


def test_monitor_shows_as_of_from_the_clock(tmp_path):
    import time
    host = _host(tmp_path)
    fixed = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))
    body = TestClient(dashboard.create_app(host, clock=lambda: fixed)).get(f"/dashboard/{OPERATOR_TOKEN}").text
    assert "As of 14:05" in body


def test_ticker_is_newest_first_and_operator_only(tmp_path):
    host = _host(tmp_path)
    a = host.start_group("group-a", "tok-a", language="en")
    b = host.start_group("group-b", "tok-b", language="en")
    _put(a, "note:1", "prompt", "operator", {"text": "first note"})
    _put(b, "note:1", "prompt", "operator", {"text": "second note"})
    _put(a, "room-prompt", "prompt", "room", {"text": "not for the operator"})
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}/ticker").text
    assert "Director's ticker" in body and "not for the operator" not in body
    assert '<article class="ticker-new">' in body and body.count('<details class="ticker-old">') == 1
    assert body.index("second note") < body.index("first note")


def test_ticker_empty(tmp_path):
    host = _host(tmp_path)
    host.start_group("group-a", "tok-a", language="en")
    body = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR_TOKEN}/ticker").text
    assert "No entries yet." in body


def test_monitor_page_has_no_colour_literal_and_inlines_the_tokens(tmp_path):
    import re
    body = TestClient(dashboard.create_app(_host(tmp_path))).get(f"/dashboard/{OPERATOR_TOKEN}").text
    style = body.split("<style>", 1)[1].split("</style>", 1)[0]
    assert "--ct-accent" in style and "var(--ct-" in style
    authored = style.split("/* monitor.css */", 1)[1]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", authored)
    assert 'data-reload-ms="10000"' in body
```

Add to `surfaces/design/tests/test_no_hardcoded_colors.py`: `"inscribe_production"` in `GENERATED_SURFACE_COPIES`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest -q tests/test_inscribe_production_dashboard.py surfaces/inscribe_production/tests/test_dashboard_phase_name.py surfaces/design/tests/test_no_hardcoded_colors.py`
Expected: FAIL — old markup; `surfaces/inscribe_production/tokens.css` missing.

- [ ] **Step 3: Generate the token copy**

Run: `python3 -m surfaces.design.build --out-dir surfaces/inscribe_production`
Expected: writes `surfaces/inscribe_production/tokens.css` (and `tokens.json`).

- [ ] **Step 4: Implement**

`surfaces/inscribe_production/monitor.css` (only `var(--ct-*)`, no hex, dark default from `:root` of `tokens.css`):

```css
/* monitor.css */
body { margin: 0; padding: var(--ct-space-16); background: var(--ct-surface); color: var(--ct-ink);
       font-family: var(--ct-font-sans); font-size: var(--ct-size-md); }
h1 { font-size: var(--ct-size-xl); margin: 0 0 var(--ct-space-4); }
.monitor-meta { color: var(--ct-muted); font-size: var(--ct-size-sm); margin: 0 0 var(--ct-space-16); }
.monitor-meta a { color: var(--ct-accent); }
.monitor-groups { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--ct-space-16);
                  grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr)); }
.monitor-card { background: var(--ct-sheet); border: 1px solid var(--ct-rule);
                border-radius: var(--ct-radius-8); padding: var(--ct-space-16); }
.monitor-card h2 { font-size: var(--ct-size-lg); margin: 0 0 var(--ct-space-8); }
.monitor-act { margin: 0 0 var(--ct-space-8); font-weight: 600; }
.monitor-bar { list-style: none; display: flex; gap: var(--ct-space-4); margin: 0 0 var(--ct-space-12); padding: 0; }
.monitor-bar li { flex: 1; height: var(--ct-space-8); border-radius: var(--ct-radius-999);
                  border: 1px solid var(--ct-rule); }
.monitor-bar li.done { background: var(--ct-accent); border-color: var(--ct-accent); }
.monitor-bar li.current { background: var(--ct-ok); border-color: var(--ct-ok); }
.monitor-bar li.open { background: transparent; }
.monitor-card h3 { font-size: var(--ct-size-sm); color: var(--ct-muted); margin: var(--ct-space-12) 0 var(--ct-space-4); }
.monitor-card p, .monitor-card ul, .monitor-card ol { margin: 0; }
.monitor-log, .monitor-bots { margin-top: var(--ct-space-12); color: var(--ct-muted); font-size: var(--ct-size-sm); }
.monitor-bots table { border-collapse: collapse; width: 100%; }
.monitor-bots th, .monitor-bots td { text-align: left; padding: var(--ct-space-4) var(--ct-space-8);
                                     border-bottom: 1px solid var(--ct-rule); }
.monitor-empty { color: var(--ct-muted); }
.ticker-new { background: var(--ct-sheet); border-left: var(--ct-space-4) solid var(--ct-accent);
              padding: var(--ct-space-12) var(--ct-space-16); margin-bottom: var(--ct-space-12); }
.ticker-old { padding: var(--ct-space-4) 0; border-bottom: 1px solid var(--ct-rule); }
```

`surfaces/inscribe_production/monitor.js`:

```javascript
// CoThinker — InScribe production monitor: soft reload (issue #347).
// Re-fetches the page every data-reload-ms, swaps <body>, reopens every
// <details> that was open, matched by its summary text.
(function () {
  var ms = parseInt(document.body.getAttribute('data-reload-ms'), 10);
  if (!ms) { return; }
  setInterval(function () {
    var open = {};
    document.querySelectorAll('details[open] > summary').forEach(function (s) {
      open[s.textContent.trim()] = true;
    });
    fetch(location.href, { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        if (!doc.body) { return; }
        document.body.innerHTML = doc.body.innerHTML;
        document.querySelectorAll('details > summary').forEach(function (s) {
          if (open[s.textContent.trim()]) { s.parentElement.setAttribute('open', ''); }
        });
      })
      .catch(function () {});
  }, ms);
})();
```

`dashboard.py` — rewrite. Keep the module header, `NOTE_KIND`, `for_operator`, `_operator_intents`, `_translation_block` as they are; delete `STATUS_INTENT_ID`, `_CSS`, `_status_payload`, `_int_count`, `_findings_count`, `_phase_text`, `_status_text`, `_recording_text`, `_findings_text`, `GroupRow`, `_group_row`, `_dashboard_html`, `_ticker_html`, the old `_shell`. Replace the docstring's "never room" paragraph with: the monitor reads each group's `room` intents (read-only, through `progress.py`) and its `operator` intents (the ticker); the operator sees everything a group sees; the group page still never sees `operator` (`page.for_group`); nothing here calls `runtime.act()`. New code:

```python
import html
import time
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import page, progress
from .progress import GroupProgress

PACKAGE = Path(__file__).resolve().parent
MONITOR_RELOAD_MS = 10_000
TICKER_RELOAD_MS = 60_000
e = html.escape


def _clock_text(at: float | None) -> str:
    return time.strftime("%H:%M", time.localtime(at)) if at is not None else ""


def _css() -> str:
    return ((PACKAGE / "tokens.css").read_text(encoding="utf-8") + "\n/* monitor.css */\n"
            + (PACKAGE / "monitor.css").read_text(encoding="utf-8"))


def _shell(title: str, body: str, reload_ms: int, language: str) -> str:
    return ("<!doctype html>\n"
            f'<html lang="{e(language, quote=True)}"><head><meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{e(title)}</title>\n<style>{_css()}</style></head>\n"
            f'<body data-reload-ms="{reload_ms}">\n<h1>{e(title)}</h1>\n{body}\n'
            f"<script>{(PACKAGE / 'monitor.js').read_text(encoding='utf-8')}</script>\n"
            "</body></html>\n")


def _bar(p: GroupProgress) -> str:
    state = lambda i: "done" if i < p.number else ("current" if i == p.number else "open")  # noqa: E731
    return ('<ol class="monitor-bar" aria-hidden="true">'
            + "".join(f'<li class="{state(i)}"></li>' for i in range(1, p.total + 1)) + "</ol>")


def _card(p: GroupProgress, text: Mapping[str, str], workbench: Mapping[str, str]) -> str:
    sections = []
    if p.interviews:
        lines = "".join(
            f"<li><b>{e(progress.interview_label(iv, n, workbench))}</b> "
            f"{e(' · '.join(progress.short_forms(iv)))}</li>"
            for n, iv in enumerate(p.interviews, 1))
        sections.append(f'<section class="monitor-interviews"><h3>{e(text["interviews"])}</h3>'
                        f"<ul>{lines}</ul></section>")
    if p.terms:
        sections.append(f'<section class="monitor-terms"><h3>{e(text["terms"])}</h3>'
                        f"<p>{e(', '.join(p.terms))}</p></section>")
    if p.questions:
        sections.append(f'<section class="monitor-questions"><h3>{e(text["questions"])}</h3><ol>'
                        + "".join(f"<li>{e(q)}</li>" for q in p.questions) + "</ol></section>")
    if not sections:
        sections.append(f'<p class="monitor-empty">{e(text["nothing_yet"])}</p>')
    counts = text["counts"].format(interviews=len(p.interviews), terms=len(p.terms),
                                   questions=len(p.questions))
    changes = "".join(f"<li>{e(text['phase_change'].format(time=_clock_text(c['at']), **{'from': c['from'] or '', 'to': c['to'], 'cause': c['cause'] or ''}))}</li>"
                      for c in p.phase_changes)
    calls = "".join(f"<li>{e(text['tool_ok' if c['ok'] else 'tool_failed'].format(time=_clock_text(c['at']), tool=c['tool'], block=c['block']))}</li>"
                    for c in p.tool_calls)
    log = (f'<details class="monitor-log"><summary>{e(text["log"])}</summary>'
           f'<p class="monitor-counts">{e(counts)}</p>'
           f'<ul class="monitor-phase-changes">{changes}</ul>'
           f'<ul class="monitor-tool-calls">{calls}</ul></details>')
    return (f'<li class="monitor-card" data-group="{e(p.group_id, quote=True)}" data-act="{p.number}">'
            f"<h2>{e(p.group_id)}</h2>"
            f'<p class="monitor-act">{e(text["act"].format(number=p.number, total=p.total, name=p.phase_name))}</p>'
            f"{_bar(p)}{''.join(sections)}{log}</li>")


def _bots(progresses: Sequence[GroupProgress], text: Mapping[str, str]) -> str:
    head = "".join(f"<th>{e(c)}</th>" for c in text["bot_columns"].split("|"))
    rows = "".join(
        f"<tr><td>{e(p.group_id)}</td><td>{e(p.bot['role'])}</td>"
        f"<td>{e(p.bot['model'] or text['no_model'])}</td>"
        f"<td>{e(_clock_text(p.bot['last_change']))}</td></tr>" for p in progresses)
    return (f'<details class="monitor-bots"><summary>{e(text["bots"])}</summary>'
            f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></details>")


def monitor_html(progresses: Sequence[GroupProgress], text: Mapping[str, str], as_of: str,
                 workbench: Mapping[str, str] | None = None, language: str = "en",
                 ticker_href: str = "ticker") -> str:
    workbench = workbench or page.page_text(language)["workbench"]
    meta = (f'<p class="monitor-meta">{e(text["as_of"].format(time=as_of))} · '
            f'<a href="{e(ticker_href, quote=True)}">{e(text["ticker_link"])}</a></p>')
    if not progresses:
        body = meta + f'<p class="monitor-empty">{e(text["no_groups"])}</p>'
    else:
        ordered = sorted(progresses, key=lambda p: p.group_id)
        body = (meta + '<ul class="monitor-groups">'
                + "".join(_card(p, text, workbench) for p in ordered) + "</ul>" + _bots(ordered, text))
    return _shell(text["heading"], body, MONITOR_RELOAD_MS, language)


def ticker_entries(groups, translate) -> list[tuple[str, str]]:
    """Operator notes of every group, newest first: reverse board order,
    across groups in `host.groups()` order."""
    entries = []
    for group in groups:
        for intent in _operator_intents(group):
            if intent.kind != NOTE_KIND or not isinstance(intent.payload, Mapping):
                continue
            text = intent.payload.get("text")
            if isinstance(text, str) and text.strip():
                entries.append((group.group_id, translate(text)))
    return list(reversed(entries))


def ticker_html(entries: Sequence[tuple[str, str]], text: Mapping[str, str], language: str = "en") -> str:
    if not entries:
        body = f'<p class="monitor-empty">{e(text["ticker_empty"])}</p>'
    else:
        (first_group, first_text), older = entries[0], entries[1:]
        body = (f'<article class="ticker-new"><h2>{e(first_group)}</h2><p>{e(first_text)}</p></article>'
                + "".join(f'<details class="ticker-old"><summary>{e(g)}</summary><p>{e(t)}</p></details>'
                          for g, t in older))
    return _shell(text["ticker_heading"], body, TICKER_RELOAD_MS, language)
```

The route passes `ticker_href=f"/dashboard/{token}/ticker"`: a relative `ticker` would resolve to `/dashboard/ticker` from `/dashboard/{token}`. The app is served at its root today, so the absolute path is right.

`create_app`: add `clock: Callable[[], float] = time.time`; inside:

```python
    language = operator_language or "en"

    def words() -> Mapping[str, str]:
        return page.page_text(language)["monitor"]

    @app.get("/dashboard/{token}", response_class=HTMLResponse)
    def dashboard(token: str):
        require_operator(token)
        progresses = [progress.group_progress(g, language) for g in host.groups()]
        return html_response(monitor_html(progresses, words(), _clock_text(clock()),
                                          language=language, ticker_href=f"/dashboard/{token}/ticker"))

    @app.get("/dashboard/{token}/ticker", response_class=HTMLResponse)
    def ticker(token: str):
        require_operator(token)
        return html_response(ticker_html(ticker_entries(host.groups(), translate), words(), language))
```

The `/` index keeps a one-line page; take its sentence from the text table too (add `[*.monitor] index = "The operator monitor is at its own token."` / `"Der Monitor liegt unter seinem eigenen Token."`, and add `"index"` to `NEW_KEYS["monitor"]` in `test_page_text.py`).

- [ ] **Step 5: Run tests to verify they pass**

Run: `python3 -m pytest -q tests/test_inscribe_production_dashboard.py surfaces/inscribe_production/tests/test_dashboard_phase_name.py surfaces/design/tests surfaces/inscribe_production/tests/test_page_text.py`
Expected: all pass.

Run: `git grep -n "status:operator\|STATUS_INTENT_ID\|dashboard-status\|dashboard-recording" -- surfaces tests`
Expected: no output (the count dashboard is gone; `blocks/status_line` keeps its own references and is not touched).

- [ ] **Step 6: Commit**

```bash
git add surfaces/inscribe_production/dashboard.py surfaces/inscribe_production/tokens.css surfaces/inscribe_production/monitor.css surfaces/inscribe_production/monitor.js surfaces/inscribe_production/page-text.toml surfaces/design/tests/test_no_hardcoded_colors.py tests/test_inscribe_production_dashboard.py surfaces/inscribe_production/tests/test_dashboard_phase_name.py surfaces/inscribe_production/tests/test_page_text.py
git commit -s -m "feat(inscribe-production): per-group progress monitor and ticker replace the count dashboard"
```

(Add `surfaces/inscribe_production/tokens.json` to the `git add` only if the other surface copies track theirs.)

---

### Task 10: Interview recording end to end (§5)

**Files:**
- Modify: `templates/inscribe/template.toml` (production `interview-round` entry only)
- Modify: `surfaces/inscribe_production/session_host.py` (`llm_for` keyword)
- Modify: `surfaces/inscribe_production/app.py` (remove `INTERVIEW_TOOL`, act path, `interviewmodus`, module docstring)
- Modify: `surfaces/inscribe_production/page.py:454` docstring
- Modify: `surfaces/inscribe_production/design_gate.py` (remove `_NoBlock.tools`; use `fixture.fixture_loader()` and `FixtureLlm`)
- Modify: `surfaces/inscribe_production/tests/conftest.py` (`make_host` passes `llm_for` through — already generic)
- Create: `surfaces/inscribe_production/tests/test_interview_flow.py`

**Interfaces:**
- Consumes: `fixture.fixture_loader`, `fixture.FixtureLlm` (Task 3), `condense` (Task 7), `progress.is_recording` (Task 2), Workbench (Task 5), monitor (Task 9).
- Produces:
  - `SessionHost(..., llm_for: Callable[[str], object] | None = None)` -> `RuntimeConfig(llm_for=llm_for)`
  - `POST /g/{token}/chat/interview {"an": true|false}` -> 202 `{"ok": true}` after acting `start_interview` / `end_interview` (`UserAction(kind="tap", payload={})`); 400 on a non-boolean
  - `chat/state` -> `interviewmodus: progress.is_recording(room intents)`

- [ ] **Step 1: Write the failing test**

`surfaces/inscribe_production/tests/test_interview_flow.py`:

```python
# CoThinker — InScribe production surface: an interview from start to write-up
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The real interview-round (mode recording) and condense blocks, a fake
model, through the FastAPI app.

python3 -m pytest -q surfaces/inscribe_production/tests/test_interview_flow.py
"""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import dashboard, fixture, progress

REPO = Path(__file__).resolve().parents[3]
TOKEN = "tok-a"
SAID = ["We open the harbour gate at five every morning.",
        "Most of the night is waiting for the ships to come in."]


@pytest.fixture
def flow(make_host):
    llm = fixture.FixtureLlm()
    host = make_host(load=fixture.fixture_loader(), llm_for=lambda package: llm)
    group = host.start_group("group-a", TOKEN, language="en")
    client = TestClient(app_module.create_app(host))
    assert client.post(f"/g/{TOKEN}/chat/phase",
                       json={"confirmed": True, "phase": "interviews"}).status_code == 200
    return host, group, client


def _state(client):
    return client.get(f"/g/{TOKEN}/chat/state").json()


def test_template_runs_interview_round_in_recording_mode():
    template = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
    entry = [b for b in template["blocks"]
             if b["id"] == "interview-round" and b.get("format") == "production"]
    assert [b.get("mode") for b in entry] == ["recording"]


def test_start_feed_stop_writes_the_interview_up(flow):
    host, group, client = flow
    assert _state(client)["interview_knopf"] is True
    assert _state(client)["interviewmodus"] is False
    assert client.post(f"/g/{TOKEN}/chat/interview", json={"an": True}).status_code == 202
    assert _state(client)["interviewmodus"] is True
    for n, text in enumerate(SAID):
        host.feed_final(group, {"text": text, "speaker": "S1", "turn_id": n})
    assert client.post(f"/g/{TOKEN}/chat/interview", json={"an": False}).status_code == 202
    assert _state(client)["interviewmodus"] is False

    interviews = progress.interviews_of(group.runtime.intents.current())
    assert [(i["id"], i["name"]) for i in interviews] == [("iv-1", "Interview 1")]
    assert interviews[0]["summary"] == fixture.FixtureLlm.SUMMARY
    assert interviews[0]["findings"][0]["quote"] == "We open the harbour gate at"

    stand = client.get(f"/g/{TOKEN}/parts/stand").text
    assert "Interview 1 · daily work" in stand
    monitor = TestClient(dashboard.create_app(host)).get("/dashboard/operator-token").text
    assert "<li><b>Interview 1</b> daily work</li>" in monitor


def test_a_second_interview_is_listed_after_the_first(flow):
    host, group, client = flow
    for n in range(2):
        client.post(f"/g/{TOKEN}/chat/interview", json={"an": True})
        host.feed_final(group, {"text": SAID[n], "speaker": "S1", "turn_id": n})
        client.post(f"/g/{TOKEN}/chat/interview", json={"an": False})
    names = [i["name"] for i in progress.interviews_of(group.runtime.intents.current())]
    assert names == ["Interview 1", "Interview 2"]


def test_without_a_model_the_interview_is_recorded_but_not_written_up(make_host):
    host = make_host(load=fixture.fixture_loader())
    group = host.start_group("group-a", TOKEN, language="en")
    client = TestClient(app_module.create_app(host))
    client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": "interviews"})
    client.post(f"/g/{TOKEN}/chat/interview", json={"an": True})
    host.feed_final(group, {"text": SAID[0], "speaker": "S1", "turn_id": 0})
    assert client.post(f"/g/{TOKEN}/chat/interview", json={"an": False}).status_code == 202
    assert progress.interviews_of(group.runtime.intents.current()) == []
    assert SAID[0] in group.raw_transcript_path.read_text(encoding="utf-8")


def test_interview_endpoint_refuses_a_non_boolean(flow):
    _host, _group, client = flow
    assert client.post(f"/g/{TOKEN}/chat/interview", json={"an": "yes"}).status_code == 400


def test_no_interview_tool_path_is_left():
    source = (REPO / "surfaces" / "inscribe_production" / "app.py").read_text(encoding="utf-8")
    gate = (REPO / "surfaces" / "inscribe_production" / "design_gate.py").read_text(encoding="utf-8")
    assert "INTERVIEW_TOOL" not in source and "call_tool" not in source
    assert "interview_round" not in gate
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_interview_flow.py`
Expected: FAIL — `TypeError: SessionHost.__init__() got an unexpected keyword argument 'llm_for'`; template mode `[None]`.

- [ ] **Step 3: Implement**

`templates/inscribe/template.toml`, production entry at line 277:

```toml
[[blocks]]
id = "interview-round"
format = "production"
state_scope = "group"
mode = "recording"
```

`session_host.py`: add `llm_for: Callable[[str], object] | None = None` to `__init__` (after `operator_token`), store `self._llm_for = llm_for`, pass `llm_for=self._llm_for` into `RuntimeConfig(...)`. Docstring line: "`llm_for` gives a block its model by package id (`RuntimeConfig.llm_for`); the deployment decides it, tests pass a fake; without it `condense` traces `condense_no_llm` and the interview stays a raw transcript."

`app.py`:
- delete `INTERVIEW_TOOL` and its comment;
- replace the handler:

```python
    #: chat/interview on/off -> the action the interview-round block (mode recording) takes
    interview_actions = {True: "start_interview", False: "end_interview"}

    def interview(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        on = data.get("an", data.get("on"))
        if not isinstance(on, bool):
            raise Refusal(400, texts_of(group)["chat"]["error_request"])
        act(group, interview_actions[on], "tap", person_of(data), {})
        return accepted({"ok": True})
```

- in `state()`: `interviewmodus=progress.is_recording(view_of(group).visible_intents()),`
- module docstring: replace "The listen and interview buttons of the static page are still hidden and inert …" with: "The page offers the listen and interview buttons per phase (`listen_offer.py`); `chat/interview` acts `start_interview` / `end_interview` on the interview-round block, whose recording state `chat/state` reports as `interviewmodus`."

`page.py:454`: replace "(inert, audio is not served here)" with "(shown per phase by the page script, see `listen_offer.py`)".

`design_gate.py`: delete `_NoBlock` (and its docstring); in `Gate.__enter__` build the host with `load=fixture.fixture_loader(), llm_for=lambda package: llm` where `llm = fixture.FixtureLlm()` (`from . import fixture`).

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_interview_flow.py`
Expected: `6 passed`

Run: `python3 -m pytest -q surfaces/inscribe_production blocks/interview_round blocks/condense tests/test_interview_round_recording.py`
Expected: all pass. If a template test pins the production block entries, update it to the new `mode` line (the workshop half stays byte-identical).

- [ ] **Step 5: Commit**

```bash
git add templates/inscribe/template.toml surfaces/inscribe_production/session_host.py surfaces/inscribe_production/app.py surfaces/inscribe_production/page.py surfaces/inscribe_production/design_gate.py surfaces/inscribe_production/tests/test_interview_flow.py
git commit -s -m "feat(inscribe-production): record an interview on the phone and write it up when it stops"
```

---

### Task 11: Pause / continue stay on the phone (Chromium) (§5.1 step 4)

**Files:**
- Create: `surfaces/inscribe_production/tests/test_interview_pause_chromium.py`

**Interfaces:**
- Consumes: `group_server` fixture (conftest; `NullBlock` loader is enough — the test watches the client), `chromium` fixture.
- Produces: nothing new; proves `#interview[data-laeuft]`, `#interview[data-pausiert]` and that pause/continue post nothing to `chat/interview`.

- [ ] **Step 1: Write the test**

```python
# CoThinker — InScribe production surface: pause and continue are client-only
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_interview_pause_chromium.py"""
from __future__ import annotations

WAIT = 15000


def test_start_pause_continue_stop(chromium, group_server):
    group_server.goto_phase("interviews")
    context = chromium.new_context(permissions=["microphone"])
    page = context.new_page()
    posts = []
    page.on("request", lambda r: posts.append(r.url) if r.method == "POST" and r.url.endswith("/chat/interview") else None)
    try:
        page.goto(group_server.group_url)
        page.locator("#interview").wait_for(state="visible", timeout=WAIT)
        assert page.locator("#interview").inner_text().strip().endswith("Start interview")
        page.click("#interview")
        page.wait_for_selector('#interview[data-laeuft="1"]', timeout=WAIT)
        started = len(posts)
        assert started == 1
        page.click("#interview-pause")
        page.wait_for_selector('#interview[data-pausiert="1"]', timeout=WAIT)
        page.click("#interview-pause")                     # the same button continues
        page.wait_for_selector('#interview[data-pausiert="0"]', timeout=WAIT)
        assert len(posts) == started                       # pause and continue post nothing
        page.click("#interview-beenden")
        page.wait_for_function("document.querySelector('#interview').dataset.laeuft !== '1'", timeout=WAIT)
        assert len(posts) >= started + 1
    finally:
        context.close()
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_interview_pause_chromium.py`
Expected: `1 passed` (or `1 skipped` without playwright). If it fails on a selector, read `static/chat.js:2937-3089` (pause/continue) and fix the **test's** selector or the confirm step (`interview_enden_sicher` may ask for a second tap on stop: then click `#interview-beenden` twice) — the static script is byte-pinned and not changed. If the start label differs, the fix is in the `[en]` table (Task 1), never in the script.

- [ ] **Step 3: Commit**

```bash
git add surfaces/inscribe_production/tests/test_interview_pause_chromium.py
git commit -s -m "test(inscribe-production): pause and continue of an interview stay on the phone"
```

---

### Task 12: The #347 acceptance test with single-rule mutants (§10.1)

**Files:**
- Create: `surfaces/inscribe_production/tests/test_monitor_acceptance.py`

**Interfaces:**
- Consumes: `dashboard.create_app`, `dashboard.monitor_html`, `progress.group_progress`, `fixture.seed/load`, `app.create_app(listen_offer=...)`, `listen_offer.ListenOffer`, `previous_application`.
- Produces:
  - `check_monitor(html: str, expected: Mapping[str, Mapping]) -> list[str]` — `expected[group_id] = {"number": int, "name": str, "terms": list[str], "questions": list[str]}`; every violation string starts with its rule id `R1`…`R5`
  - `check_record_offer(client, token: str, phase_id: str, phase_ids: Sequence[str]) -> list[str]` — violations start with `R6`

- [ ] **Step 1: Write the test**

```python
# CoThinker — InScribe production surface: acceptance of issue #347
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Per phase, the monitor shows the act bar, the terms and the questions of
each group, and the interview phase offers the record button.

R1 one card per expected group, no extra card
R2 the card's act text is `Act n/7 · <name>` for that group's phase
R3 the bar has 7 segments: done for i<n, current for i=n, open for i>n
R4 the card's terms are exactly that group's terms
R5 the card's questions are exactly that group's questions, in order
R6 chat/state offers the record button in `interviews` and nowhere else,
   and the page carries #interview labelled "Start interview"

Each mutant breaks exactly one rule and must fire only that rule.

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_acceptance.py
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Mapping, Sequence

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import dashboard, fixture
from surfaces.inscribe_production.listen_offer import ListenOffer, previous_application

PHASES = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]
NAMES = ["Terms", "Questions", "Interviews", "Frame", "Interview Selection", "Scene Cards", "Stage Script"]
TOTAL = 7
OPERATOR = "operator-token"


class _Monitor(HTMLParser):
    """Cards of the monitor: act text, bar classes, terms, questions."""

    def __init__(self):
        super().__init__()
        self.cards: dict[str, dict] = {}
        self.order: list[str] = []
        self._card = None
        self._field = None
        self._section = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag == "li" and cls == "monitor-card":
            self._card = {"act": "", "bar": [], "terms": [], "questions": []}
            self.cards[a["data-group"]] = self._card
            self.order.append(a["data-group"])
        elif self._card is None:
            return
        elif tag == "p" and cls == "monitor-act":
            self._field = "act"
        elif tag == "li" and cls in ("done", "current", "open"):
            self._card["bar"].append(cls)
        elif tag == "section":
            self._section = cls
        elif tag == "p" and self._section == "monitor-terms":
            self._field = "terms"
        elif tag == "li" and self._section == "monitor-questions":
            self._field = "question"

    def handle_endtag(self, tag):
        if tag in ("p", "li"):
            self._field = None
        if tag == "section":
            self._section = None
        if tag == "details" and self._card is not None and self._section is None:
            pass

    def handle_data(self, data):
        if self._card is None or self._field is None:
            return
        if self._field == "act":
            self._card["act"] += data
        elif self._field == "terms":
            self._card["terms"] = [t for t in data.split(", ") if t]
        elif self._field == "question":
            self._card["questions"].append(data)


def check_monitor(html: str, expected: Mapping[str, Mapping]) -> list[str]:
    parser = _Monitor()
    parser.feed(html)
    out = []
    if sorted(parser.order) != sorted(expected) or len(parser.order) != len(set(parser.order)):
        out.append(f"R1 cards {parser.order} != groups {sorted(expected)}")
    for group_id, want in expected.items():
        card = parser.cards.get(group_id)
        if card is None:
            continue
        n = want["number"]
        if card["act"].strip() != f"Act {n}/{TOTAL} · {want['name']}":
            out.append(f"R2 {group_id}: act {card['act']!r}")
        bar = ["done" if i < n else "current" if i == n else "open" for i in range(1, TOTAL + 1)]
        if card["bar"] != bar:
            out.append(f"R3 {group_id}: bar {card['bar']}")
        if card["terms"] != list(want["terms"]):
            out.append(f"R4 {group_id}: terms {card['terms']}")
        if card["questions"] != list(want["questions"]):
            out.append(f"R5 {group_id}: questions {card['questions']}")
    return out


def check_record_offer(client, token: str, phase_id: str, phase_ids: Sequence[str]) -> list[str]:
    assert client.post(f"/g/{token}/chat/phase", json={"confirmed": True, "phase": phase_id}).status_code == 200
    out = []
    offered = client.get(f"/g/{token}/chat/state").json()["interview_knopf"]
    if offered is not (phase_id == "interviews"):
        out.append(f"R6 {phase_id}: interview_knopf {offered}")
    page = client.get(f"/g/{token}/").text
    if not re.search(r'<button type="button" id="interview"[^>]*>\s*Start interview</button>', page):
        out.append(f"R6 {phase_id}: no #interview labelled Start interview")
    return out


# -- fixtures -------------------------------------------------------------------

def _expected(group_id, phase, data):
    upto = PHASES.index(phase)
    return {"number": upto + 1, "name": NAMES[upto],
            "terms": data["terms"],
            "questions": data["questions"] if upto >= PHASES.index("questions") else []}


@pytest.fixture
def board(make_host):
    host = make_host()
    groups = {gid: host.start_group(gid, f"tok-{gid}", language="en") for gid in ("group-a", "group-b")}
    return host, groups, fixture.load()


def _monitor(host, board_groups, data, phase_a):
    phase_b = PHASES[(PHASES.index(phase_a) + 1) % len(PHASES)]
    expected = {}
    for gid, phase in (("group-a", phase_a), ("group-b", phase_b)):
        board_groups[gid].runtime.advance(phase, "test")
        fixture.seed(board_groups[gid], phase, data[gid])
        expected[gid] = _expected(gid, phase, data[gid])
    html = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR}").text
    return html, expected


def _rules(violations):
    return sorted({v.split()[0] for v in violations})


# -- the acceptance -----------------------------------------------------------------

@pytest.mark.parametrize("phase", PHASES)
def test_monitor_shows_each_group_per_phase(board, phase):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, phase)
    assert check_monitor(html, expected) == []


@pytest.mark.parametrize("phase", PHASES)
def test_interview_phase_offers_the_record_button(make_host, phase):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    client = TestClient(app_module.create_app(host))
    assert check_record_offer(client, "tok-a", phase, PHASES) == []


# -- single-rule mutants --------------------------------------------------------------

def _first_and_second(pattern, html):
    found = re.findall(pattern, html, flags=re.S)
    assert len(found) >= 2
    return found[0], found[1]


def test_mutant_card_removed_fires_r1_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    cut = re.sub(r'<li class="monitor-card" data-group="group-b".*?</details></li>', "", html, flags=re.S)
    assert _rules(check_monitor(cut, expected)) == ["R1"]


def test_mutant_terms_swapped_fires_r4_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    a, b = _first_and_second(r'<section class="monitor-terms">.*?</section>', html)
    swapped = html.replace(a, "\0").replace(b, a).replace("\0", b)
    assert _rules(check_monitor(swapped, expected)) == ["R4"]


def test_mutant_questions_reordered_fires_r5_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    q = data["group-a"]["questions"]
    block = "".join(f"<li>{x}</li>" for x in q)
    mutated = html.replace(block, "".join(f"<li>{x}</li>" for x in reversed(q)), 1)
    assert mutated != html
    assert _rules(check_monitor(mutated, expected)) == ["R5"]


def test_mutant_bar_from_the_other_phase_fires_r3_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    a, b = _first_and_second(r'<ol class="monitor-bar".*?</ol>', html)
    assert _rules(check_monitor(html.replace(a, b, 1), expected)) == ["R3"]


def test_mutant_act_text_from_the_other_phase_fires_r2_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    a, b = _first_and_second(r'<p class="monitor-act">.*?</p>', html)
    assert _rules(check_monitor(html.replace(a, b, 1), expected)) == ["R2"]


def test_mutant_extra_current_segment_fires_r3_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    mutated = html.replace('<li class="open"></li>', '<li class="current"></li>', 1)
    assert _rules(check_monitor(mutated, expected)) == ["R3"]


def _offer_violations(make_host, offer):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    client = TestClient(app_module.create_app(host, listen_offer=offer))
    return {phase: _rules(check_record_offer(client, "tok-a", phase, PHASES)) for phase in PHASES}


def test_mutant_offer_in_phase_two_fires_r6_for_phase_two_only(make_host):
    offer = lambda n: ListenOffer(interview=True) if n == 2 else previous_application(n)  # noqa: E731
    got = _offer_violations(make_host, offer)
    assert {p: r for p, r in got.items() if r} == {"questions": ["R6"]}


def test_mutant_never_offered_fires_r6_for_phase_three_only(make_host):
    offer = lambda n: ListenOffer() if n == 3 else previous_application(n)  # noqa: E731
    got = _offer_violations(make_host, offer)
    assert {p: r for p, r in got.items() if r} == {"interviews": ["R6"]}
```

Note on the "card removed" mutant: each card ends with `</details></li>` (the log `<details>` is the last child, spec §6.2), so the non-greedy match removes exactly one card.

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_acceptance.py`
Expected: `22 passed` (7 + 7 + 8 mutants).

If a mutant fires a second rule, the checker or the mutant is wrong, not the monitor: fix the one that breaks "one mutant, one rule". If `group-b` at `PHASES[0]` (when `group-a` is at `script`) makes `_expected` wrong for questions, keep the formula — it is phase-based, as the fixture seeding is.

- [ ] **Step 3: Commit**

```bash
git add surfaces/inscribe_production/tests/test_monitor_acceptance.py
git commit -s -m "test(inscribe-production): acceptance of the per-group monitor and the record offer, with single-rule mutants"
```

---

### Task 13: Design-gate states, two groups, monitor server, `--all` (§9)

**Files:**
- Modify: `surfaces/inscribe_production/states.toml`
- Modify: `surfaces/inscribe_production/design_gate.py`
- Modify: `surfaces/inscribe_production/tests/test_inscribe_production_surface.py` (`TABS`, `test_states_toml_declares_every_phase_state`)
- Create: `surfaces/inscribe_production/tests/test_design_gate.py`

**Interfaces:**
- Consumes: `fixture.*`, `dashboard.create_app`, `app.create_app`.
- Produces:
  - `design_gate.parse_state(state) -> tuple[str, str | None, str | None]`: `("group", phase, tab)`, `("dashboard", phase, None)`, `("ticker", None, None)`; `ValueError` for anything undeclared
  - `design_gate.GROUP_TABS = ("chat", "workbench", "script", "cothinker", "listening")`
  - `design_gate.TOKEN = "design-gate"`, `TOKEN_B = "design-gate-b"`, `OPERATOR_TOKEN = "design-gate-operator"`
  - `Gate` attributes `base`, `monitor_base`, `group_url`, `groups: dict[str, Group]`; `Gate.render(browser, state, viewport)`
  - CLI: `python3 -m surfaces.inscribe_production.design_gate STATE [OUT.png] [--viewport mobile|laptop]` and `python3 -m surfaces.inscribe_production.design_gate --all OUT_DIR --viewport mobile|laptop` -> `OUT_DIR/<state>__<viewport>.png`

- [ ] **Step 1: Write the failing tests**

In `test_inscribe_production_surface.py` change:

```python
TABS = ("chat", "workbench", "script", "cothinker", "listening")
```

and in `test_states_toml_declares_every_phase_state` replace the expected set:

```python
    expected = {f"group-{phase}-{tab}" for phase in phases for tab in TABS}
    expected |= {"group-interviews-paused"}
    expected |= {f"dashboard-{phase}" for phase in phases}
    expected |= {"dashboard-ticker"}
    assert len(expected) == 44
```

(update its docstring: five group states per phase, the paused interview state, one monitor state per phase, the ticker).

`surfaces/inscribe_production/tests/test_design_gate.py`:

```python
# CoThinker — InScribe production surface: the design-gate launcher
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_design_gate.py"""
from __future__ import annotations

import pytest

from surfaces.inscribe_production import design_gate


@pytest.mark.parametrize("state,parsed", [
    ("group-terms-chat", ("group", "terms", "chat")),
    ("group-interviews-paused", ("group", "interviews", "paused")),
    ("group-cards-workbench", ("group", "cards", "workbench")),
    ("dashboard-frame", ("dashboard", "frame", None)),
    ("dashboard-ticker", ("ticker", None, None)),
])
def test_parse_state_accepts_every_family(state, parsed):
    assert design_gate.parse_state(state) == parsed


@pytest.mark.parametrize("state", ["dashboard", "group-terms-paused", "group-nowhere-chat", "other"])
def test_parse_state_refuses_undeclared_states(state):
    with pytest.raises(ValueError):
        design_gate.parse_state(state)


def test_main_refuses_an_unknown_state():
    assert design_gate.main(["nothing-here", "out.png"]) == 2


@pytest.mark.parametrize("state,selector", [
    ("group-cards-workbench", '#tab-stand:not([hidden]) details.wb-phase[open][data-phase="6"]'),
    ("group-script-script", "#tab-textbuch:not([hidden]) .tb-text"),
    ("group-interviews-paused", '#interview[data-pausiert="1"]'),
    ("dashboard-interviews", '.monitor-card[data-group="group-b"][data-act="4"]'),
    ("dashboard-ticker", "article.ticker-new"),
])
def test_one_state_of_each_family_renders(chromium, tmp_path, state, selector):
    with design_gate.Gate(tmp_path) as gate:
        page = gate.render(chromium, state, "mobile")
        try:
            page.wait_for_selector(selector, timeout=design_gate.SETTLE_MS)
        finally:
            page.context.close()


def test_all_writes_every_state(chromium, tmp_path, monkeypatch):
    monkeypatch.setattr(design_gate, "declared", lambda: {
        "states": ["group-terms-chat", "dashboard-terms"],
        "viewports": {"mobile": {"width": 390, "height": 844}}})
    assert design_gate.main(["--all", str(tmp_path / "out"), "--viewport", "mobile"]) == 0
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [
        "dashboard-terms__mobile.png", "group-terms-chat__mobile.png"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_design_gate.py surfaces/inscribe_production/tests/test_inscribe_production_surface.py::test_states_toml_declares_every_phase_state`
Expected: FAIL — `parse_state` returns a 2-tuple, states missing.

- [ ] **Step 3: Implement**

`states.toml` `states = [...]`: for each phase id in template order (`terms`, `questions`, `interviews`, `frame`, `selection`, `cards`, `script`) the five entries `group-<phase>-chat`, `group-<phase>-workbench`, `group-<phase>-script`, `group-<phase>-cothinker`, `group-<phase>-listening`; after `group-interviews-listening` add `group-interviews-paused`; then `dashboard-terms` … `dashboard-script`; then `dashboard-ticker`. Update the header comment: five tab states per phase (chat, workbench, script, cothinker, listening), the paused interview, one monitor state per phase (`dashboard-<phase>`: two example groups, the second one phase ahead), and the ticker; the single `dashboard` state is gone.

`design_gate.py`:

```python
TOKEN = "design-gate"
TOKEN_B = "design-gate-b"
OPERATOR_TOKEN = "design-gate-operator"
GROUP_TABS = ("chat", "workbench", "script", "cothinker", "listening")
TAB_BUTTON = {"workbench": "stand", "script": "textbuch", "cothinker": "buehne"}


def parse_state(state: str) -> tuple[str, str | None, str | None]:
    """`group-<phase>-<tab>`, `dashboard-<phase>` or `dashboard-ticker`;
    anything undeclared is refused."""
    if state not in declared()["states"]:
        raise ValueError(f"not a declared state: {state!r}")
    if state == "dashboard-ticker":
        return "ticker", None, None
    if state.startswith("dashboard-"):
        return "dashboard", state.split("-", 1)[1], None
    _, phase, tab = state.split("-", 2)
    return "group", phase, tab
```

`Gate.__enter__`: build the host with `operator_token=OPERATOR_TOKEN`, `load=fixture.fixture_loader()`, `llm_for=lambda package: llm`; start `group-a` (`TOKEN`) and `group-b` (`TOKEN_B`), both `language="en"`, keep them in `self.groups`; keep the existing `AudioHub` construction on `FixtureEngine` and `listen_offer=everywhere`; start the group app on one `_ServerThread` (`self.base`) and `dashboard.create_app(host)` on a second (`self.monitor_base`); `self.data = fixture.load()`. `__exit__` stops both servers.

```python
    def _goto_phase(self, token: str, phase: str) -> None:
        request = urllib.request.Request(
            f"{self.base}/g/{token}/chat/phase", method="POST",
            data=json.dumps({"confirmed": True, "phase": phase}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=5):
            pass

    def _at(self, group_id: str, token: str, phase: str) -> None:
        self._goto_phase(token, phase)
        fixture.seed(self.groups[group_id], phase, self.data[group_id])

    def render(self, browser, state: str, viewport: str):
        family, phase, tab = parse_state(state)
        size = declared()["viewports"][viewport]
        context = browser.new_context(viewport={"width": size["width"], "height": size["height"]},
                                      permissions=["microphone"])
        page = context.new_page()
        if family == "ticker":
            for group_id, group in self.groups.items():
                fixture.seed_notes(group, self.data[group_id]["notes"])
            page.goto(f"{self.monitor_base}/dashboard/{OPERATOR_TOKEN}/ticker")
            return page
        if family == "dashboard":
            ids = [p.id for p in self.groups["group-a"].runtime.cfg.template.phases]
            self._at("group-a", TOKEN, phase)
            self._at("group-b", TOKEN_B, ids[(ids.index(phase) + 1) % len(ids)])
            page.goto(f"{self.monitor_base}/dashboard/{OPERATOR_TOKEN}")
            return page
        self._at("group-a", TOKEN, phase)
        page.goto(self.group_url)
        if tab in TAB_BUTTON:
            # In the interview and script phases the page hides the CoThinker
            # tab; that state then shows the tab-less phase view.
            button = page.locator(f'.tabs button[data-tab="{TAB_BUTTON[tab]}"]')
            if button.is_visible():
                button.click()
        elif tab in ("listening", "paused"):
            target = "#interview" if phase == INTERVIEW_PHASE else "#diskussion"
            page.locator(target).wait_for(state="visible", timeout=SETTLE_MS)
            page.locator(target).click()
            page.wait_for_selector(f'{target}[data-laeuft="1"]', timeout=SETTLE_MS)
            if tab == "paused":
                page.click("#interview-pause")
                page.wait_for_selector('#interview[data-pausiert="1"]', timeout=SETTLE_MS)
        return page
```

`main`: `state` becomes `nargs="?"`; add `--all` (`type=Path`, metavar `OUT_DIR`). With `--all`: refuse a given `state` (exit 2), create `OUT_DIR`, open one browser, for every state of `declared()["states"]` render, `page.screenshot(path=OUT_DIR / f"{state}__{args.viewport}.png")`, close the page's context, print one line per file, return 0. Without `--all`: as today, but `parse_state` errors return 2 and the served URL printed is `gate.group_url` plus the monitor URL.

Update the module docstring's usage lines to name both forms.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_design_gate.py surfaces/inscribe_production/tests/test_inscribe_production_surface.py surfaces/inscribe_production/tests/test_listening_states_chromium.py`
Expected: all pass (Chromium tests skip without playwright).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/states.toml surfaces/inscribe_production/design_gate.py surfaces/inscribe_production/tests/test_design_gate.py surfaces/inscribe_production/tests/test_inscribe_production_surface.py
git commit -s -m "feat(inscribe-production): design-gate states for every phase, tab and the monitor, with --all"
```

---

### Task 14: Render evidence and the per-phase structure checklist (§10.4)

**Files:** none committed (renders stay outside the repository). The checklist result goes into the PR body (Task 16).

- [ ] **Step 1: Render both viewports**

Run: `python3 -m surfaces.inscribe_production.design_gate --all /tmp/renders-347 --viewport mobile`
Expected: 44 lines `wrote /tmp/renders-347/<state>__mobile.png`, exit 0.

Run: `python3 -m surfaces.inscribe_production.design_gate --all /tmp/renders-347 --viewport laptop`
Expected: 44 lines `wrote /tmp/renders-347/<state>__laptop.png`, exit 0.

Run: `git status --porcelain`
Expected: no `.png` listed.

- [ ] **Step 2: Walk the checklist against the original's renders**

Open each render next to the original's render of the same phase (reference renders `pre, 1..7, post`, M§2–§3). Compare structure and content, not pixels; tick each line, note every miss with the state name:

| phase | group page (chat) | Workbench | Script | CoThinker | monitor |
|---|---|---|---|---|---|
| 1 terms | first bot bubble "Phase 1 of 7 · Terms", goal, "What it takes: …" | block 1 open with terms, 2–7 closed, no ✓ | heading "group-a — rehearsal view", empty-state sentence | tab visible | 2 cards; A "Act 1/7 · Terms", bar 1 current + 6 open; terms; no questions; B "Act 2/7" with terms + questions; Log and Bot assignment collapsed |
| 2 questions | phase-2 intro below the phase-1 intro | ✓ on 1, block 2 open, numbered questions | empty state | tab visible | A act 2/7, terms + questions; B act 3/7 with "From the interviews" |
| 3 interviews | phase-3 intro; large "Start interview" button; listening state: running timer; paused state: grey, "▶ Continue" | block 3 open, "Interview 1 · night routine · waiting" and "Interview 2 · handover" | empty state | tab hidden (tab-less view) | A act 3/7 with "From the interviews" lines, terms, questions |
| 4 frame | phase-4 intro | block 4 open: title, place/time, cast, scenes | empty state | tab visible | A act 4/7 |
| 5 selection | phase-5 intro | block 5 open: "Nothing here yet." | empty state | tab visible | A act 5/7 |
| 6 cards | phase-6 intro | block 6 open: "Card 1 · Arrival" … | empty state | tab visible | A act 6/7 |
| 7 script | phase-7 intro | block 7 open: download link | script text, downloads, scene list | tab hidden | A act 7/7 (bar all done + current); B wraps to act 1/7 |
| ticker | — | — | — | — | heading "Director's ticker", newest entry open, older collapsed |

Both viewports: nothing cut off at 390 px (tabs fit or scroll as in the original), cards in a grid at 1280 px.

- [ ] **Step 3: Fix misses**

A miss in structure or wording is fixed in the task that owns it (with its test extended first), then re-render the affected state with `python3 -m surfaces.inscribe_production.design_gate <state> /tmp/renders-347/<state>__mobile.png --viewport mobile`. Record the final checklist (ticked table) for the PR body.

---

### Task 15: Draft the follow-up issues (spec §1 table, §2.2)

**Files:** none committed. Drafts go into the PR description draft (Task 16) and are opened with `gh issue create` by the coder, each with the label `from:<agent>` per AGENTS.md rule 9 (a human assignee is set by the maintainer; never assign an agent). Plain English, no internal ids.

- [ ] **Step 1: Check none exists already**

Run: `gh issue list --state open --search "monitor piece fields"` and the same for "phase prerequisites", "Workbench footer", "status-line group mode".
Expected: no matching open issue (if one exists, comment on it instead of opening a duplicate).

- [ ] **Step 2: Open the four issues**

1. Title: `inscribe production monitor: show the piece fields once piece-model emits them`
   Body: "The operator monitor (#347) shows per group the act, the interview short forms, the terms and the questions. The original also showed setting, story, characters, core theme and main conflict, and titled the card with the group's theme. Nothing emits these today: piece-model has no `make_block`, so no `piece:*` intent reaches the board. Once a block emits the piece, add these fields to the monitor card, read through `surfaces/inscribe_production/progress.py` like the other fields. Acceptance: with a seeded piece, the card shows each field that is set and only those."
2. Title: `inscribe production: phase prerequisites for the Workbench checklist and the intro`
   Body: "The original Workbench showed 'x of y' per phase and a done/open dot per item, and the phase intro marked each 'what it takes' item as done or open. The new tree has no model of phase prerequisites (the stepper writes every phase as ready). Decide where prerequisites live (template or block), then show the counts and marks on the Workbench and in the intro. This is a data-model choice and needs an ADR before code."
3. Title: `inscribe production Workbench: journal, research, per-phase summaries and term details`
   Body: "The original Workbench had a footer with the journal, research notes and per-phase summaries, term details under the terms block, and an own/AI line under the questions. #347 ported the per-phase blocks only. Add these once their sources exist on the board; the Script tab's PDF buttons, language toggle and 'Setup & roles' table belong to #87/#88."
4. Title: `status-line group mode reads the phase from a key the runtime does not send`
   Body: "In `mode = \"group\"` the status-line block reads the phase from `ev.payload.get(\"id\")`, but the runtime's `phase` event carries `{from, to, cause}`, so the phase is always missing. The production template also runs status-line in `meeting` mode, which only reacts to `tick`, and the surface never ticks, so `status:operator` is never emitted. The operator monitor no longer reads it (#347), so nothing in the production surface depends on it today. Fix the key, and decide whether the production template should run the block in `group` mode at all."

Run per issue: `gh issue create --title "<title>" --body "<body>" --label "from:<agent>"`
Expected: four issue URLs; note their numbers for the PR body.

---

### Task 16: Final verification and pull request text

**Files:** none new.

- [ ] **Step 1: Full suite (once)**

Run: `python3 -m pytest -q`
Expected: all pass, no errors. `stt/` was not touched (`git diff --stat main -- stt` empty), so `cd stt && python -m pytest -q` is not required.

- [ ] **Step 2: Publish check**

Run: `python3 tools/publish_check.py`
Expected: clean (exit 0).

- [ ] **Step 3: Guard greps**

Run: `git diff main --stat`
Expected: only files from this plan's file table, plus the tests named.

Run: `git grep -nE "#[0-9a-fA-F]{3,8}\b" -- surfaces/inscribe_production/monitor.css surfaces/inscribe_production/look-dark.css`
Expected: no output.

Run: `git log main..HEAD --format=%B`
Expected: every message has `Signed-off-by:`, no `Co-Authored-By:` with a real mailbox, no internal ids.

- [ ] **Step 4: PR body (plain English)**

Branch `347-inscribe-production-port-the-group-page`, opened as a draft, marked ready when green. Body:

```
Closes #347

What changed
- Group page: every phase opens with an intro message (phase n of 7, what the phase is for, what it takes), words from the text table and the template.
- Group page: Workbench and Script tabs next to Chat and CoThinker. The Workbench shows one block per phase (terms, questions, interviews, piece, cards, script downloads), only the current one open; the Script tab shows the exported script with its downloads, or an empty state.
- Interview recording works in production: the button acts on the interview-round block (now in recording mode), pause and continue stay on the phone, and condense writes an interview up as soon as it stops. The old tool call that answered 409 is gone.
- Operator monitor replaces the count dashboard: one card per group with Act n/7 and a seven-step bar, the interview lines, terms, questions and a collapsible log, plus a page-level bot assignment table and the ticker. It now reads each group's room intents (read-only) and takes its look from the design tokens.
- Complete English text table for the page.
- Design gate: 44 states (five tabs per phase, the paused interview, one monitor state per phase, the ticker) on example data for two invented groups; `--all` renders every state.

Additive changes outside the surface
- condense: the interview write-up payload gains `interview` and `interviews` (every write-up so far); existing keys unchanged.
- SessionHost: optional `llm_for` keyword (default keeps today's behaviour).
- template: `mode = "recording"` on the production interview-round entry.

Deviation from the design
- The fixture writes the block payloads literally instead of importing the blocks' view functions, because surfaces may not import blocks (import-boundary test); a test pins each payload to the view function.

Open assumption
- <the model column: verified / shows "—"; from Task 8>

Render evidence
- <ticked checklist from Task 14>

Follow-ups
- <the four issue numbers from Task 15>
```

End the PR body with the attribution line the session requires.

- [ ] **Step 5: Hand-off**

No push from the coding session. Report the branch for the push and the draft PR.

---

## Self-review notes

- Spec coverage: §4.1 → Task 5; §4.2 → Task 4; §4.3 → Task 5; §4.4 → Task 6; §5.1–§5.2 → Task 10, Task 11; §5.3 → Task 7; §6.1 → Task 8; §6.2, §6.5, §6.6, §7 (monitor) → Task 9; §7 (group page) → Tasks 5, 6; §8 → Task 1 (+ `monitor.index` in Task 9); §9 → Tasks 3, 13; §10.1 → Task 12; §10.2 → Tasks 2–11, 13; §10.4 → Task 14; §1 table and §2.2 → Task 15; §2.4 docstrings → Task 10.
- Names used across tasks: `progress.terms_of/questions_of/interviews_of/piece_of/script_of/is_recording/interview_label/short_forms/group_progress/GroupProgress/LOG_LIMIT`, `fixture.load/seed/seed_notes/FixtureLlm/fixture_loader`, `workbench.workbench_html/script_html/SECTIONS`, `dashboard.create_app/monitor_html/ticker_html/ticker_entries`, `design_gate.parse_state/Gate/GROUP_TABS/TOKEN/TOKEN_B/OPERATOR_TOKEN`, conftest `make_host`.
