# InScribe Production group page: close the remaining gaps (issue #358) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the group-page elements of issue #358 that have a data source on `main` (phase suggestion text, interview-guide bubble, Workbench term details and guide, guide page, Script-tab link and print hint, CoThinker questions overview), correct the design gate (production listen offer in non-listening states, listening states wait for the room-check countdown), and add the missing tests (term board, foreign phone), with one failing-first test per #358 item.

**Architecture:** The surface reads what already exists (design §2, approach A): fixed words go to `page-text.toml`; the interview guide is read from the file the interview-questions block writes (`<session_dir>/artefacts/interview-questions/guide.<lang>.md`); the questions overview reads `terms:board` and `choices:questions`, which the page already reads. Readers live in `progress.py`, the guide's four views in a new `guide.py`, and `intro.py`, `group_view.py`, `workbench.py`, `page.py`, `app.py` call them. No block, template, ADR or `static/` change.

**Tech Stack:** Python 3.11+, FastAPI (`TestClient`), pytest, Playwright/Chromium (browser tests skip cleanly without it), TOML text tables.

**Design:** `docs/superpowers/specs/2026-12-07-inscribe-production-group-gaps-design.md` (cited as **design §n**). **Measurements:** `docs/superpowers/specs/2026-12-07-inscribe-production-group-gaps-measurements.md` (cited as **M§n**). The task description is GitHub issue #358.

**Corrections to the design that this plan applies (they win over the design text):**

- **R1** Every new German value uses real umlauts (ä ö ü ß), like the existing `[de.*]` tables: "für", "hört", "Groß", "zurück", "wörtlich". The design §5 table's `fuer` / `hoert` / `fuers` transcriptions are corrected in Task 1. The German originals quoted from the original build (phases 1, 5, 6, 7) are written with umlauts too.
- **R2** The base is `main` **after** the #357 launcher fix has merged. Task 0 verifies that and stops otherwise. Every design-gate step is written against the #357 version of `design_gate.py` (it has `Gate._open_tab`, `states.toml` declares 42 states).
- **R3** Item 1a ("phase N complete" summary) stays **not ported, waits on #353**. No trigger rule is invented. The PR body says so in plain words (Task 12).
- **R4 (planner, small).** The guide bubble (design §4.3) is checked on every `GroupView.sync()` while the group is in the recording phase, not only at the moment of the phase move. It is still posted once per group, right after the intro. Why: the design gate (and any real group whose block writes the guide a moment late) moves the phase first and only then writes the guide file. If the check ran only at the phase move, `group-interviews-chat` would render without the bubble whenever it is rendered on its own.

## Global Constraints

- No hex colour literal anywhere new (`look-dark.css`: `test_authored_look_file_writes_no_colour_literal`; `surfaces/design/tests/test_no_hardcoded_colors.py`). Colours, fonts and sizes come from the page tokens (`var(--…)`) only (AGENTS.md rule 11, ADR 0023, ADR 0033).
- `surfaces/inscribe_production/static/` stays byte-identical (`static/SOURCES.toml` test). No file under `static/` is touched.
- No `blocks.*` import in surface production code (`tests/test_import_boundaries.py`). Test files may import blocks to pin a payload.
- Every word the page shows is a `page-text.toml` key in both `de` and `en`. No German or English literal in Python code. Tests read rendered text from `page.page_text("en")` or from the template, never as a literal (the only exceptions are pins of the original wording, as `test_page_text.py` already does).
- English in code, comments, commits, docs. German only in `[de.*]` values, with real umlauts (R1).
- Every commit: `git commit -s` with a body line `Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)`. No other trailer. No internal task id, tool name or local path in a commit message or the PR body.
- Example data is invented and neutral (`fixtures/progress.toml`: harbour, market). No real names, places, teams or events.
- Renders and other outputs go to `/tmp/inscribe-358-renders/` (outside the repository). Nothing rendered is committed.
- One command per shell call. No `cd`, no `&&` or `;`, no shell variables, no loops, no `$( )`. Long commands get a 900000 ms timeout and run in the foreground.
- `git push` and `gh pr create` are **not** run by the coding agent: its settings deny `git push`. The run ends with every task committed on the branch. The calling shell pushes, opens the draft PR with the body file from Task 12, and runs `gh run watch`.

## Hotspots (design §10)

Issue #359 (monitor and ticker) is planned in parallel and merges **after** this one. It shares these files. Change them **additively only**: new keys, new keyword arguments with defaults, new functions, new sections. Never rename, reorder or remove what is there.

| file | this PR |
|---|---|
| `surfaces/inscribe_production/fixture.py` | new keyword arguments with defaults (`terms_payload(…, details=())`, `questions_payload(…, terms=None)`), new `guide_markdown`, one more section in `seed` |
| `surfaces/inscribe_production/fixtures/progress.toml` | new keys per group (`question_terms`, `guide_opening`, `guide_closing`, `term_details`) |
| `surfaces/inscribe_production/design_gate.py` | `_listening` flag, `_offer` method, one more wait in the listening branch, docstring paragraph |
| `surfaces/inscribe_production/states.toml` | **unchanged** |
| `surfaces/inscribe_production/page-text.toml` | new tables `phase_suggestion`, `guide`; new keys in `phase_intro`, `workbench`, `script`, `cothinker`; one changed `en` value (`js_chat.kal_stille`) |
| `surfaces/inscribe_production/tests/test_page_text.py` | `NEW_KEYS` grows; three new tests appended |

## File map

| file | change | responsibility |
|---|---|---|
| `surfaces/inscribe_production/page-text.toml` | modify | every new word, `de` + `en` |
| `surfaces/inscribe_production/intro.py` | modify | offer line + suggestion paragraph |
| `surfaces/inscribe_production/progress.py` | modify | `QUESTIONS_BLOCK`, `Guide`, `parse_guide`, `guide_path`, `guide_of`, `term_details_of`, `questions_by_term` |
| `surfaces/inscribe_production/fixture.py` | modify | term details, questions by term, guide file |
| `surfaces/inscribe_production/fixtures/progress.toml` | modify | invented example data for the above |
| `surfaces/inscribe_production/guide.py` | **create** | the guide as chat text, plain text, Workbench block, page |
| `surfaces/inscribe_production/app.py` | modify | `GET /g/{token}/guide`; guide to the Workbench; overview to the CoThinker panel |
| `surfaces/inscribe_production/group_view.py` | modify | one guide bubble in the recording phase |
| `surfaces/inscribe_production/workbench.py` | modify | `dl.wb-begriffe`, guide block, Script-tab link and print hint |
| `surfaces/inscribe_production/page.py` | modify | `questions_overview_html`; `cothinker_panel(…, overview="")` |
| `surfaces/inscribe_production/look-dark.css` | modify | `.guide*`, `.wb-begriffe`, `.wb-guide`, `.tb-wege`, `.tb-print` rules, tokens only |
| `surfaces/inscribe_production/design_gate.py` | modify | per-state listen offer; countdown wait |
| `docs/architecture/blocks-inventory.md` | modify | map `guide.py` |
| tests (`surfaces/inscribe_production/tests/`) | modify / create | see each task |

## Test-to-item table (design §7; each test fails when only its own element is removed)

| #358 item | test (file :: name) | mutant that makes it fail | task |
|---|---|---|---|
| 1b | `test_phase_intro.py::test_each_phase_entry_adds_its_suggestion` | `intro.py` drops the suggestion paragraph | 2 |
| 1c | `test_guide.py::test_entering_the_interview_phase_posts_the_guide_once` | `group_view.py` drops the guide bubble | 6 |
| 1d | `test_gate_listen_offer_chromium.py::test_chat_state_of_the_script_phase_shows_the_mic` | the gate passes `everywhere` for every state | 10 |
| 2 | `test_tabs_workbench.py::test_workbench_phase_two_links_the_guide` | `workbench.py` drops the guide block | 7 |
| 2 | `test_tabs_workbench.py::test_workbench_phase_one_shows_term_details` | `workbench.py` drops `dl.wb-begriffe` | 7 |
| 3 | `test_guide.py::test_guide_page_shows_opening_questions_closing_and_back_link` | the route renders without the questions list | 5 |
| 3 | `test_guide.py::test_guide_page_before_the_guide_says_so` | the route drops the empty text | 5 |
| 4 | `test_script_tab.py::test_script_tab_links_where_we_are_and_hints_printing` | `script_html` drops the link | 8 |
| 5 | `test_cothinker_overview.py::test_questions_phase_shows_questions_per_term` | `cothinker_html` passes no overview | 9 |
| 5 | `test_cothinker_overview_chromium.py::test_term_board_shows_the_terms` | term-board rows stay at opacity 0 | 10 |
| 6a | `test_listening_states_chromium.py::test_listening_state_shows_the_countdown` | the gate stops waiting for the panel | 10 |
| 6b | `test_foreign_phone_chromium.py::test_a_second_phone_sees_the_open_interview` | `chat/state` reports `interviewmodus` false | 11 |

Plus reader tests (Task 3), fixture pins (Task 4) and the `test_page_text.py` key sets (Task 1).

---

### Task 0: Verify the base and set up the branch

**Files:** none changed.

- [ ] **Step 1: Fetch main**

Run: `git fetch origin main`
Expected: exit 0.

- [ ] **Step 2: Check which branch you are on**

Run: `git branch --show-current`
Expected: `358-inscribe-production-group-page-close-the`. If it prints anything else and that branch does not exist yet, run `git switch -c 358-inscribe-production-group-page-close-the origin/main`. If it exists, run `git switch 358-inscribe-production-group-page-close-the`.

- [ ] **Step 3: Verify that the #357 launcher fix is in the base (R2)**

Run: `grep -c "def _open_tab" surfaces/inscribe_production/design_gate.py`
Expected: `1`

Run: `grep -c '^  "group-' surfaces/inscribe_production/states.toml`
Expected: `34`

Run: `grep -c "group-interviews-cothinker" surfaces/inscribe_production/states.toml`
Expected: `0`

**If any of the three differs: STOP.** Report "#357 (design-gate launcher fix) is not on main yet; #358 builds on it (design §Base). Waiting for #357 to merge." Do not port the #357 changes yourself.

- [ ] **Step 4: Bring the design documents onto the branch (only if missing)**

Run: `git log --oneline -1 -- docs/superpowers/specs/2026-12-07-inscribe-production-group-gaps-design.md`
Expected: one commit line. If it prints nothing, find the three commits that added the measurements, the design and this plan:

Run: `git log --all --reverse --format=%h -- docs/superpowers/specs/2026-12-07-inscribe-production-group-gaps-measurements.md docs/superpowers/specs/2026-12-07-inscribe-production-group-gaps-design.md docs/superpowers/plans/2026-12-07-inscribe-production-group-gaps.md`
Expected: three short hashes, oldest first. Cherry-pick them in that order (one call, hashes as arguments): `git cherry-pick <first> <second> <third>`.

- [ ] **Step 5: Baseline of the surface suite**

Run: `python3 -m pytest -q surfaces/inscribe_production`
Expected: exit 0 (`passed`, possibly `skipped` for Chromium tests). Note the numbers for the final comparison.

---

### Task 1: Words (page-text) for every new element

**Files:**
- Modify: `surfaces/inscribe_production/page-text.toml`
- Test: `surfaces/inscribe_production/tests/test_page_text.py`

**Interfaces:**
- Produces (text keys, both languages): `phase_intro.offer`; table `phase_suggestion` with one key per production phase id (`terms`, `questions`, `interviews`, `frame`, `selection`, `cards`, `script`); table `guide` with `title` (`{title}`), `chat_head`, `opening`, `questions`, `closing`, `empty`, `back`; `workbench.guide_label`, `workbench.guide_link`; `script.where_we_are`, `script.print_hint`; `cothinker.questions_heading`, `cothinker.questions_empty`, `cothinker.questions_open`. Changed: `en.js_chat.kal_stille`.

- [ ] **Step 1: Write the failing tests**

In `surfaces/inscribe_production/tests/test_page_text.py` replace the `NEW_KEYS` dict with:

```python
# surfaces/inscribe_production/tests/test_page_text.py (NEW_KEYS)
NEW_KEYS = {
    "phase_intro": {"head", "needs", "offer"},
    "phase_needs": set(PRODUCTION_PHASES),
    "phase_suggestion": set(PRODUCTION_PHASES),
    "workbench": {"hint", "empty", "interview_short", "interview_fallback", "place", "time",
                  "cast", "scenes", "card", "guide_label", "guide_link"},
    "script": {"heading", "empty", "downloads", "scenes", "where_we_are", "print_hint"},
    "guide": {"title", "chat_head", "opening", "questions", "closing", "empty", "back"},
    "monitor": {"heading", "as_of", "ticker_link", "act", "interviews", "terms", "questions",
                "log", "counts", "phase_change", "tool_ok", "tool_failed", "bots", "bot_columns",
                "no_model", "nothing_yet", "no_groups", "ticker_heading", "ticker_empty", "index"},
}
```

(If #359 or another merged change has already grown the `monitor` set, keep its current value; only the lines above that name the new keys are this task's change.)

Append at the end of the file:

```python
# surfaces/inscribe_production/tests/test_page_text.py (appended)
# ae/oe/ue transcriptions the new German values must not use (real umlauts instead)
TRANSCRIBED = re.compile(r"\b(fuer|fuers|hoert|zurueck|Gross|woertlich|naechste|ueberarbeitet|fuehrt|schaerfen)\b")
NEW_GERMAN = [("phase_intro", "offer"), ("cothinker", "questions_heading"),
              ("cothinker", "questions_empty"), ("cothinker", "questions_open"),
              ("workbench", "guide_label"), ("workbench", "guide_link"),
              ("script", "where_we_are"), ("script", "print_hint")]


def test_cothinker_questions_overview_words_exist_in_both_languages():
    for language in ("de", "en"):
        assert {"questions_heading", "questions_empty", "questions_open"} <= set(TEXT[language]["cothinker"])


def test_new_german_values_use_real_umlauts():
    values = [TEXT["de"][s][k] for s, k in NEW_GERMAN]
    values += list(TEXT["de"]["phase_suggestion"].values()) + list(TEXT["de"]["guide"].values())
    assert [v for v in values if TRANSCRIBED.search(v)] == []


def test_room_check_countdown_follows_the_original_english_wording():
    assert TEXT["en"]["js_chat"]["kal_stille"] == "Stay quiet — {s} s left, measuring the room …"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_page_text.py`
Expected: FAIL: `test_new_sections_exist_in_both_languages_with_exactly_their_keys` (KeyError `phase_suggestion`), `test_cothinker_questions_overview_words_exist_in_both_languages`, `test_new_german_values_use_real_umlauts` (KeyError), `test_room_check_countdown_follows_the_original_english_wording`.

- [ ] **Step 3: Add the German words**

In `surfaces/inscribe_production/page-text.toml`:

Under `[de.cothinker]` append:

```toml
# surfaces/inscribe_production/page-text.toml ([de.cothinker], appended)
questions_heading = "Eure Fragen"
questions_empty = "Hier erscheinen eure Fragen, je Begriff."
questions_open = "noch keine Frage"
```

Under `[de.phase_intro]` append:

```toml
# surfaces/inscribe_production/page-text.toml ([de.phase_intro], appended)
offer = "Mein Vorschlag für diese Phase - sagt gern, wenn ihr es anders wollt:"
```

Directly after the `[de.phase_needs]` table insert:

```toml
# surfaces/inscribe_production/page-text.toml (new table after [de.phase_needs])
# The long suggestion paragraph of each phase intro, after the original build.
# Phases 1, 5, 6, 7: its German text; phases 2-4 had no German original
# (design A2), so they are faithful renderings of the English, with the
# page's own German button labels.
[de.phase_suggestion]
terms = "Hier kommt eure Begriffsliste aus dem Plenum zu mir. Ihr schickt sie getippt oder als Sprachnachricht, so wie sie bei euch an der Wand steht. Ich halte sie fest, ordne sie und frage nach, wo ein Begriff noch zu groß ist. Am Ende stehen die Kernbegriffe, mit denen ihr weiterarbeitet."
questions = "Jetzt schreibt ihr zuerst eure eigenen Interviewfragen zu euren Begriffen, als Gruppe, im Chat oder per Sprache. Wenn ihr genug habt, zeige ich euch Fragen, die ich zu denselben Begriffen vorschlagen würde, eine nach der anderen, jede markiert mit (eure) oder (KI), und ihr entscheidet Frage für Frage, was bleibt, was geht und was überarbeitet wird. Dann einigen wir uns, wie ihr ein Gespräch beginnt und beendet. Am Ende habt ihr einen Leitfaden zum Mitnehmen."
interviews = "Jetzt führt ihr die Interviews - den Leitfaden habt ihr dabei. Tippt Interview aufnehmen, dann nimmt das Handy das Gespräch auf; mit ⏸ Pause und ▶ Weiter könnt ihr es unterbrechen. Ist das Interview vorbei, tippt ■ Beenden. Ich tippe alles ab und fasse das Interview selbst zusammen - die Themen und die wörtlichen Zitate, mit denen wir später arbeiten. Für die nächste Person tippt wieder Interview aufnehmen."
frame = 'Ab hier erfinden wir - frei, ohne Material. Ihr entscheidet, wo euer Stück spielt (Ort, Zeit, Anlass), wer darin vorkommt und was passiert: die Geschichte im Umriss, wie sie endet, und die Abfolge der Szenen mit Titel, einem Satz, den Figuren und einer vorgeschlagenen Form. Wenn ihr wollt, helfe ich mit Vorschlägen. Gleich danach kommen die Interviews dazu und schärfen, was ihr gebaut habt. Zum Brainstormen drückt "Zuhören starten" - derselbe Knopf wie in Phase 1 - und redet einfach; der CoThinker-Tab zeigt ab und zu seine Gedanken. Drückt "Diskussion fertig", wenn ihr fertig seid.'
selection = "Jetzt kommen die Interviews zurück: neben jede Szene lege ich die passenden Stellen mit ihrem wörtlichen Zitat, und ihr sortiert sie -- behalten oder weg. Mehr passiert in dieser Phase nicht. Wenn ihr fertig seid, tippt Done; danach baut ihr aus eurer Auswahl Szene für Szene eine Karte."
cards = "Jetzt wird jede Szene zu einer Karte: worum es geht, wo, wer, was passiert, und die Interviewstellen, die sie tragen -- im Original. Eine Karte nach der anderen; ihr speichert sie oder sagt, was anders sein soll. Am Ende schaue ich einmal aufs Ganze, dann kommt das Stage Script."
script = "Jetzt wird aus jeder Karte das Stage Script, in eurem Format -- Szene für Szene. Ihr lest sie im Script-Tab und speichert sie oder sagt, was anders sein soll."
```

Under `[de.workbench]` append:

```toml
# surfaces/inscribe_production/page-text.toml ([de.workbench], appended)
guide_label = "Leitfaden"
guide_link = "Groß und zum Ausdrucken"
```

Under `[de.script]` append, and directly after the `[de.script]` table insert the new `[de.guide]` table:

```toml
# surfaces/inscribe_production/page-text.toml ([de.script], appended)
where_we_are = "‹ Arbeitsstand"
print_hint = "Zum Ausdrucken: die Druckfunktion des Browsers — je Szene eine Seite, ohne Leisten und Farben."

# The interview guide: chat bubble, Workbench block and page /g/<token>/guide.
[de.guide]
title = "Leitfaden — {title}"
chat_head = "Euer Leitfaden fürs Interview:"
opening = "So fangt ihr an:"
questions = "Eure Fragen:"
closing = "So hört ihr auf:"
empty = "Der Leitfaden entsteht in Phase 2."
back = "← zurück zum Arbeitsstand"
```

- [ ] **Step 4: Add the English words**

Under `[en.cothinker]` append:

```toml
# surfaces/inscribe_production/page-text.toml ([en.cothinker], appended)
questions_heading = "Your questions"
questions_empty = "Your questions will appear here, term by term."
questions_open = "no question yet"
```

In `[en.js_chat]` change the `kal_stille` line to the original English wording (M§6a):

```toml
# surfaces/inscribe_production/page-text.toml ([en.js_chat], changed line)
kal_stille = "Stay quiet — {s} s left, measuring the room …"
```

Under `[en.phase_intro]` append:

```toml
# surfaces/inscribe_production/page-text.toml ([en.phase_intro], appended)
offer = "My suggestion for this phase - tell me if you want it differently:"
```

Directly after the `[en.phase_needs]` table insert (the original long-format English verbatim; phases 5-7 the card variants, M§1b):

```toml
# surfaces/inscribe_production/page-text.toml (new table after [en.phase_needs])
# The long suggestion paragraph of each phase intro, verbatim from the
# original build's long format (phases 5-7: its card variants).
[en.phase_suggestion]
terms = "This is where your list of terms from the plenary comes to me. Send it typed or as a voice message, just as it is on your wall. I keep it, sort it and ask where a term is still too big. At the end you have the core terms you will keep working with."
questions = "Now you write your own interview questions for your terms first, as a group, in chat or by voice. Once you have enough, I show you questions I would suggest for the same terms, one at a time, each marked (yours) or (AI), and you decide question by question what stays, what goes and what gets reworked. Then we agree on how you open and close a conversation. At the end you have an interview guide to take with you."
interviews = "Now you do the interviews - you have the guide with you. Tap Start interview and the phone records the conversation; with ⏸ Pause and ▶ Continue you can interrupt it. When the interview is over, tap ■ Stop. I type everything up and summarise the interview by myself - the themes and the word-for-word quotes we will work with later. For the next person, tap Start interview again."
frame = 'From here on we invent - freely, without material. You decide where your play is set (place, time, occasion), who is in it, and what happens: the story in outline, how it ends, and the sequence of scenes with a title, one sentence, the characters and a suggested form. I help with suggestions if you want. Right after that the interviews come in and sharpen what you have built. To brainstorm, press "Start listening" - the same button as in phase 1 - and just talk; the CoThinker tab shows its thoughts from time to time. Press "Discussion done" when you are finished.'
selection = "Now the interviews come back: next to every scene I place the passages that fit, with their word-for-word quote, and you sort them -- keep or drop. That is all this phase does. When you are done, tap Done; then you turn your selection into one card per scene."
cards = "Now every scene becomes one card: what it is about, where, who, what happens, and the interview passages that carry it -- in the original. One card at a time; you save it or tell me what should change. At the end I take one look at the whole, then comes the Stage Script."
script = "Now every card becomes the stage script, in your format -- scene by scene. You read each one in the Script tab and save it or tell me what should change."
```

Under `[en.workbench]` append:

```toml
# surfaces/inscribe_production/page-text.toml ([en.workbench], appended)
guide_label = "Interview guide"
guide_link = "Large and printable"
```

Under `[en.script]` append, and directly after the `[en.script]` table insert the new `[en.guide]` table:

```toml
# surfaces/inscribe_production/page-text.toml ([en.script], appended)
where_we_are = "‹ Where we are"
print_hint = "To print: use your browser's print function — one page per scene, without bars and colours."

# The interview guide: chat bubble, Workbench block and page /g/<token>/guide.
[en.guide]
title = "Interview guide — {title}"
chat_head = "Your interview guide:"
opening = "How to start:"
questions = "Your questions:"
closing = "How to finish:"
empty = "The interview guide is created in phase 2."
back = "← back to where we are"
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_page_text.py`
Expected: PASS (all tests, including the existing `test_english_values_are_not_the_german_ones`, `test_no_known_german_word_in_the_english_table`, `test_english_values_keep_the_format_fields_of_the_german_ones`).

- [ ] **Step 6: Commit**

```bash
git add surfaces/inscribe_production/page-text.toml surfaces/inscribe_production/tests/test_page_text.py
git commit -s -m "feat(inscribe-production): words for the phase suggestion, the interview guide, the Script-tab link and the questions overview" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

(Run `git add` and `git commit` as two separate calls.)

---

### Task 2: Phase suggestion text in every phase intro (item 1b)

**Files:**
- Modify: `surfaces/inscribe_production/intro.py:19-28`
- Test: `surfaces/inscribe_production/tests/test_phase_intro.py`

**Interfaces:**
- Consumes: `page.page_text(language)["phase_intro"]["offer"]`, `["phase_suggestion"][<phase id>]` (Task 1).
- Produces: `phase_intro(phases, current, language) -> str` keeps its signature. Output: `**head**`, goal, offer line, suggestion, needs, joined by blank lines. A phase id without a `phase_suggestion` entry gives exactly today's three parts.

- [ ] **Step 1: Write the failing tests**

Append to `surfaces/inscribe_production/tests/test_phase_intro.py`:

```python
# surfaces/inscribe_production/tests/test_phase_intro.py (appended)
def test_phase_suggestion_keys_equal_the_template_phase_ids():
    text = tomllib.loads(page.PAGE_TEXT.read_text(encoding="utf-8"))
    ids = [p["id"] for p in PHASES]
    assert list(text["en"]["phase_suggestion"]) == ids
    assert list(text["de"]["phase_suggestion"]) == ids


@pytest.mark.parametrize("number,phase", list(enumerate(PHASES, 1)), ids=[p["id"] for p in PHASES])
def test_each_phase_entry_adds_its_suggestion(client, number, phase):
    _goto(client, phase["id"])
    last = _bot_texts(client)[-1]
    text = page.page_text("en")
    offer = text["phase_intro"]["offer"]
    suggestion = text["phase_suggestion"][phase["id"]]
    needs = text["phase_intro"]["needs"].format(needs=text["phase_needs"][phase["id"]])
    assert offer in last and suggestion in last
    assert (last.index(phase["goal"]["en"]) < last.index(offer)
            < last.index(suggestion) < last.index(needs))


def test_a_phase_without_a_suggestion_keeps_the_short_intro():
    from shared.phases import PhaseSpec
    from surfaces.inscribe_production.intro import phase_intro
    spec = PhaseSpec(id="other-phase", titles={"en": "Other"}, blocks=(), surfaces=(),
                     goal={"en": "A goal."})
    text = page.page_text("en")["phase_intro"]
    head = text["head"].format(number=1, total=1, name="Other")
    assert phase_intro([spec], "other-phase", "en") == (
        f"**{head}**\n\nA goal.\n\n{text['needs'].format(needs='')}")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_phase_intro.py`
Expected: FAIL: the seven `test_each_phase_entry_adds_its_suggestion[...]` cases (`assert offer in last`). `test_phase_suggestion_keys_equal_the_template_phase_ids` and `test_a_phase_without_a_suggestion_keeps_the_short_intro` already pass (Task 1 added the table; the short intro is today's).

- [ ] **Step 3: Implement**

Replace the body of `phase_intro` in `surfaces/inscribe_production/intro.py` and update the module docstring:

```python
# surfaces/inscribe_production/intro.py
"""The bot message a group sees on entering a phase (issues #347, #358):
phase n of 7, what the phase is for (the template's goal), the offer line
and the phase's suggestion paragraph (`phase_suggestion` of page-text.toml,
after the original build), what it takes (`phase_needs`). A phase without a
suggestion entry gets no offer line and no paragraph. No words live here."""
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
    parts = [f"**{head}**", page._title(spec.goal, language)]
    suggestion = text.get("phase_suggestion", {}).get(current, "")
    if suggestion:
        parts += [text["phase_intro"]["offer"], suggestion]
    parts.append(text["phase_intro"]["needs"].format(needs=text["phase_needs"].get(current, "")))
    return "\n\n".join(parts)
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_phase_intro.py`
Expected: PASS (all, including the existing `test_each_phase_entry_adds_its_intro` and `test_the_intro_head_renders_bold`).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/intro.py surfaces/inscribe_production/tests/test_phase_intro.py
git commit -s -m "feat(inscribe-production): every phase intro carries the original suggestion paragraph" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 3: Readers for the guide, the term details and the questions by term

**Files:**
- Modify: `surfaces/inscribe_production/progress.py`
- Test: `surfaces/inscribe_production/tests/test_progress_readers.py`

**Interfaces (produces):**

```python
QUESTIONS_BLOCK: str = "interview-questions"

@dataclass(frozen=True)
class Guide:
    opening: str
    questions: tuple[str, ...]
    closing: str

def parse_guide(text: str) -> Guide | None
def guide_path(session_dir: Path | str, language: str) -> Path   # <session_dir>/artefacts/interview-questions/guide.<language>.md
def guide_of(session_dir: Path | str, language: str) -> Guide | None
def term_details_of(intents: Sequence[ViewIntent]) -> list[dict]  # [{"term", "reason", "double_meaning"}], only entries with a reason or a double meaning
def questions_by_term(intents: Sequence[ViewIntent]) -> list[tuple[str, list[str]]]
```

`parse_guide` reads the structure of the block's markdown, not its words: sections start at lines beginning `## `; the first section with lines `<n>. <text>` is the questions; the section before it is the opening, the section after it the closing. No such section (including the block's "No guide yet" sentence and the empty string) gives `None`.

`questions_by_term` returns every term of `terms_of` in its order with the non-rejected rows of the `choices:questions` group whose `heading` is that term (an empty list when it has none), then every other group that has rows, in payload order.

- [ ] **Step 1: Write the failing tests**

Append to `surfaces/inscribe_production/tests/test_progress_readers.py`:

```python
# surfaces/inscribe_production/tests/test_progress_readers.py (appended)
from blocks.interview_questions.long import TEXT_NO_GUIDE_YET, build_guide  # noqa: E402
from blocks.interview_questions.selection import build_choice_groups  # noqa: E402

OPENING = "We say who we are."
CLOSING = "We say thank you."
QS = ["What does a normal night look like?", "Who do you hand over to?"]


def _by_term(questions, rejected=()):
    """`choices:questions` as the interview-questions and choice-list blocks build it."""
    groups = build_choice_groups(questions)
    items = {q["id"]: {"text": q["text"], "state": "rejected" if q["id"] in rejected else "accepted"}
             for q in questions}
    data = {"title": "Questions",
            "groups": [{"heading": g["heading"], "items": [i["id"] for i in g["items"]]} for g in groups],
            "items": items, "allow_edit": True, "done_label": "Done"}
    return _intent("choices:questions", build_view("questions", data), kind="choice_list")


def _board(entries):
    return _intent("terms:board", {"terms": entries, "selectable": False}, kind="choice_list")


def test_parse_guide_reads_opening_questions_and_closing():
    text = build_guide([{"text": q} for q in QS], OPENING, CLOSING)
    assert progress.parse_guide(text) == progress.Guide(OPENING, tuple(QS), CLOSING)


def test_parse_guide_without_opening_or_closing():
    assert progress.parse_guide(build_guide([{"text": q} for q in QS], "", CLOSING)) == \
        progress.Guide("", tuple(QS), CLOSING)
    assert progress.parse_guide(build_guide([{"text": q} for q in QS], OPENING, "")) == \
        progress.Guide(OPENING, tuple(QS), "")


def test_parse_guide_without_questions_is_none():
    assert progress.parse_guide(TEXT_NO_GUIDE_YET) is None
    assert progress.parse_guide(build_guide([], OPENING, CLOSING)) is None
    assert progress.parse_guide("") is None


def test_guide_of_reads_the_interview_questions_artefact(tmp_path):
    path = tmp_path / "artefacts" / progress.QUESTIONS_BLOCK / "guide.en.md"
    path.parent.mkdir(parents=True)
    path.write_text(build_guide([{"text": q} for q in QS], OPENING, CLOSING), encoding="utf-8")
    assert progress.guide_path(tmp_path, "en") == path
    assert progress.guide_of(tmp_path, "en") == progress.Guide(OPENING, tuple(QS), CLOSING)
    assert progress.guide_of(tmp_path, "de") is None


def test_term_details_keep_only_terms_with_a_reason_or_a_double_meaning():
    board = _board([{"term": "harbour", "reason": "on every wall", "double_meaning": ""},
                    {"term": "waiting", "reason": "", "double_meaning": ""},
                    {"term": "night shift", "reason": "", "double_meaning": "a change of view"}])
    assert progress.term_details_of([board]) == [
        {"term": "harbour", "reason": "on every wall", "double_meaning": ""},
        {"term": "night shift", "reason": "", "double_meaning": "a change of view"}]
    assert progress.term_details_of([_intent("words-confirmed", {"confirmed": ["a"]})]) == []


def test_questions_by_term_follows_the_term_order_and_keeps_open_terms():
    board = _board([{"term": "harbour"}, {"term": "night shift"}, {"term": "waiting"}])
    listing = _by_term([{"id": "q1", "term": "waiting", "text": "What do you wait for?"},
                        {"id": "q2", "term": "night shift", "text": "What is a normal night?"},
                        {"id": "q3", "term": "night shift", "text": "Who comes at night?"},
                        {"id": "q4", "term": None, "text": "Anything else?"}],
                       rejected={"q3"})
    assert progress.questions_by_term([board, listing]) == [
        ("harbour", []),
        ("night shift", ["What is a normal night?"]),
        ("waiting", ["What do you wait for?"]),
        ("Other", ["Anything else?"])]


def test_questions_by_term_without_anything_is_empty():
    assert progress.questions_by_term([]) == []
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_progress_readers.py`
Expected: FAIL with `AttributeError: module 'surfaces.inscribe_production.progress' has no attribute 'parse_guide'` (and `Guide`, `QUESTIONS_BLOCK`, `term_details_of`, `questions_by_term`).

- [ ] **Step 3: Implement**

In `surfaces/inscribe_production/progress.py`:

Change the imports at the top to:

```python
# surfaces/inscribe_production/progress.py (imports)
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence
```

After `RECORDING_KEY = "interview:recording"` add:

```python
# surfaces/inscribe_production/progress.py (constant)
#: the template's interview-questions block id; the block writes its guide to
#: <session_dir>/artefacts/<block id>/guide.<lang>.md (shared/session_runtime.py)
QUESTIONS_BLOCK = "interview-questions"
GUIDE_FILE = "guide.{language}.md"
_SECTION = "## "
_NUMBERED = re.compile(r"^\d+\.\s+(\S.*?)\s*$")
```

After `questions_of` add:

```python
# surfaces/inscribe_production/progress.py (after questions_of)
def term_details_of(intents: Sequence[ViewIntent]) -> list[dict]:
    """Reason and double meaning per term of `terms:board`, only for terms
    that carry one of them (the confirmed-words table carries neither)."""
    board = _by_id(intents, TERMS_BOARD)
    out = []
    for entry in _payload(board).get("terms") or [] if board else []:
        term = _term(entry)
        if term is None or not isinstance(entry, Mapping):
            continue
        reason = str(entry.get("reason") or "").strip()
        double = str(entry.get("double_meaning") or "").strip()
        if reason or double:
            out.append({"term": term, "reason": reason, "double_meaning": double})
    return out


def questions_by_term(intents: Sequence[ViewIntent]) -> list[tuple[str, list[str]]]:
    """Every term in board order with its kept questions (the choice-list
    group headed by that term), then every other group that has questions."""
    listing = _by_id(intents, QUESTIONS)
    order: list[str] = []
    rows_of: dict[str, list[str]] = {}
    for group in _payload(listing).get("groups") or [] if listing else []:
        if not isinstance(group, Mapping):
            continue
        heading = str(group.get("heading") or "")
        if heading not in rows_of:
            order.append(heading)
            rows_of[heading] = []
        rows_of[heading] += [row["text"] for row in group.get("rows") or []
                             if isinstance(row, Mapping) and row.get("state") != "rejected"
                             and isinstance(row.get("text"), str)]
    terms = terms_of(intents)
    return ([(t, rows_of.get(t, [])) for t in terms]
            + [(h, rows_of[h]) for h in order if h not in terms and rows_of[h]])
```

After `is_recording` add:

```python
# surfaces/inscribe_production/progress.py (after is_recording)
@dataclass(frozen=True)
class Guide:
    opening: str
    questions: tuple[str, ...]
    closing: str


def parse_guide(text: str) -> Guide | None:
    """The interview guide the interview-questions block writes, read by its
    structure (sections, numbered lines), never by its headings."""
    sections: list[list[str]] = []
    for line in text.splitlines():
        if line.startswith(_SECTION):
            sections.append([])
        elif sections:
            sections[-1].append(line)
    for index, body in enumerate(sections):
        questions = tuple(m.group(1) for m in map(_NUMBERED.match, body) if m)
        if questions:
            opening = "\n".join(sections[index - 1]).strip() if index > 0 else ""
            closing = "\n".join(sections[index + 1]).strip() if index + 1 < len(sections) else ""
            return Guide(opening, questions, closing)
    return None


def guide_path(session_dir: Path | str, language: str) -> Path:
    return Path(session_dir) / "artefacts" / QUESTIONS_BLOCK / GUIDE_FILE.format(language=language)


def guide_of(session_dir: Path | str, language: str) -> Guide | None:
    try:
        text = guide_path(session_dir, language).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return parse_guide(text)
```

Extend the module docstring's last sentence: "… questions or interviews. `guide_of` reads the interview guide file the interview-questions block writes. Nothing here writes to the board."

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_progress_readers.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/progress.py surfaces/inscribe_production/tests/test_progress_readers.py
git commit -s -m "feat(inscribe-production): read the interview guide, the term details and the questions by term" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 4: Fixture: term details, questions by term, the guide file

**Files:**
- Modify: `surfaces/inscribe_production/fixture.py`
- Modify: `surfaces/inscribe_production/fixtures/progress.toml`
- Test: `surfaces/inscribe_production/tests/test_fixture.py`

**Interfaces:**
- Consumes: `progress.guide_path`, `progress.QUESTIONS_BLOCK`, `progress.Guide`, `progress.guide_of`, `progress.term_details_of` (Task 3).
- Produces:

```python
OTHER_HEADING = "Other"
GUIDE_HEADINGS = ("How you start:", "Your questions:", "How you close:")
def terms_payload(terms: Sequence[str], details: Sequence[Mapping] = ()) -> dict
def questions_payload(questions: Sequence[str], terms: Sequence[str] | None = None) -> dict
def guide_markdown(questions: Sequence[str], opening: str = "", closing: str = "") -> str
# seed(group, phase_id, data): also writes progress.guide_path(session_dir, language)
# from the questions phase on, removes it before
```

New fixture keys per group: `question_terms` (one term per question, parallel to `questions`), `guide_opening`, `guide_closing`; `term_details` (group-a only).

- [ ] **Step 1: Write the failing tests**

Append to `surfaces/inscribe_production/tests/test_fixture.py`:

```python
# surfaces/inscribe_production/tests/test_fixture.py (appended)
import tomllib  # noqa: E402

from blocks.interview_questions.long import build_guide  # noqa: E402
from blocks.interview_questions.selection import build_choice_groups  # noqa: E402

REPO = Path(__file__).resolve().parents[3]


def _block_view(questions):
    groups = build_choice_groups(questions)
    items = {q["id"]: {"text": q["text"], "state": "accepted"} for q in questions}
    return build_view("questions", {
        "title": "Questions",
        "groups": [{"heading": g["heading"], "items": [i["id"] for i in g["items"]]} for g in groups],
        "items": items, "allow_edit": True, "done_label": "Done"})


def test_questions_payload_by_term_is_the_block_grouping():
    data = fixture.load()["group-a"]
    qs, terms = data["questions"], data["question_terms"]
    questions = [{"id": f"q{n}", "term": t, "text": q} for n, (q, t) in enumerate(zip(qs, terms), 1)]
    assert fixture.questions_payload(qs, terms) == _block_view(questions)


def test_a_question_without_a_term_goes_under_the_block_heading():
    questions = [{"id": "q1", "term": "harbour", "text": "x?"}, {"id": "q2", "term": None, "text": "y?"}]
    assert fixture.questions_payload(["x?", "y?"], ["harbour", ""]) == _block_view(questions)


def test_guide_markdown_is_the_block_guide():
    data = fixture.load()["group-a"]
    qs, opening, closing = data["questions"], data["guide_opening"], data["guide_closing"]
    for o, c in ((opening, closing), ("", closing), (opening, "")):
        assert fixture.guide_markdown(qs, o, c) == build_guide([{"text": q} for q in qs], o, c)


def test_the_questions_block_is_the_template_block_of_the_questions_phase():
    template = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
    production = [b["id"] for b in template["blocks"] if b.get("format") == "production"]
    questions = next(p for p in template["phases"] if p["format"] == "production" and p["id"] == "questions")
    assert progress.QUESTIONS_BLOCK in production
    assert progress.QUESTIONS_BLOCK in questions["blocks"]


def test_seed_writes_the_guide_from_the_questions_phase_on(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    session = group.runtime.cfg.session_dir
    fixture.seed(group, "terms", data)
    assert not progress.guide_path(session, "en").exists()
    fixture.seed(group, "questions", data)
    assert progress.guide_of(session, "en") == progress.Guide(
        data["guide_opening"], tuple(data["questions"]), data["guide_closing"])
    fixture.seed(group, "terms", data)
    assert not progress.guide_path(session, "en").exists()


def test_seed_puts_the_term_details_on_the_board(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    data = fixture.load()["group-a"]
    fixture.seed(group, "terms", data)
    expected = [{"term": d["term"], "reason": d["reason"], "double_meaning": d["double_meaning"]}
                for d in data["term_details"] if d["reason"] or d["double_meaning"]]
    assert expected and progress.term_details_of(group.runtime.intents.current()) == expected
```

(`templates/inscribe/template.toml` declares its blocks as `[[blocks]]` tables with `id` and `format`.)

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_fixture.py`
Expected: FAIL: `KeyError: 'question_terms'`, `'guide_opening'`, `'term_details'`, and `TypeError` for `questions_payload(qs, terms)`. `test_the_questions_block_is_the_template_block_of_the_questions_phase` passes already.

- [ ] **Step 3: Add the example data**

In `surfaces/inscribe_production/fixtures/progress.toml`, inside the `["group-a"]` table (after its `questions = …` line, before `[["group-a".interviews]]`):

```toml
# surfaces/inscribe_production/fixtures/progress.toml (["group-a"], added keys)
question_terms = ["night shift", "handover", "waiting"]
guide_opening = "We say who we are and what the interview is for."
guide_closing = "We thank them and ask whether we may quote them."
term_details = [
  { term = "night shift", reason = "it came up in every story on the wall", double_meaning = "a shift at night and a shift in how you see things" },
  { term = "waiting", reason = "the longest part of every night", double_meaning = "" },
]
```

Inside the `["group-b"]` table (after its `questions = …` line):

```toml
# surfaces/inscribe_production/fixtures/progress.toml (["group-b"], added keys)
question_terms = ["early light", "bargaining"]
guide_opening = "We ask whether now is a good moment to talk."
guide_closing = "We leave a way to reach us for anything they want to add."
```

The `question_terms` order keeps the questions in their listed order after grouping, so `progress.questions_of` still returns `data["questions"]` (the existing `test_seed_puts_sections_up_to_the_phase_and_is_idempotent` relies on that).

- [ ] **Step 4: Implement**

In `surfaces/inscribe_production/fixture.py` add after `PIECE_INTENT = "piece:summary"`:

```python
# surfaces/inscribe_production/fixture.py (constants)
#: the interview-questions block's heading for questions without a term
OTHER_HEADING = "Other"
#: the headings of the interview-questions block's guide file (build_guide)
GUIDE_HEADINGS = ("How you start:", "Your questions:", "How you close:")
```

Replace `terms_payload` and `questions_payload`, and add `guide_markdown` after them:

```python
# surfaces/inscribe_production/fixture.py (payloads)
def terms_payload(terms: Sequence[str], details: Sequence[Mapping] = ()) -> dict:
    extra = {d["term"]: {k: d[k] for k in ("reason", "double_meaning") if d.get(k)}
             for d in details}
    return {"terms": [{"term": t, **extra.get(t, {})} for t in terms], "selectable": False}


def questions_payload(questions: Sequence[str], terms: Sequence[str] | None = None) -> dict:
    """Without `terms` one untitled group; with them, the interview-questions
    block's grouping: by term in order of first appearance, then the
    questions without a term under `OTHER_HEADING`."""
    rows = [{"id": f"q{n}", "text": q, "state": "accepted"} for n, q in enumerate(questions, 1)]
    if terms is None:
        groups = [{"heading": "", "rows": rows}]
    else:
        order: list[str] = []
        by_term: dict[str, list] = {}
        other: list = []
        for row, term in zip(rows, terms, strict=True):
            if term:
                if term not in by_term:
                    by_term[term] = []
                    order.append(term)
                by_term[term].append(row)
            else:
                other.append(row)
        groups = [{"heading": t, "rows": by_term[t]} for t in order]
        if other:
            groups.append({"heading": OTHER_HEADING, "rows": other})
    return {"list_id": QUESTIONS_LIST_ID, "title": "Questions", "groups": groups,
            "counter": {"open": 0, "accepted": len(rows), "rejected": 0, "edited": 0,
                        "total": len(rows)},
            "allow_edit": True, "done_label": "Done"}


def guide_markdown(questions: Sequence[str], opening: str = "", closing: str = "") -> str:
    """The guide file the interview-questions block writes (its build_guide)."""
    parts = []
    if opening:
        parts.append(f"## {GUIDE_HEADINGS[0]}\n{opening}")
    parts.append("\n".join([f"## {GUIDE_HEADINGS[1]}",
                            *(f"{n}. {q}" for n, q in enumerate(questions, 1))]))
    if closing:
        parts.append(f"## {GUIDE_HEADINGS[2]}\n{closing}")
    return "\n\n".join(parts)
```

In `seed`, change the two lambdas of the `terms` and `questions` sections:

```python
# surfaces/inscribe_production/fixture.py (seed, sections dict, two entries)
        "terms": (progress.TERMS_BOARD, "choice_list",
                  lambda: terms_payload(data["terms"], data.get("term_details", ()))),
        "questions": (progress.QUESTIONS, "choice_list",
                      lambda: questions_payload(data["questions"], data.get("question_terms"))),
```

At the end of `seed` (after the script-file block) append:

```python
# surfaces/inscribe_production/fixture.py (seed, appended)
    guide_file = progress.guide_path(group.runtime.cfg.session_dir, language)
    if _phase_index(group, SECTION_PHASE["questions"]) <= upto:
        guide_file.parent.mkdir(parents=True, exist_ok=True)
        guide_file.write_text(guide_markdown(data["questions"], data.get("guide_opening", ""),
                                             data.get("guide_closing", "")), encoding="utf-8")
    elif guide_file.exists():
        guide_file.unlink()
```

- [ ] **Step 5: Run the fixture and reader tests**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_fixture.py surfaces/inscribe_production/tests/test_progress_readers.py`
Expected: PASS.

- [ ] **Step 6: Run the surface suite (the fixture feeds many tests)**

Run: `python3 -m pytest -q surfaces/inscribe_production`
Expected: exit 0. If a monitor or dashboard test asserted the single untitled question group, it must still pass, because `questions_of` reads every group. If one fails, it is reading the group heading; report it instead of changing the monitor (#359 owns it).

- [ ] **Step 7: Commit**

```bash
git add surfaces/inscribe_production/fixture.py surfaces/inscribe_production/fixtures/progress.toml surfaces/inscribe_production/tests/test_fixture.py
git commit -s -m "test(inscribe-production): the fixture carries term details, questions by term and the guide file" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 5: The guide views and the interview guide page (item 3)

**Files:**
- Create: `surfaces/inscribe_production/guide.py`
- Modify: `surfaces/inscribe_production/app.py` (new route in the group router, module docstring)
- Modify: `surfaces/inscribe_production/look-dark.css` (append)
- Modify: `docs/architecture/blocks-inventory.md` (map `guide.py`)
- Test: `surfaces/inscribe_production/tests/test_guide.py` (create)

**Interfaces:**
- Consumes: `progress.Guide`, `progress.guide_of` (Task 3); `page.page_text`, `page._shell`, `page._tokens_css`, `page.static_text`, `page.look_dark_css`; text tables `guide`, `workbench` (Task 1); fixture guide (Task 4).
- Produces (`guide.py`):

```python
def chat_text(guide: Guide, language: str) -> str        # chat_head, then **heading** + body per part
def plain_text(guide: Guide, language: str) -> str       # headings + bodies, no markup
def workbench_block(guide: Guide, language: str) -> str  # <dl class="wb-guide">…<pre class="leitfaden">…</pre>…<a href="guide">…</a>…</dl>
def page_html(title: str, guide: Guide | None, language: str) -> str  # the whole page
```

- Produces (`app.py`): `GET /g/{token}/guide` → 200 HTML; unknown token → 404. Not in `ROUTES` (no static script calls it).

- [ ] **Step 1: Write the failing tests**

Create `surfaces/inscribe_production/tests/test_guide.py`:

```python
# surfaces/inscribe_production/tests/test_guide.py
# CoThinker — InScribe production surface: the interview guide (page and chat bubble)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_guide.py"""
from __future__ import annotations

import html
import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture, page

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
PHASES = [p for p in TEMPLATE["phases"] if p["format"] == "production"]
TOKEN = "tok-a"
e = html.escape


@pytest.fixture
def setup(make_host):
    host = make_host()
    group = host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host)), group, fixture.load()["group-a"]


def _phase(client, phase):
    assert client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase}).status_code == 200


def _goto(client, group, data, phase):
    _phase(client, phase)
    fixture.seed(group, phase, data)


def test_guide_page_shows_opening_questions_closing_and_back_link(setup):
    client, group, data = setup
    _goto(client, group, data, "questions")
    r = client.get(f"/g/{TOKEN}/guide")
    assert r.status_code == 200
    text = page.page_text("en")["guide"]
    body = r.text
    assert f"<title>{e(text['title'].format(title='group-a'))}</title>" in body
    assert "<h1>group-a</h1>" in body
    assert (f'<section class="guide-opening"><h2>{e(text["opening"])}</h2>'
            f'<p>{e(data["guide_opening"])}</p></section>') in body
    assert (f'<h2>{e(text["questions"])}</h2><ol class="guide-questions">'
            + "".join(f"<li>{e(q)}</li>" for q in data["questions"]) + "</ol>") in body
    assert (f'<section class="guide-closing"><h2>{e(text["closing"])}</h2>'
            f'<p>{e(data["guide_closing"])}</p></section>') in body
    assert f'<a class="guide-back" href="./">{e(text["back"])}</a>' in body
    assert e(text["empty"]) not in body


def test_guide_page_before_the_guide_says_so(setup):
    client, group, data = setup
    _goto(client, group, data, "terms")
    r = client.get(f"/g/{TOKEN}/guide")
    assert r.status_code == 200
    text = page.page_text("en")["guide"]
    assert f'<p class="guide-empty">{e(text["empty"])}</p>' in r.text
    assert "guide-questions" not in r.text
    assert f'<a class="guide-back" href="./">{e(text["back"])}</a>' in r.text


def test_guide_page_of_an_unknown_token_is_404(setup):
    client, _group, _data = setup
    assert client.get("/g/no-such-token/guide").status_code == 404


def test_guide_page_takes_its_look_from_the_page_tokens(setup):
    client, _group, _data = setup
    body = client.get(f"/g/{TOKEN}/guide").text
    assert page.look_dark_css() in body
    assert '<main class="guide">' in body
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_guide.py`
Expected: FAIL: the first, second and fourth tests get 404 / `assert … in body` (no route yet). `test_guide_page_of_an_unknown_token_is_404` passes already.

- [ ] **Step 3: Create `guide.py`**

```python
# surfaces/inscribe_production/guide.py
# CoThinker — InScribe production surface: the interview guide's views
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The interview guide (issue #358) as the group sees it: a chat bubble on
entering the interview phase, a block in the Workbench, and its own page
`/g/<token>/guide`. The guide itself is the file the interview-questions
block writes (`progress.guide_of`); the headings shown are the page's own
(`[<lang>.guide]` of page-text.toml), never the file's. No words live here."""
from __future__ import annotations

import html
from typing import Mapping

from . import page
from .progress import Guide

e = html.escape


def _parts(guide: Guide, text: Mapping[str, str], bold: bool) -> list[str]:
    def head(key: str) -> str:
        return f"**{text[key]}**" if bold else text[key]
    parts = []
    if guide.opening:
        parts.append(f"{head('opening')}\n{guide.opening}")
    parts.append("\n".join([head("questions"),
                            *(f"{n}. {q}" for n, q in enumerate(guide.questions, 1))]))
    if guide.closing:
        parts.append(f"{head('closing')}\n{guide.closing}")
    return parts


def chat_text(guide: Guide, language: str) -> str:
    text = page.page_text(language)["guide"]
    return "\n\n".join([text["chat_head"], *_parts(guide, text, bold=True)])


def plain_text(guide: Guide, language: str) -> str:
    return "\n\n".join(_parts(guide, page.page_text(language)["guide"], bold=False))


def workbench_block(guide: Guide, language: str) -> str:
    """The Workbench's guide entry. The byte-pinned interview effect fills its
    in-recording guide panel from the first `pre.leitfaden` of the page;
    `href="guide"` resolves against /g/<token>/ to the guide page."""
    text = page.page_text(language)["workbench"]
    return (f'<dl class="wb-guide"><dt>{e(text["guide_label"])}</dt>'
            f'<dd><pre class="leitfaden">{e(plain_text(guide, language))}</pre>'
            f'<p class="zeit"><a href="guide">{e(text["guide_link"])}</a></p></dd></dl>')


def page_html(title: str, guide: Guide | None, language: str) -> str:
    text = page.page_text(language)["guide"]
    if guide is None:
        content = f'<p class="guide-empty">{e(text["empty"])}</p>'
    else:
        content = ""
        if guide.opening:
            content += (f'<section class="guide-opening"><h2>{e(text["opening"])}</h2>'
                        f'<p>{e(guide.opening)}</p></section>')
        content += (f'<h2>{e(text["questions"])}</h2><ol class="guide-questions">'
                    + "".join(f"<li>{e(q)}</li>" for q in guide.questions) + "</ol>")
        if guide.closing:
            content += (f'<section class="guide-closing"><h2>{e(text["closing"])}</h2>'
                        f'<p>{e(guide.closing)}</p></section>')
    body = (f'<main class="guide"><h1>{e(title)}</h1>{content}'
            f'<p><a class="guide-back" href="./">{e(text["back"])}</a></p></main>')
    css = page._tokens_css() + page.static_text("look-b-base.css") + page.look_dark_css()
    return page._shell(text["title"].format(title=title), css, body, "", language)
```

- [ ] **Step 4: Add the route**

In `surfaces/inscribe_production/app.py`:

Change the import line `from . import limits, page, progress, workbench` to:

```python
# surfaces/inscribe_production/app.py (import)
from . import guide as guide_views
from . import limits, page, progress, workbench
```

After the `chat_page` route (`@group_pages.get("/chat", …)`) add:

```python
# surfaces/inscribe_production/app.py (route, after chat_page)
    @group_pages.get("/guide", response_class=HTMLResponse)
    def guide_page(group: Group = Depends(group_of)):
        """The interview guide, large and printable (issue #358). No static
        script calls it, so it sits outside ROUTES and has no second path."""
        guide = progress.guide_of(group.runtime.cfg.session_dir, group.language)
        return html_response(guide_views.page_html(group.group_id, guide, group.language))
```

In the module docstring, after the sentence about `chat/interview`, add: "`GET /g/{token}/guide` is the interview guide page; it reads the guide file the interview-questions block writes."

- [ ] **Step 5: Add the look (tokens only)**

Append to `surfaces/inscribe_production/look-dark.css`:

```css
/* surfaces/inscribe_production/look-dark.css (appended) */
/* The interview guide page (/g/<token>/guide) and the guide in the
 * Workbench: page tokens only. */
.guide { padding: 1rem; color: var(--text); font-family: var(--schrift-lesen); }
.guide h1 { margin: 0 0 1rem; }
.guide h2 { margin: 1rem 0 .25rem; }
.guide-questions { padding-left: 1.25rem; }
.guide-empty { color: var(--text-leise); }
.guide-back { color: var(--signal); }
.wb-guide pre.leitfaden { white-space: pre-wrap; font-family: var(--schrift-lesen); margin: 0; }
.wb-guide a, .tb-wege a { color: var(--signal); }
.wb-begriffe dd, .wb-guide dd { margin: 0 0 .25rem 1rem; }
.wb-begriffe .zeit, .wb-guide .zeit, .tb-print { color: var(--text-leise); }
```

(`.wb-begriffe` and `.tb-*` are used by Tasks 7 and 8; the rules are added here once.)

- [ ] **Step 6: Map the new file in the architecture inventory**

In `docs/architecture/blocks-inventory.md`, after the line `surfaces/inscribe_production/fixture.py …surface:inscribe-production`, insert (same column layout as the neighbouring lines):

```text
surfaces/inscribe_production/guide.py                                            surface:inscribe-production
```

- [ ] **Step 7: Run the tests**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_guide.py tests/test_architecture_inventory.py`
Expected: PASS.

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_inscribe_production_surface.py surfaces/design/tests/test_no_hardcoded_colors.py tests/test_import_boundaries.py`
Expected: PASS (no colour literal, `static/` unchanged, no `blocks.*` import).

- [ ] **Step 8: Commit**

```bash
git add surfaces/inscribe_production/guide.py surfaces/inscribe_production/app.py surfaces/inscribe_production/look-dark.css docs/architecture/blocks-inventory.md surfaces/inscribe_production/tests/test_guide.py
git commit -s -m "feat(inscribe-production): the interview guide page /g/<token>/guide" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 6: The guide bubble on entering the interview phase (item 1c)

**Files:**
- Modify: `surfaces/inscribe_production/group_view.py`
- Test: `surfaces/inscribe_production/tests/test_guide.py` (append)

**Interfaces:**
- Consumes: `progress.RECORDING_BLOCK`, `progress.guide_of` (Task 3), `guide.chat_text` (Task 5).
- Produces: `GroupView._offer_guide() -> None`, called by `sync()` right after `_introduce_phase()`. One bot bubble per view, while the current phase lists `progress.RECORDING_BLOCK`, as soon as a guide exists (R4).

- [ ] **Step 1: Write the failing tests**

Append to `surfaces/inscribe_production/tests/test_guide.py`:

```python
# surfaces/inscribe_production/tests/test_guide.py (appended)
def _bot_texts(client):
    state = client.get(f"/g/{TOKEN}/chat/state").json()
    return [m["text"] for m in state["nachrichten"] if m["von"] == "bot"]


def _recording_phase():
    return next(p for p in PHASES if "interview-round" in p["blocks"])


def test_entering_the_interview_phase_posts_the_guide_once(setup):
    client, group, data = setup
    _goto(client, group, data, "questions")             # the guide file exists from here on
    head = page.page_text("en")["guide"]["chat_head"]
    assert not any(t.startswith(head) for t in _bot_texts(client))
    recording = _recording_phase()
    _phase(client, recording["id"])
    texts = _bot_texts(client)
    assert recording["goal"]["en"] in texts[-2]          # the intro, then the guide
    assert texts[-1].startswith(head)
    for part in (data["guide_opening"], *data["questions"], data["guide_closing"]):
        assert part in texts[-1]
    _phase(client, "frame")
    _phase(client, recording["id"])
    assert sum(t.startswith(head) for t in _bot_texts(client)) == 1


def test_without_a_guide_the_interview_phase_posts_none(setup):
    client, _group, _data = setup
    _phase(client, _recording_phase()["id"])
    head = page.page_text("en")["guide"]["chat_head"]
    assert not any(t.startswith(head) for t in _bot_texts(client))


def test_a_guide_written_just_after_the_phase_move_still_follows_the_intro(setup):
    client, group, data = setup
    recording = _recording_phase()
    _phase(client, recording["id"])
    fixture.seed(group, recording["id"], data)           # as the design gate does
    texts = _bot_texts(client)
    assert recording["goal"]["en"] in texts[-2]
    assert texts[-1].startswith(page.page_text("en")["guide"]["chat_head"])
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_guide.py`
Expected: FAIL: `test_entering_the_interview_phase_posts_the_guide_once` and `test_a_guide_written_just_after_the_phase_move_still_follows_the_intro` (`assert texts[-1].startswith(head)`).

- [ ] **Step 3: Implement**

In `surfaces/inscribe_production/group_view.py`:

Imports (after `import threading`):

```python
# surfaces/inscribe_production/group_view.py (imports)
from pathlib import Path
```

and after `from .extensions import ExtensionSet`:

```python
# surfaces/inscribe_production/group_view.py (imports)
from . import progress
from .guide import chat_text as guide_chat_text
```

In `__init__`, after `self._introduced: str | None = None` add:

```python
# surfaces/inscribe_production/group_view.py (__init__)
        self._guide_posted = False
```

After `_introduce_phase` add:

```python
# surfaces/inscribe_production/group_view.py (new method)
    def _offer_guide(self) -> None:
        """One interview-guide bubble per group, in the recording phase, as
        soon as the interview-questions block's guide exists: normally right
        after that phase's intro (issue #358, as in the original build)."""
        if self._guide_posted or self._introduced is None:
            return
        cfg = self._runtime.cfg
        spec = next((p for p in cfg.template.phases if p.id == self._introduced), None)
        if spec is None or progress.RECORDING_BLOCK not in spec.blocks:
            return
        guide = progress.guide_of(Path(cfg.session_dir), cfg.language)
        if guide is None:
            return
        self._guide_posted = True
        self._append(BOT, guide_chat_text(guide, cfg.language), [])
```

In `sync`, after `self._introduce_phase()` add `self._offer_guide()`:

```python
# surfaces/inscribe_production/group_view.py (sync, first lines)
    def sync(self) -> None:
        with self._lock:
            self._introduce_phase()
            self._offer_guide()
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_guide.py surfaces/inscribe_production/tests/test_phase_intro.py surfaces/inscribe_production/tests/test_interview_flow.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/group_view.py surfaces/inscribe_production/tests/test_guide.py
git commit -s -m "feat(inscribe-production): the interview phase opens with the group's interview guide in the chat" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 7: Workbench: term details (phase 1) and the guide (phase 2) (item 2)

**Files:**
- Modify: `surfaces/inscribe_production/workbench.py` (`_terms`, `workbench_html`, imports, docstring)
- Modify: `surfaces/inscribe_production/app.py` (`workbench_body`)
- Test: `surfaces/inscribe_production/tests/test_tabs_workbench.py` (append)

**Interfaces:**
- Consumes: `progress.term_details_of`, `progress.guide_of`, `progress.Guide` (Task 3); `guide.workbench_block`, `guide.plain_text` (Task 5).
- Produces: `workbench_html(group_id, phases, current, language, intents, exists, guide: progress.Guide | None = None) -> str`. The phase-1 block gains `<dl class="wb-begriffe"><dt>term</dt><dd>reason</dd><dd class="zeit">double meaning</dd>…</dl>` (no labels, only terms with a detail). The phase-2 block gains `guide.workbench_block(...)` whenever `guide` is not `None`.

- [ ] **Step 1: Write the failing tests**

Append to `surfaces/inscribe_production/tests/test_tabs_workbench.py`:

```python
# surfaces/inscribe_production/tests/test_tabs_workbench.py (appended)
import html  # noqa: E402
from pathlib import Path  # noqa: E402

from surfaces.inscribe_production import guide as guide_views  # noqa: E402
from surfaces.inscribe_production import page, progress  # noqa: E402


def test_workbench_phase_one_shows_term_details(setup):
    client, group, data = setup
    _goto(client, group, data, "terms")
    body = client.get(f"/g/{TOKEN}/parts/stand").text
    assert '<dl class="wb-begriffe">' in body
    for d in data["term_details"]:
        assert f"<dt>{html.escape(d['term'])}</dt>" in body
        if d["reason"]:
            assert f"<dd>{html.escape(d['reason'])}</dd>" in body
        if d["double_meaning"]:
            assert f'<dd class="zeit">{html.escape(d["double_meaning"])}</dd>' in body


def test_workbench_phase_two_links_the_guide(setup):
    client, group, data = setup
    _goto(client, group, data, "questions")
    body = client.get(f"/g/{TOKEN}/parts/stand").text
    text = page.page_text("en")["workbench"]
    guide = progress.guide_of(Path(group.runtime.cfg.session_dir), "en")
    assert guide is not None
    assert f'<dl class="wb-guide"><dt>{html.escape(text["guide_label"])}</dt>' in body
    assert f'<pre class="leitfaden">{html.escape(guide_views.plain_text(guide, "en"))}</pre>' in body
    assert f'<a href="guide">{html.escape(text["guide_link"])}</a>' in body
    phase_two = body.split('data-phase="2"', 1)[1].split('data-phase="3"', 1)[0]
    assert 'class="wb-guide"' in phase_two


def test_workbench_before_the_guide_has_no_guide_block(setup):
    client, group, data = setup
    _goto(client, group, data, "terms")
    assert 'class="wb-guide"' not in client.get(f"/g/{TOKEN}/parts/stand").text
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_tabs_workbench.py`
Expected: FAIL: `test_workbench_phase_one_shows_term_details` (`'<dl class="wb-begriffe">' in body`) and `test_workbench_phase_two_links_the_guide` (`'<dl class="wb-guide">…' in body`).

- [ ] **Step 3: Implement**

In `surfaces/inscribe_production/workbench.py` change `from . import page, progress` to:

```python
# surfaces/inscribe_production/workbench.py (imports)
from . import guide as guide_views
from . import page, progress
```

Replace `_terms`:

```python
# surfaces/inscribe_production/workbench.py (_terms)
def _terms(intents, exists, text) -> str:
    terms = progress.terms_of(intents)
    line = f'<p class="wb-terms">{e(", ".join(terms))}</p>' if terms else ""
    details = "".join(
        f'<dt>{e(d["term"])}</dt>'
        + (f'<dd>{e(d["reason"])}</dd>' if d["reason"] else "")
        + (f'<dd class="zeit">{e(d["double_meaning"])}</dd>' if d["double_meaning"] else "")
        for d in progress.term_details_of(intents))
    return line + (f'<dl class="wb-begriffe">{details}</dl>' if details else "")
```

Replace `workbench_html`:

```python
# surfaces/inscribe_production/workbench.py (workbench_html)
def workbench_html(group_id: str, phases: Sequence[PhaseSpec], current: str, language: str,
                   intents: Sequence[ViewIntent], exists: Callable[[str], bool],
                   guide: progress.Guide | None = None) -> str:
    """`guide` (the interview-questions block's guide, `progress.guide_of`)
    joins the questions block whenever it exists."""
    text = page.page_text(language)["workbench"]
    now = [p.id for p in phases].index(current)
    blocks = []
    for index, phase in enumerate(phases):
        section = SECTIONS.get(phase.id)
        render = _RENDER.get(section)
        body = render(intents, exists, text) if render else ""
        if section == "questions" and guide is not None:
            body += guide_views.workbench_block(guide, language)
        body = body or f'<p class="wb-empty">{e(text["empty"])}</p>'
        done = '<span class="wb-done">✓</span>' if index < now else ""
        blocks.append(
            f'<details class="wb-phase" data-phase="{index + 1}"{" open" if index == now else ""}>'
            f'<summary>{index + 1} · {e(page._title(phase.titles, language))}{done}</summary>'
            f'{body}</details>')
    return (f'<div class="wb"><h2 class="wb-title">{e(group_id)}</h2>'
            f'<p class="wb-hint">{e(text["hint"])}</p>{"".join(blocks)}</div>')
```

Extend the module docstring: "… only the current one open. Phase 1 adds the terms' reasons and double meanings, phase 2 the interview guide with its link to the guide page (issue #358)."

In `surfaces/inscribe_production/app.py` replace `workbench_body`:

```python
# surfaces/inscribe_production/app.py (workbench_body)
    def workbench_body(group: Group, view: GroupView) -> str:
        view.sync()
        runtime = group.runtime
        artefact_dir = Path(runtime.cfg.session_dir) / "artefacts"
        return workbench.workbench_html(
            group.group_id, runtime.cfg.template.phases, runtime.phases.current().id,
            group.language, view.visible_intents(), lambda n: (artefact_dir / n).is_file(),
            guide=progress.guide_of(runtime.cfg.session_dir, group.language))
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_tabs_workbench.py`
Expected: PASS (including the existing `test_workbench_empty_blocks_say_so`: at the terms phase no guide exists, so six empty blocks remain).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/workbench.py surfaces/inscribe_production/app.py surfaces/inscribe_production/tests/test_tabs_workbench.py
git commit -s -m "feat(inscribe-production): the Workbench shows the term details and the interview guide with its printable link" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 8: Script tab: "Where we are" link and print hint (item 4)

**Files:**
- Modify: `surfaces/inscribe_production/workbench.py` (`script_html`)
- Test: `surfaces/inscribe_production/tests/test_script_tab.py` (append)

**Interfaces:**
- Consumes: text `script.where_we_are`, `script.print_hint` (Task 1).
- Produces: `script_html` (unchanged signature) writes `<p class="tb-wege"><a href="#stand">…</a></p>` right after the heading and `<p class="tb-print">…</p>` at the end, in every phase, both inside the stamped `div.tb`.

- [ ] **Step 1: Write the failing test**

Append to `surfaces/inscribe_production/tests/test_script_tab.py`:

```python
# surfaces/inscribe_production/tests/test_script_tab.py (appended)
import html  # noqa: E402

from surfaces.inscribe_production import page  # noqa: E402


@pytest.mark.parametrize("phase", PHASES)
def test_script_tab_links_where_we_are_and_hints_printing(setup, phase):
    client, group, data = setup
    body = _at(client, group, data, phase)
    text = page.page_text("en")["script"]
    link = f'<p class="tb-wege"><a href="#stand">{html.escape(text["where_we_are"])}</a></p>'
    hint = f'<p class="tb-print">{html.escape(text["print_hint"])}</p>'
    assert link in body and hint in body
    assert body.index('class="tb-title"') < body.index(link) < body.index(hint)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_script_tab.py`
Expected: FAIL: seven `test_script_tab_links_where_we_are_and_hints_printing[...]` cases (`assert link in body`).

- [ ] **Step 3: Implement**

In `surfaces/inscribe_production/workbench.py`, in `script_html`, replace the line that sets `content = f'<h2 class="tb-title">…'` and add the print hint before the stamp:

```python
# surfaces/inscribe_production/workbench.py (script_html, two changes)
    content = (f'<h2 class="tb-title">{e(text["heading"].format(title=group_id))}</h2>'
               # "#stand" opens the Workbench through the page's hash routing
               f'<p class="tb-wege"><a href="#stand">{e(text["where_we_are"])}</a></p>')
    # … unchanged: the empty text or the script, downloads and scenes …
    content += f'<p class="tb-print">{e(text["print_hint"])}</p>'
    stamp = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
```

(The `content += …tb-print…` line goes directly before the existing `stamp = …` line, after the `if chosen is None: … else: …` block.)

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_script_tab.py`
Expected: PASS (the stamp tests too: link and hint sit inside the stamped content).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/workbench.py surfaces/inscribe_production/tests/test_script_tab.py
git commit -s -m "feat(inscribe-production): the Script tab links back to the Workbench and says how to print" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 9: CoThinker: the questions overview per term (item 5, phase 2)

**Files:**
- Modify: `surfaces/inscribe_production/page.py` (new `questions_overview_html`; `cothinker_panel` gains `overview`)
- Modify: `surfaces/inscribe_production/app.py` (`cothinker_html`)
- Test: `surfaces/inscribe_production/tests/test_cothinker_overview.py` (create)

**Interfaces:**
- Consumes: `progress.questions_by_term`, `progress.QUESTIONS_BLOCK` (Task 3); text `cothinker.questions_heading`, `questions_empty`, `questions_open` (Task 1).
- Produces:

```python
def questions_overview_html(entries: Sequence[tuple[str, Sequence[str]]],
                            cothinker: Mapping[str, str]) -> str
def cothinker_panel(cards, lists, statuses, artefacts, extension_fragments, extension_assets,
                    cothinker, states, overview: str = "") -> str   # precedence: lists > overview > cards/empty
```

Markup (the original's, so the byte-pinned `look-b-cothinker.css` styles it):

```html
<div id="buehne-panel" data-ansicht="fragen"><h2 class="fragen-kopf">Your questions</h2><ol class="fragenuebersicht">
<li data-begriff="night shift"><span class="begriff">night shift</span><ul class="fragen"><li>…</li></ul></li>
<li data-begriff="harbour" data-offen="1"><span class="begriff">harbour</span><p class="fragen-offen">no question yet</p></li>
</ol></div>
```

(no newlines between the elements in the real output). No entries: `<div id="buehne-panel" data-ansicht="fragen"><p class="buehne-leer">…questions_empty…</p></div>`. A group headed `""` gets no `span.begriff` and no `data-begriff`.

- [ ] **Step 1: Write the failing tests**

Create `surfaces/inscribe_production/tests/test_cothinker_overview.py`:

```python
# surfaces/inscribe_production/tests/test_cothinker_overview.py
# CoThinker — InScribe production surface: the CoThinker questions overview
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_cothinker_overview.py"""
from __future__ import annotations

import html

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture, page

TOKEN = "tok-a"
e = html.escape
OVERVIEW = '<div id="buehne-panel" data-ansicht="fragen">'


@pytest.fixture
def setup(make_host):
    host = make_host()
    group = host.start_group("group-a", TOKEN, language="en")
    return TestClient(app_module.create_app(host)), group, fixture.load()["group-a"]


def _phase(client, phase):
    assert client.post(f"/g/{TOKEN}/chat/phase", json={"confirmed": True, "phase": phase}).status_code == 200


def _cothinker(client):
    r = client.get(f"/g/{TOKEN}/parts/buehne")
    assert r.status_code == 200
    return r.text


def test_questions_phase_shows_questions_per_term(setup):
    client, group, data = setup
    _phase(client, "questions")
    fixture.seed(group, "questions", data)
    body = _cothinker(client)
    text = page.page_text("en")["cothinker"]
    assert OVERVIEW in body
    assert f'<h2 class="fragen-kopf">{e(text["questions_heading"])}</h2>' in body
    for term in data["terms"]:
        asked = [q for q, t in zip(data["questions"], data["question_terms"]) if t == term]
        if asked:
            assert (f'<li data-begriff="{e(term)}"><span class="begriff">{e(term)}</span>'
                    '<ul class="fragen">' + "".join(f"<li>{e(q)}</li>" for q in asked)
                    + "</ul></li>") in body
        else:
            assert (f'<li data-begriff="{e(term)}" data-offen="1"><span class="begriff">{e(term)}</span>'
                    f'<p class="fragen-offen">{e(text["questions_open"])}</p></li>') in body
    positions = [body.index(f'data-begriff="{e(t)}"') for t in data["terms"]]
    assert positions == sorted(positions)


def test_questions_phase_without_terms_or_questions_says_so(setup):
    client, _group, _data = setup
    _phase(client, "questions")
    text = page.page_text("en")["cothinker"]
    assert (f'{OVERVIEW}<p class="buehne-leer">{e(text["questions_empty"])}</p></div>'
            in _cothinker(client))


@pytest.mark.parametrize("phase", ["terms", "frame"])
def test_other_phases_show_no_overview(setup, phase):
    client, group, data = setup
    _phase(client, phase)
    fixture.seed(group, phase, data)
    assert 'data-ansicht="fragen"' not in _cothinker(client)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_cothinker_overview.py`
Expected: FAIL: `test_questions_phase_shows_questions_per_term` and `test_questions_phase_without_terms_or_questions_says_so` (`assert OVERVIEW in body`). The two `test_other_phases_show_no_overview` cases pass already.

- [ ] **Step 3: Implement in `page.py`**

Insert before `def cothinker_panel(`:

```python
# surfaces/inscribe_production/page.py (new function before cothinker_panel)
def questions_overview_html(entries: Sequence[tuple[str, Sequence[str]]],
                            cothinker: Mapping[str, str]) -> str:
    """The questions-phase CoThinker view (issue #358): per term its
    questions, or that it has none yet; the original's markup, so the
    byte-pinned look-b-cothinker.css styles it."""
    e = html.escape
    if not entries:
        return ('<div id="buehne-panel" data-ansicht="fragen">'
                f'<p class="buehne-leer">{e(cothinker["questions_empty"])}</p></div>')
    items = []
    for term, questions in entries:
        attrs = f' data-begriff="{e(term, quote=True)}"' if term else ""
        head = f'<span class="begriff">{e(term)}</span>' if term else ""
        if questions:
            inner = '<ul class="fragen">' + "".join(f"<li>{e(q)}</li>" for q in questions) + "</ul>"
        else:
            attrs += ' data-offen="1"'
            inner = f'<p class="fragen-offen">{e(cothinker["questions_open"])}</p>'
        items.append(f"<li{attrs}>{head}{inner}</li>")
    return ('<div id="buehne-panel" data-ansicht="fragen">'
            f'<h2 class="fragen-kopf">{e(cothinker["questions_heading"])}</h2>'
            f'<ol class="fragenuebersicht">{"".join(items)}</ol></div>')
```

Change `cothinker_panel`'s signature and its first branch:

```python
# surfaces/inscribe_production/page.py (cothinker_panel, signature, docstring, first branch)
def cothinker_panel(cards: Sequence[ViewIntent], lists: Sequence[ViewIntent],
                    statuses: Sequence[ViewIntent], artefacts: Sequence[str],
                    extension_fragments: Sequence[str], extension_assets: str,
                    cothinker: Mapping[str, str], states: Mapping[str, str],
                    overview: str = "") -> str:
    """The co-thinker board: status line, then a selection list if there is
    one, else the phase's `overview` (the questions overview) if given, else
    the newest card with history navigation; downloads and extension
    fragments (plus their `<link>`/`<script>` assets) below."""
    e = html.escape
    status_html = "".join(status_line_html(s, states) for s in statuses)
    if lists:
        body = selection_list_html(lists[0], cothinker)
    elif overview:
        body = overview
    else:
        # … the existing card / empty-text code, unchanged …
```

- [ ] **Step 4: Implement in `app.py`**

In `cothinker_html`, replace the final `return page.cothinker_panel(…)` with:

```python
# surfaces/inscribe_production/app.py (cothinker_html, end)
        runtime = group.runtime
        current = next(p for p in runtime.cfg.template.phases if p.id == runtime.phases.current().id)
        overview = (page.questions_overview_html(progress.questions_by_term(view.visible_intents()),
                                                 text["cothinker"])
                    if progress.QUESTIONS_BLOCK in current.blocks else "")
        return page.cothinker_panel(cards, lists, statuses, files, fragments, asset_tags,
                                    text["cothinker"], text["cothinker_state"], overview=overview)
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_cothinker_overview.py surfaces/inscribe_production/tests/test_inscribe_production_surface.py`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add surfaces/inscribe_production/page.py surfaces/inscribe_production/app.py surfaces/inscribe_production/tests/test_cothinker_overview.py
git commit -s -m "feat(inscribe-production): the CoThinker tab of the questions phase shows the questions per term" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 10: Design gate: production listen offer, the countdown, the term board (items 1d, 6a, 5)

**Files:**
- Modify: `surfaces/inscribe_production/design_gate.py` (the #357 version: module docstring, `Gate.__init__`, `Gate.__enter__`, new `Gate._offer`, `Gate.render`)
- Test: `surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py` (create)
- Test: `surfaces/inscribe_production/tests/test_listening_states_chromium.py` (append)
- Test: `surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py` (create)
- Conditional fix: `templates/inscribe/extensions/term-board/term-board.js` (only if Step 9 fails; not byte-pinned)

**Interfaces:**
- Consumes: `listen_offer.everywhere`, `listen_offer.previous_application`, `ListenOffer`.
- Produces: `Gate._offer(self, phase_number: int) -> ListenOffer`: `everywhere` while a `-listening` / `-paused` state is rendered, `previous_application` otherwise. `Gate.render` sets `self._listening` before it moves the phase, and for a `#diskussion` listening state returns only once `#kalibrierung` is visible and `#kalibrierung-text` is non-empty. `states.toml` is unchanged (no state added or dropped).

- [ ] **Step 1: Write the failing test for 1d**

Create `surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py`:

```python
# surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py
# CoThinker — the design gate renders chat states with the production listen offer (issue #358).
#
# The gate used to offer listening in every state, so a chat state of a phase
# without listening showed "Start listening" and hid the mic. Only the
# -listening and -paused states need the offer. Skips when playwright is absent.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py
from __future__ import annotations

import sys
import tempfile
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

pytest.importorskip("playwright.sync_api")

from surfaces.inscribe_production import design_gate  # noqa: E402

STATES = tomllib.loads((REPO / "surfaces" / "inscribe_production" / "states.toml")
                       .read_text(encoding="utf-8"))
VIEWPORTS = sorted(STATES["viewports"])


@pytest.fixture(scope="module")
def gate():
    with tempfile.TemporaryDirectory() as directory, design_gate.Gate(directory) as gate:
        yield gate


def _after_a_poll(page) -> None:
    """The page decides which buttons to show from its chat-state poll."""
    page.wait_for_event("response", predicate=lambda r: "chat/zustand" in r.url,
                        timeout=design_gate.SETTLE_MS)
    page.wait_for_timeout(200)


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_chat_state_of_the_script_phase_shows_the_mic(chromium, gate, viewport):
    page = gate.render(chromium, "group-script-chat", viewport)
    try:
        _after_a_poll(page)
        assert page.locator("#ptt").is_visible()
        assert page.locator("#diskussion").is_hidden()
    finally:
        page.context.close()


def test_listening_state_of_the_script_phase_still_listens(chromium, gate):
    page = gate.render(chromium, "group-script-listening", "laptop")
    try:
        assert page.locator('#diskussion[data-laeuft="1"]').is_visible()
    finally:
        page.context.close()
```

- [ ] **Step 2: Write the failing test for 6a**

Append to `surfaces/inscribe_production/tests/test_listening_states_chromium.py`:

```python
# surfaces/inscribe_production/tests/test_listening_states_chromium.py (appended)
from surfaces.inscribe_production import page as surface_page  # noqa: E402


# A4: the frame phase's brainstorm listening runs the same room check as the terms phase.
@pytest.mark.parametrize("viewport", VIEWPORTS)
@pytest.mark.parametrize("state", ["group-terms-listening", "group-frame-listening"])
def test_listening_state_shows_the_countdown(chromium, gate, state, viewport):
    countdown = surface_page.page_text("en")["js_chat"]["kal_stille"].split("{s}")[0]
    page = gate.render(chromium, state, viewport)
    try:
        # no waiting here: the countdown must be on screen when render returns
        assert page.locator("#kalibrierung").is_visible()
        assert page.locator("#kalibrierung-text").inner_text().startswith(countdown)
    finally:
        page.close()
```

- [ ] **Step 3: Write the test for the term board (item 5, phase 1)**

Create `surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py`:

```python
# surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py
# CoThinker — the terms phase's CoThinker tab shows the term board's rows (issue #358).
#
# The term-board extension animates new rows in from opacity 0; the state is
# only right when every fixture term is a row at full opacity. Skips when
# playwright is absent.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py
from __future__ import annotations

import sys
import tempfile
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

pytest.importorskip("playwright.sync_api")

from surfaces.inscribe_production import design_gate, fixture  # noqa: E402

STATES = tomllib.loads((REPO / "surfaces" / "inscribe_production" / "states.toml")
                       .read_text(encoding="utf-8"))
VIEWPORTS = sorted(STATES["viewports"])
ROWS = "#tab-buehne .term-board-list li"


@pytest.fixture(scope="module")
def gate():
    with tempfile.TemporaryDirectory() as directory, design_gate.Gate(directory) as gate:
        yield gate


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_term_board_shows_the_terms(chromium, gate, viewport):
    terms = fixture.load()["group-a"]["terms"]
    page = gate.render(chromium, "group-terms-cothinker", viewport)
    try:
        page.wait_for_function(
            "([sel, n]) => { const rows = [...document.querySelectorAll(sel)];"
            " return rows.length === n && rows.every(r => getComputedStyle(r).opacity === '1'); }",
            arg=[ROWS, len(terms)], timeout=5000)
        shown = [row.get_attribute("data-term") for row in page.locator(ROWS).all()]
        assert sorted(shown) == sorted(terms)
    finally:
        page.context.close()
```

- [ ] **Step 4: Run the new tests to verify the gate tests fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py surfaces/inscribe_production/tests/test_listening_states_chromium.py surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py`
Expected: FAIL: both `test_chat_state_of_the_script_phase_shows_the_mic[…]` (`#ptt` hidden, `#diskussion` visible) and the four `test_listening_state_shows_the_countdown[…]` (`#kalibrierung` not yet visible). `test_term_board_shows_the_terms` is expected to PASS already (design A3). If playwright or Chromium is absent, every test here is SKIPPED: install them (`python3 -m playwright install chromium`) before going on, because Task 12 needs them too.

- [ ] **Step 5: Implement the per-state listen offer**

In `surfaces/inscribe_production/design_gate.py`:

Replace the docstring's last paragraph sentence "Listening is offered in every phase (`listen_offer.everywhere`) so all seven listening states can be rendered." with:

```python
# surfaces/inscribe_production/design_gate.py (module docstring, last sentences)
posts and recognises nothing. Only while a `-listening` or `-paused` state is
rendered is listening offered in every phase (`listen_offer.everywhere`), so
all seven listening states can be rendered; every other state gets the
production offer (`listen_offer.previous_application`), so its footer shows
what a group sees (issue #358).
```

In `Gate.__init__`, after `self.data: dict = {}` add:

```python
# surfaces/inscribe_production/design_gate.py (Gate.__init__)
        self._listening = False
```

In `Gate.__enter__`, remove the line `from .listen_offer import everywhere` and change `listen_offer=everywhere,` in the `create_app(...)` call to `listen_offer=self._offer,`.

After `__exit__` add:

```python
# surfaces/inscribe_production/design_gate.py (new method after __exit__)
    def _offer(self, phase_number: int):
        """The listen offer of the state being rendered (see the module doc)."""
        from .listen_offer import everywhere, previous_application
        return everywhere(phase_number) if self._listening else previous_application(phase_number)
```

In `render`, directly after `family, phase, tab = parse_state(state)` add:

```python
# surfaces/inscribe_production/design_gate.py (render, after parse_state)
        self._listening = tab in ("listening", "paused")
```

- [ ] **Step 6: Implement the countdown wait**

In `render`, in the `elif tab in ("listening", "paused"):` branch, directly after the line `page.wait_for_selector(f'{target}[data-laeuft="1"]', timeout=SETTLE_MS)` add:

```python
# surfaces/inscribe_production/design_gate.py (render, listening branch)
            if target == "#diskussion":
                # The room check opens right after the tap (no device is
                # calibrated in a fresh context); show its countdown.
                page.wait_for_selector("#kalibrierung", state="visible", timeout=SETTLE_MS)
                page.wait_for_function(
                    "() => document.querySelector('#kalibrierung-text').textContent.trim() !== ''",
                    timeout=SETTLE_MS)
```

- [ ] **Step 7: Run the gate tests to verify they pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py surfaces/inscribe_production/tests/test_listening_states_chromium.py surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py`
Expected: PASS (the existing `test_listening_state_renders[…]` too: `#diskussion-aktionen` shows during the room check).

- [ ] **Step 8: Run the #357 gate tests (md5 per phase) and the gate unit tests**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_design_gate_tabs_chromium.py surfaces/inscribe_production/tests/test_design_gate.py surfaces/inscribe_production/tests/test_listen_offer.py`
Expected: PASS, including `test_no_two_tab_renders_of_a_phase_are_identical` for both viewports.

- [ ] **Step 9: Only if `test_term_board_shows_the_terms` failed in Step 4 or Step 7 (design A3 does not hold)**

Use superpowers:systematic-debugging. The failing test is already written. The likely place is `playFlip` in `templates/inscribe/extensions/term-board/term-board.js` (rows without a previous position get `opacity: 0` and are reset in the next animation frame; a panel hidden at that moment may never run the reset). Fix it there (the file is not byte-pinned). Do not touch `static/`. Re-run Step 7, and also run `python3 -m pytest -q surfaces/inscribe_production/tests/test_extensions_chromium.py`. Name the root cause in the commit body.

- [ ] **Step 10: Commit**

```bash
git add surfaces/inscribe_production/design_gate.py surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py surfaces/inscribe_production/tests/test_listening_states_chromium.py surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py
git commit -s -m "fix(inscribe-production): the design gate renders chat states with the production listen offer and listening states with the room-check countdown" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

(If Step 9 changed `term-board.js`, add it to the `git add` call.)

---

### Task 11: The foreign-phone interview state (item 6b)

**Files:**
- Test: `surfaces/inscribe_production/tests/test_foreign_phone_chromium.py` (create). No product code.

**Interfaces:**
- Consumes: `POST /g/{token}/chat/interview {"an": true}` (acts `start_interview` on the real interview-round block); `chat/state` `interviewmodus`; text `js_chat.interview_fremd`, `js_chat.interview_hier`.

- [ ] **Step 1: Write the test**

```python
# surfaces/inscribe_production/tests/test_foreign_phone_chromium.py
# CoThinker — InScribe production surface: a second phone sees the open interview
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""An interview started on another phone: this phone's page says it is not
recording and offers to record here (issue #358, the original's
`3__chat_interview__recording-on`).

python3 -m pytest -q surfaces/inscribe_production/tests/test_foreign_phone_chromium.py
"""
from __future__ import annotations

import json
import urllib.request

from surfaces.inscribe_production import page
# The pause test's server: a group on the real interview-round block with its
# own speech engine, so `chat/state` reports the interview another phone
# started. Only the fixture is imported (pytest finds it by name), no test.
from surfaces.inscribe_production.tests.test_interview_pause_chromium import group_server  # noqa: F401

WAIT = 15000


def _start_interview_elsewhere(group_server) -> None:
    request = urllib.request.Request(
        f"{group_server.group_url}chat/interview", data=json.dumps({"an": True}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=5) as answer:
        assert answer.status == 202


def test_a_second_phone_sees_the_open_interview(chromium, group_server):  # noqa: F811
    group_server.goto_phase("interviews")
    _start_interview_elsewhere(group_server)
    text = page.page_text("en")["js_chat"]
    context = chromium.new_context(permissions=["microphone"])
    browser_page = context.new_page()
    try:
        browser_page.goto(group_server.group_url)
        browser_page.wait_for_function(
            "t => document.querySelector('#interview').textContent.trim() === t",
            arg=text["interview_fremd"], timeout=WAIT)
        assert browser_page.locator("#interview").get_attribute("data-fremd") == "1"
        assert browser_page.locator("#interview-pause").inner_text().strip() == text["interview_hier"]
    finally:
        context.close()
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_foreign_phone_chromium.py`
Expected: PASS (the behaviour already exists, M§6b; this task adds the missing evidence).

- [ ] **Step 3: Prove the test can fail (mutant check, not committed)**

Temporarily change `interviewmodus=progress.is_recording(view_of(group).visible_intents()),` in `surfaces/inscribe_production/app.py` (`state` handler) to `interviewmodus=False,`.
Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_foreign_phone_chromium.py`
Expected: FAIL (timeout waiting for the `interview_fremd` text).
Restore the line: `git checkout -- surfaces/inscribe_production/app.py`. (Task 9's changes to `app.py` are committed already, so this only drops the mutant.)
Run: `git diff --stat`
Expected: no output for `app.py`.

- [ ] **Step 4: Commit**

```bash
git add surfaces/inscribe_production/tests/test_foreign_phone_chromium.py
git commit -s -m "test(inscribe-production): a second phone sees the interview another phone records" -m "Reason: issue #358 (InScribe Production group page: close the remaining gaps to the original build)"
```

---

### Task 12: Mutant check, full verification, renders, PR body

**Files:**
- No repository file changes (unless a check fails). Outputs go to `/tmp/inscribe-358-renders/` and `/tmp/inscribe-358-pr-body.md`.

- [ ] **Step 1: Mutant table check (not committed)**

For each row of the test-to-item table at the top whose mutant is a one-line removal in product code (1b, 1c, 2 ×2, 3 ×2, 4, 5 overview, 1d, 6a), apply the mutant, run only that row's test, expect FAIL, then restore with `git checkout -- <file>`. Example for 1b:

Edit `surfaces/inscribe_production/intro.py`: change `parts += [text["phase_intro"]["offer"], suggestion]` to `parts += [text["phase_intro"]["offer"]]`.
Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_phase_intro.py -k suggestion`
Expected: FAIL.
Run: `git checkout -- surfaces/inscribe_production/intro.py`

Afterwards:
Run: `git status --short`
Expected: no output (clean tree).

- [ ] **Step 2: The surface suite**

Run (timeout 900000): `python3 -m pytest -q surfaces/inscribe_production`
Expected: exit 0; no Chromium test skipped (playwright installed, Task 10 Step 4).

- [ ] **Step 3: Render every declared state, both viewports, outside the repository**

Run (timeout 900000): `python3 -m surfaces.inscribe_production.design_gate --all /tmp/inscribe-358-renders --viewport laptop`
Expected: exit 0; 42 lines `wrote /tmp/inscribe-358-renders/<state>__laptop.png`.

Run (timeout 900000): `python3 -m surfaces.inscribe_production.design_gate --all /tmp/inscribe-358-renders --viewport mobile`
Expected: exit 0; 42 lines `wrote /tmp/inscribe-358-renders/<state>__mobile.png`.

- [ ] **Step 4: md5 check: no two group states of a phase share a render**

Run:

```bash
python3 -c "import collections, hashlib, pathlib, sys; seen = collections.defaultdict(list); [seen[(p.name.split('-')[1], p.name.split('__')[1], hashlib.md5(p.read_bytes()).hexdigest())].append(p.name) for p in sorted(pathlib.Path(sys.argv[1]).glob('group-*.png'))]; shared = [names for names in seen.values() if len(names) > 1]; print(shared if shared else 'no shared hash'); sys.exit(1 if shared else 0)" /tmp/inscribe-358-renders
```

Expected: `no shared hash`, exit 0. (Key = phase, viewport, md5; every `group-<phase>-<tab>` render of one phase and viewport must differ.)

- [ ] **Step 5: The full root suite, once**

Run (timeout 900000): `python3 -m pytest -q`
Expected: exit 0. (No `stt/` file changed, so the separate stt suite is not needed.)

- [ ] **Step 6: Publish check**

Run: `python3 tools/publish_check.py`
Expected: last line `CLEAN: 0 hits, <n> lists`, exit 0.

- [ ] **Step 7: Confirm the comparison verdicts against the renders**

Open each pair (original render vs `/tmp/inscribe-358-renders/<state>__<viewport>.png`) and confirm or correct every verdict cell in the table of Step 8. Viewport pairing: `laptop` ↔ `desktop`, `mobile` ↔ `phone`. A verdict the render contradicts is corrected in the table, never left as expected.

- [ ] **Step 8: Write the PR body (outside the repository)**

Write `/tmp/inscribe-358-pr-body.md` with the content below (verdicts as confirmed in Step 7). It must contain no internal tool name, task id or local path other than the render directory name.

````markdown
Closes #358

## What changed and why

The group page of the InScribe production surface now carries the remaining
elements of the original build that have a data source on `main`:

- **Phase intro (1b):** every phase intro carries the original's offer line
  ("My suggestion for this phase - tell me if you want it differently:") and
  the phase's long suggestion paragraph (original English; German with real
  umlauts, phases 2-4 a faithful rendering because no German original exists).
- **Interview guide (1c, 2, 3):** the guide the interview-questions block
  writes (`artefacts/interview-questions/guide.<lang>.md`) is shown as a chat
  bubble when the group enters the interview phase (once), in the Workbench's
  phase-2 block (`pre.leitfaden`, which the in-recording guide panel reads)
  with the link "Large and printable", and as its own page `/g/<token>/guide`.
- **Workbench phase 1 (2):** each term's reason and double meaning
  (`dl.wb-begriffe`), from `terms:board`.
- **Script tab (4):** the "‹ Where we are" link to the Workbench and the print hint.
- **CoThinker (5):** the questions phase shows the questions per term
  ("no question yet" for a term without one); a Chromium test shows the term
  board's rows in the terms phase.
- **Design gate (1d, 6a):** chat, Workbench, Script and CoThinker states now
  render with the production listen offer (so phase 7 shows the mic, as in
  the original); listening states wait for the room-check countdown, whose
  English wording now follows the original. No state added or dropped.
- **Foreign phone (6b):** a Chromium test for the interview another phone
  records ("Interview open · this phone isn't recording").

No block, template, ADR or `static/` file changed. Words live in
`page-text.toml`; the look comes from the page tokens only.

## Not ported, and what each waits on

- **1a "Phase N complete" summary with "Continue to phase N+1" / "Change
  something first": ported in #397** (it was left out here, waiting on #353).
  The chat now builds it from the group's board with the original's rule:
  once per stage, when the board holds what the next stage takes (terms ->
  stage 2, the interview guide -> 3, an analysed interview and none
  recording -> 4, setting, characters and scenes -> 5) and the group has
  produced something since it entered the phase. What stays different: stages
  6 and 7 are not offered (the original's profile moves 5 -> 6 and 6 -> 7 by
  its own state machine, and this board carries neither the interview
  selection nor the scene cards), and the original's "last check" overview
  before phase 5 is not ported. The rule reads the board and is not the
  prerequisite model of #353; it is meant to be replaced by it.
- Written/concept badge per scene in the Script tab: no intent carries a
  scene's text state. Waits on #86.
- Phase-5 interview-selection list in the CoThinker tab: no block emits it. Waits on #86.
- Phase-6 scene cards in the CoThinker tab: no block emits cards. Waits on #86.
- Workbench phase 4 (story, format, forms, character descriptions, "what
  happens" per scene, "Also agreed"): not in the `piece_summary` shape, no
  block emits `piece:*`. Waits on #86.
- Workbench phase 2 "You kept n AI questions and m of your own": no intent
  carries the own/AI split. Waits on #86.
- Workbench phase 7 speaking shares and dramaturgy findings: no production
  block emits them. Waits on #86.
- Workbench phase 3 transcript downloads: the original listed operator-supplied
  files, not group data. No counterpart.

Out of scope by #358: PDF EN/IT, language toggle, "Setup & roles" (#87, #88,
#354); "x of y" counts and done dots (#353); a standalone rehearsal page
(ADR 0018); the phone-setup card images.

## Follow-ups (named, not done here)

- A guide intent from the interview-questions block instead of the surface
  reading its file (a contract choice, belongs with #86).
- Extension fragments render in every phase whose board holds their intent
  (the term board also below the phase-2 overview; the piece fragment from
  the frame phase on). The original shows one view per phase. Extension
  placement per phase is an extension-manifest decision (ADR 0007).

## Comparison with the original build (34 states × 2 viewports)

Renders: `design_gate --all` for `laptop` and `mobile` (not committed).
Pairing: `laptop` ↔ `desktop`, `mobile` ↔ `phone`.

| new state | original view | laptop ↔ desktop | mobile ↔ phone |
|---|---|---|---|
| `group-terms-chat` | `1__chat__default` | differs: no conversation in the fixture; intro with suggestion same | same as laptop |
| `group-terms-workbench` | `1__stand__default` | same (rows: #353) | same (rows: #353) |
| `group-terms-script` | `1__textbuch__default` | same | same |
| `group-terms-cothinker` | `1__buehne__default` | same | same |
| `group-terms-listening` | `1__chat_mithoeren__listening` | same | same |
| `group-questions-chat` | `2__chat__default` | differs: no conversation; a "Questions" bubble the original does not have | same as laptop |
| `group-questions-workbench` | `2__stand__default` | differs: own/AI line not ported (#86) | same as laptop |
| `group-questions-script` | `2__textbuch__default` | same | same |
| `group-questions-cothinker` | `2__buehne__default` | differs: the term-board fragment also shows below the overview | same as laptop |
| `group-questions-listening` | -- | no original counterpart (design-gate only) | no original counterpart |
| `group-interviews-chat` | `3__chat__default` | same (intro, suggestion, guide bubble) | same |
| `group-interviews-workbench` | `3__stand__default` | same (transcripts: operator files, no counterpart) | same |
| `group-interviews-script` | `3__textbuch__default` | same | same |
| `group-interviews-listening` | `3__chat_interview__recording-on` | differs: the original render is the foreign-phone variant; evidence `test_foreign_phone_chromium.py` | same as laptop |
| `group-interviews-paused` | -- | no original render; evidence `test_interview_pause_chromium.py` | same as laptop |
| `group-frame-chat` | `4__chat__default` | differs: "phase 4 complete" offer not ported (#353) | same as laptop |
| `group-frame-workbench` | `4__stand__default` | differs: story, format, forms, descriptions not ported (#86) | same as laptop |
| `group-frame-script` | `4__textbuch__default` | same | same |
| `group-frame-cothinker` | `4__buehne__default` | differs: extension fragments below the empty text | same as laptop |
| `group-frame-listening` | `4__chat_mithoeren__listening` | same | same |
| `group-selection-chat` | `5__chat__default` | differs: no conversation | same as laptop |
| `group-selection-workbench` | `5__stand__default` | same | same |
| `group-selection-script` | `5__textbuch__default` | same | same |
| `group-selection-cothinker` | `5__buehne__default` | not ported: no data source (#86) | same as laptop |
| `group-selection-listening` | -- | no original counterpart (design-gate only) | no original counterpart |
| `group-cards-chat` | `6__chat__default` | differs: no conversation | same as laptop |
| `group-cards-workbench` | `6__stand__default` | same | same |
| `group-cards-script` | `6__textbuch__default` | same | same |
| `group-cards-cothinker` | `6__buehne__default` | not ported: no data source (#86) | same as laptop |
| `group-cards-listening` | -- | no original counterpart (design-gate only) | no original counterpart |
| `group-script-chat` | `7__chat__default` | differs: no stage-script conversation; mic same | same as laptop |
| `group-script-workbench` | `7__stand__default` | differs: speaking shares, dramaturgy not ported (#86) | same as laptop |
| `group-script-script` | `7__textbuch__default` | differs: written/concept badge not ported (#86); PDF, toggle, Setup & roles out of scope (#87, #88, #354) | same as laptop |
| `group-script-listening` | -- | no original counterpart (design-gate only) | no original counterpart |

## Checks

- `python3 -m pytest -q surfaces/inscribe_production`: passed
- `design_gate --all … --viewport laptop` and `--viewport mobile`: exit 0, 42 renders each
- md5 over both render sets: no two group states of a phase share a render
- `python3 -m pytest -q` (full suite): passed
- `python3 tools/publish_check.py`: CLEAN

🤖 Generated with [Claude Code](https://claude.com/claude-code)
````

- [ ] **Step 9: Final state of the branch**

Run: `git status --short`
Expected: no output.

Run: `git log --oneline origin/main..HEAD`
Expected: the commits of Tasks 1-11 (plus the cherry-picked design documents, if Task 0 Step 4 picked them).

Run: `git branch --show-current`
Expected: `358-inscribe-production-group-page-close-the`.

The run ends here, with everything committed. **Not done by the coding agent** (its settings deny `git push`): the calling shell pushes the branch, opens the PR as a draft with `/tmp/inscribe-358-pr-body.md` as its body, moves #358 to *In review* on the project board, and watches CI with `gh run watch`.
