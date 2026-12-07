# InScribe Production group page: close the remaining gaps to the original build (issue #358)

- **Spec:** GitHub issue #358 is the task description. This document turns it
  into a design.
- **Measurements:** `2026-12-07-inscribe-production-group-gaps-measurements.md`
  (numbers and `file:line` in both trees; cited below as **M§n**).
- **Base:** `main` at `c081978a` plus the launcher fix of issue #357 (the
  design gate waits until a tab is shown; `states.toml` has 42 states, the
  CoThinker states of the interview and script phases are gone). The coder
  starts only once #357 is on `main`.
- **Builds on:** the port of issue #347
  (`2026-12-07-inscribe-production-port-design.md`); nothing here repeats it.
- **Reference:** the original build (final long-format tag) and its renders;
  structure, flow and content only. The look comes from the design tokens
  (AGENTS.md rule 11, ADR 0023, ADR 0033).

## 1. Result of the re-check (D2)

Every gap of #358 was checked against the original renders and code before
it was designed (M§1-M§6). Three kinds of result:

### 1.1 Refuted (no task)

| #358 item | evidence |
|---|---|
| 1d "the mic button in phase 7" | Production shows it: the page renders `#ptt` always and hides it by the original's own rule only while listening is offered (`static/chat.js:1856-1858`); production offers no listening in phase 7 (`listen_offer.previous_application`). The round-3 render lacked it because the design gate offers listening in **every** state (`listen_offer.everywhere`), chat states included (M§1d). The gate is corrected (§4.4); the page is not changed. |
| 5, phase 4 "brainstorm" | The original's phase-4 CoThinker render shows only the empty text "Talk in the chat — thoughts will appear here." (`4__buehne__default`); the new tab shows its empty text too. No block emits a brainstorm card on either side of the comparison data. |
| 2, phases 5 and 6 Workbench content | The original shows only checklist rows there ("Assignments", "Scene N: prose · title", "Card N · title", M§2). The rows are the "x of y" checklist, out of scope (#353). |
| 6a "the countdown before listening starts" as a page gap | The byte-pinned page script already runs it (`kalStarteStille`, `static/chat.js:2110-2131`) with the panel the server renders (`page.py:402-424`). The gate took its screenshot before the panel opened (M§6a). The gate is corrected and the English wording is ported (§4.10); no new page code. |
| 6b "this phone isn't recording" as a page gap | Already in the byte-pinned script (`static/chat.js:1784-1842`) with its English text (`page-text.toml:325-327`) and reachable (M§6b). Only a test is missing (§4.11). |
| the previous round's deviations for CoThinker and Workbench | a pairing error: they compared the original's standalone rehearsal page and guide page with the CoThinker and Workbench tabs (M§0). |

### 1.2 Not ported + reason (named in the PR body with the issue it waits on, D5)

| #358 item | reason | waits on |
|---|---|---|
| 1a "phase N complete" summary with "Continue to phase N+1" / "Change something first" | The values exist (`progress.py`), but the original offers the summary when the next phase's **prerequisites** are met (`phasen.voraussetzungen`, M§1a). Main has no prerequisite model; inventing a trigger rule here would be a second, unreviewed version of what #353 has to decide. | #353 (prerequisite model, ADR first). **ANNAHME A1**: #353's "x of y" checklist is the same prerequisite model. |
| 4, written/concept badge per scene | No intent carries a scene's text state; it lives in block state only (M§4). | #86 (production end to end: piece-model publishes no intent) |
| 5, phase 5 interview-selection list | No block emits it (quote-anchoring emits nothing, M§5). | #86 |
| 5, phase 6 scene cards | No block emits cards (M§5); the client code is there (`static/selection-list.js:98-205`). | #86 |
| 2, phase 4: story, format, forms, character descriptions, "what happens" per scene, "Also agreed" | Not in the `piece_summary` shape, and no block emits `piece:*` at all (M§2). | #86 |
| 2, phase 2: "You kept n AI questions and m of your own" | No intent carries the own/AI split (M§2). | #86 |
| 2, phase 7: speaking shares, dramaturgy findings | No production block emits shares; `checks:<scene>` has counts only (M§2). | #86 |
| 2, phase 3: transcript downloads | The original listed operator-supplied PDF files, not group data (M§2). | none (no counterpart) |

Out of scope by #358 (not analysed further): PDF EN/IT, language toggle,
"Setup & roles" (#87, #88, #354); "x of y" counts and done dots (#353); a
standalone rehearsal page (ADR 0018); the phone-setup card images.

### 1.3 Ported here

| # | element | data source on main | §|
|---|---|---|---|
| 1b | the long phase suggestion text in every phase intro | fixed text (page-text) | 4.1 |
| 1c | the interview-guide bubble on entering the interview phase | the guide file the interview-questions block writes | 4.2, 4.3 |
| 1d | (gate) chat states render with the production listen offer | -- | 4.4 |
| 2 | Workbench phase 1: term reason and double meaning | `terms:board` | 4.5 |
| 2 | Workbench phase 2: the guide in `pre.leitfaden` and the link "Large and printable" | guide file | 4.6 |
| 3 | the interview guide page `/g/<token>/guide` | guide file | 4.7 |
| 4 | Script tab: "‹ Where we are" link, print hint | fixed text | 4.8 |
| 5 | CoThinker phase 2: the questions overview per term | `terms:board` + `choices:questions` | 4.9 |
| 5 | CoThinker phase 1: the term board shows its rows (check, fix only if it fails) | `terms:board` (term-board extension) | 4.9 |
| 6a | (gate + words) the listening states show the countdown, original English wording | -- | 4.10 |
| 6b | (test) the foreign-phone interview state | -- | 4.11 |

## 2. Approaches considered

**A. The surface reads what already exists (chosen).** Fixed texts go to
`page-text.toml`. The guide is read from the file the interview-questions
block already writes (`artefacts/interview-questions/guide.<lang>.md`, M§1c).
The questions overview reads two intents the page already reads. Nothing on
the block side changes. Reversible, no new intent, no ADR. Drawback: the
surface reads a block's artefact file by path, and in production the file
only appears once the block runs in `long` mode (#86). The path is pinned by
a test against the template (§5).

**B. The interview-questions block emits a guide intent.** A cleaner seam
(the surface reads an intent, not a file), but it adds an intent shape, a
block change and a template mode change in production. That is #86's
wiring and a contract choice (rule 3: an ADR), not a page gap. Rejected
for this PR; named as a follow-up in the PR body.

**C. Port the original's prerequisite model to drive 1a.** It would close
1a, but it is the model #353 has to decide first (ADR). Rejected: D5,
no invented data source or rule.

## 3. Units

| unit | file | purpose | depends on |
|---|---|---|---|
| guide reader | `progress.py` (`Guide`, `parse_guide`, `guide_of`, `QUESTIONS_BLOCK`) | reads and parses the guide file; `None` when absent or empty | the file format of `build_guide` (pinned by a test) |
| term details reader | `progress.py` (`term_details_of`) | `[{term, reason, double_meaning}]` from `terms:board` | `terms:board` payload |
| questions-by-term reader | `progress.py` (`questions_by_term`) | `[(term, [question])]` in term order, then any other heading | `terms_of`, `choices:questions` groups |
| guide views | `guide.py` (new) | the guide as chat text, as plain text, as the Workbench block, as the page | `page.page_text`, `page._shell` |
| intro | `intro.py` | adds the offer line and the suggestion paragraph | `page-text` `phase_intro.offer`, `phase_suggestion.<phase id>` |
| guide bubble | `group_view.py` | one guide bubble on the first entry to the recording phase | guide reader, guide views |
| Workbench | `workbench.py` | term details (phase 1), guide block (phase 2) | readers, guide views |
| Script tab | `workbench.py` (`script_html`) | link and print hint | page-text |
| CoThinker overview | `page.py` (`questions_overview_html`), `app.py` (`cothinker_html`) | the phase-2 view | questions-by-term reader |
| guide route | `app.py` (`GET /g/{token}/guide`) | serves the guide page | guide reader, guide views |
| gate | `design_gate.py` | listen offer per state; listening waits for the calibration panel | `listen_offer` |
| fixture | `fixture.py`, `fixtures/progress.toml` | guide file, question terms, term details | -- |

## 4. Design per element

### 4.1 Phase suggestion text (1b)

The intro becomes: head, template goal (kept: #347 pinned it, and it is the
template's own sentence), **offer line**, **suggestion paragraph**, needs:

```
**Phase 3 of 7 · Interviews**

Conduct the interviews, summarise the material.

My suggestion for this phase - tell me if you want it differently:

Now you do the interviews - you have the guide with you. Tap Start interview …

What it takes: the question list and a phone that can record
```

- `page-text.toml` `[<lang>.phase_intro]` gains `offer`; a new table
  `[<lang>.phase_suggestion]` has one key per production phase id (the same
  rule `phase_needs` follows, and the same test pins the keys to the
  template).
- English: the original long-format texts verbatim (M§1b; phases 5-7 the
  card variants the original ran). German: the original German where one
  exists (phase 1 and phases 5-7), a faithful German rendering of the
  English for phases 2-4 (**ANNAHME A2**: no German original exists for the
  long format's phases 2-4; the rendering uses the page's own German button
  labels: "Interview aufnehmen", "▶ Weiter", "■ Beenden", "Zuhören starten",
  "Diskussion fertig").
- A phase id without a `phase_suggestion` entry (another template) gets no
  offer line and no paragraph: the intro stays as today. This is not a
  fallback path, it is how `phase_needs` already behaves (`.get(current, "")`).

### 4.2 Guide reader

`progress.QUESTIONS_BLOCK = "interview-questions"` (the template block id;
the block writes its artefacts under `artefacts/<block id>/`,
`shared/session_runtime.py:123-133`).

```python
@dataclass(frozen=True)
class Guide:
    opening: str
    questions: tuple[str, ...]
    closing: str

def parse_guide(text: str) -> Guide | None
def guide_of(session_dir: Path, language: str) -> Guide | None
```

`parse_guide` reads the structure of `build_guide`'s markdown, not its words:
sections start at lines beginning `## `; the section whose body has lines
`<n>. <text>` is the questions; a section before it is the opening, a
section after it the closing. Text without such a section (including the
block's "No guide yet" sentence) is `None`. The block's headings are never
read or shown; the page shows its own headings from page-text. `guide_of`
reads `<session_dir>/artefacts/interview-questions/guide.<language>.md`;
absent or unreadable is `None`.

### 4.3 Guide bubble (1c)

On every phase entry `GroupView._introduce_phase` appends the intro (as
today). New: if the entered phase is the recording phase (its spec lists
`progress.RECORDING_BLOCK`, the rule `app.py:336` already uses), a guide
exists, and this view has not posted one yet, it appends one bot bubble
right after the intro. Original: once per group, at phase-3 entry
(M§1c). Text (`guide.chat_text`):

```
Your interview guide:

**How to start:**
<opening>

**Your questions:**
1. <question>
…

**How to finish:**
<closing>
```

Empty opening or closing parts are left out.

### 4.4 Gate: the production listen offer in non-listening states (1d)

`Gate` builds the app with `listen_offer=self._offer`, where `_offer(n)` is
`listen_offer.everywhere(n)` while the state being rendered is a
`-listening` or `-paused` state and `listen_offer.previous_application(n)`
otherwise. `render` sets the flag before it loads the page. Chat, Workbench,
Script and CoThinker states then show the footer production shows (mic in
phases 2, 5, 6, 7; listen button in phases 1 and 4; interview button in 3).
No state is added or dropped (D7).

### 4.5 Workbench phase 1: term details (2)

After the terms line, as in the original (`dl.wb-begriffe`, M§2):

```html
<dl class="wb-begriffe"><dt>night shift</dt><dd>reason</dd><dd class="zeit">double meaning</dd>…</dl>
```

Only entries with a reason or a double meaning; no labels (the original has
none). Source `progress.term_details_of` (`terms:board` only; the table mode
`words-confirmed` carries no details).

### 4.6 Workbench phase 2: the guide and its link (2)

Appended to the phase-2 block whenever a guide exists (in the fixture: from
the questions phase on, so "from phase 2 on" as #358 says):

```html
<dl class="wb-guide"><dt>Interview guide</dt>
<dd><pre class="leitfaden">How to start:
…</pre><p class="zeit"><a href="guide">Large and printable</a></p></dd></dl>
```

- The `pre.leitfaden` carries the plain guide (`guide.plain_text`); the
  byte-pinned interview effect fills its "Guide" panel during a recording
  from the first `pre.leitfaden` in the page (M§2), so the guide is at hand
  while interviewing, as in the original.
- `href="guide"` is relative: the Workbench body sits in the page at
  `/g/<token>/`, so it resolves to `/g/<token>/guide`.

### 4.7 Interview guide page (3)

`GET /g/{token}/guide` (English path only; no static script calls it, so it
is not in `ROUTES`). Unknown token: 404, like every group route.

```html
<title>Interview guide — group-a</title>
<main class="guide">
<h1>group-a</h1>
<section class="guide-opening"><h2>How to start:</h2><p>…</p></section>
<h2>Your questions:</h2>
<ol class="guide-questions"><li>…</li></ol>
<section class="guide-closing"><h2>How to finish:</h2><p>…</p></section>
<p><a class="guide-back" href="./">← back to where we are</a></p>
</main>
```

Without a guide: `<p class="guide-empty">The interview guide is created in
phase 2.</p>` instead of the three parts. Built with `page._shell` (no
script). Look: page tokens plus `look-b-base.css` and `look-dark.css`; the
few `.guide` rules go into `look-dark.css` and use `var(--…)` only.

### 4.8 Script tab: link and print hint (4)

`script_html` gains, after the heading, `<p class="tb-wege"><a
href="#stand">‹ Where we are</a></p>` and, at the end,
`<p class="tb-print">To print: use your browser's print function — one page
per scene, without bars and colours.</p>`, in every phase (the original
shows both in the empty state too, `2__textbuch`). `#stand` opens the
Workbench tab through the page's hash routing (M§4); "Where we are" is
the original's name for the Workbench. Both sit inside the stamped
`div.tb`, so the stamp covers them.

### 4.9 CoThinker (5)

**Phase 2, questions overview.** `app.cothinker_html` passes an overview to
`page.cothinker_panel` when the current phase lists
`progress.QUESTIONS_BLOCK`. Precedence in the panel: a CoThinker selection
list (as today) > the overview > cards / empty text. Markup = the
original's, so the byte-pinned `look-b-cothinker.css:40-56` styles it:

```html
<div id="buehne-panel" data-ansicht="fragen">
<h2 class="fragen-kopf">Your questions</h2>
<ol class="fragenuebersicht">
<li data-begriff="night shift"><span class="begriff">night shift</span><ul class="fragen"><li>…</li></ul></li>
<li data-begriff="harbour" data-offen="1"><span class="begriff">harbour</span><p class="fragen-offen">no question yet</p></li>
</ol></div>
```

No terms and no questions: `<div id="buehne-panel" data-ansicht="fragen"><p
class="buehne-leer">Your questions will appear here, term by term.</p></div>`.
Entries: `progress.questions_by_term` = every term in `terms_of` order with
the non-rejected rows of the `choices:questions` group whose `heading` is
that term, then every other group with rows (a group headed `""` gets no
`span.begriff`, as in the original).

**Phase 1, term board.** The `term-board` extension renders `terms:board`.
The round-3 render is invalid evidence (#357). The plan checks in Chromium
that the fixture terms are shown (rows present, opacity 1) after the gate
renders `group-terms-cothinker`; **ANNAHME A3**: it passes once #357 is in.
If it fails, the fix goes into
`templates/inscribe/extensions/term-board/term-board.js` (not byte-pinned).

**Known difference, not changed here:** extension fragments render in every
phase whose board holds their intent, so the term board also shows below the
phase-2 overview and in later CoThinker states, and the `workbench`
extension's piece fragment from the frame phase on. The original shows one
view per phase. Named as a follow-up in the PR body (extension placement
per phase is an extension-manifest decision, ADR 0007).

### 4.10 Listening: the countdown (6a)

- Gate: for a listening state whose button is `#diskussion`, `render`
  additionally waits for `#kalibrierung` to be visible and
  `#kalibrierung-text` to be non-empty. Each render has a fresh browser
  context, so no calibration is cached and the countdown always runs.
- Words: `[en.js_chat] kal_stille` becomes the original English
  `Stay quiet — {s} s left, measuring the room …` (M§6a); German already
  equals the original.
- **ANNAHME A4**: the brainstorm session of the frame phase runs the same
  room check (the original's `4__chat_mithoeren__listening` shows it); the
  plan's test covers terms and frame and states it.

### 4.11 Foreign phone (6b)

A Chromium test with the real interview-round block: the interview is
started by `POST chat/interview {an: true}` (another phone), then a fresh
page opens in the interview phase; after its first poll `#interview` reads
`interview_fremd` and `#interview-pause` reads `interview_hier`. No product
code. No new design state (D7, D9); the comparison table names the test as
the evidence for the original's `3__chat_interview__recording-on`.

## 5. Words

Every new word is a page-text key in both `de` and `en`
(`test_page_text.py` keeps both tables key-equal). English = the original's
English (M§n cites the line); German = the original's German where it
exists.

| table | key | en | de |
|---|---|---|---|
| `phase_intro` | `offer` | My suggestion for this phase - tell me if you want it differently: | Mein Vorschlag fuer diese Phase - sagt gern, wenn ihr es anders wollt: |
| `phase_suggestion` | one per phase id | M§1b | M§1b, A2 |
| `guide` | `title` | Interview guide — {title} | Leitfaden — {title} |
| `guide` | `chat_head` | Your interview guide: | Euer Leitfaden fuers Interview: |
| `guide` | `opening` | How to start: | So fangt ihr an: |
| `guide` | `questions` | Your questions: | Eure Fragen: |
| `guide` | `closing` | How to finish: | So hoert ihr auf: |
| `guide` | `empty` | The interview guide is created in phase 2. | Der Leitfaden entsteht in Phase 2. |
| `guide` | `back` | ← back to where we are | ← zurück zum Arbeitsstand |
| `workbench` | `guide_label` | Interview guide | Leitfaden |
| `workbench` | `guide_link` | Large and printable | Groß und zum Ausdrucken |
| `script` | `where_we_are` | ‹ Where we are | ‹ Arbeitsstand |
| `script` | `print_hint` | To print: use your browser's print function — one page per scene, without bars and colours. | Zum Ausdrucken: die Druckfunktion des Browsers — je Szene eine Seite, ohne Leisten und Farben. |
| `cothinker` | `questions_heading` | Your questions | Eure Fragen |
| `cothinker` | `questions_empty` | Your questions will appear here, term by term. | Hier erscheinen eure Fragen, je Begriff. |
| `cothinker` | `questions_open` | no question yet | noch keine Frage |
| `js_chat` | `kal_stille` (changed, en only) | Stay quiet — {s} s left, measuring the room … | (unchanged) |

## 6. Fixture

`fixtures/progress.toml` gains per group (invented, neutral):
`question_terms` (the term of each question, parallel to `questions`),
`guide_opening`, `guide_closing`, `term_details` (`[{term, reason,
double_meaning}]`, group-a only). `fixture.py`:

- `terms_payload(terms, details=())`: adds `reason` / `double_meaning` to the
  matching entries.
- `questions_payload(questions, terms=None)`: with `terms`, groups rows by
  term in first-appearance order (the interview-questions block's
  grouping); without, today's single group.
- `guide_markdown(questions, opening, closing)`: the `build_guide` format,
  written literally; `seed` writes it to
  `artefacts/interview-questions/guide.<lang>.md` from the questions phase
  on and removes it before.
- Pins (test files may import blocks): `questions_payload(…, terms)` equals
  `build_view` over `build_choice_groups`; `guide_markdown` equals
  `build_guide`; `parse_guide(build_guide(…))` round-trips;
  `QUESTIONS_BLOCK` is the production template's interview-questions block
  id and the questions phase lists it.

## 7. Testing

Per #358 item at least one failing-first test under
`surfaces/inscribe_production/tests/`; every assertion on rendered text reads
the text from `page-text.toml` (via `page.page_text("en")`) or the template.
Single-rule: each test fails when only its own element is removed.

| item | test (file :: name) | mutant that makes it fail |
|---|---|---|
| 1b | `test_phase_intro.py::test_each_phase_entry_adds_its_suggestion` | `intro.py` drops the suggestion paragraph |
| 1c | `test_guide.py::test_entering_the_interview_phase_posts_the_guide_once` | `group_view.py` drops the guide bubble |
| 1d | `test_gate_listen_offer_chromium.py::test_chat_state_of_the_script_phase_shows_the_mic` | the gate passes `everywhere` for every state |
| 2 | `test_tabs_workbench.py::test_workbench_phase_two_links_the_guide` | `workbench.py` drops the guide block |
| 2 | `test_tabs_workbench.py::test_workbench_phase_one_shows_term_details` | `workbench.py` drops `dl.wb-begriffe` |
| 3 | `test_guide.py::test_guide_page_shows_opening_questions_closing_and_back_link` | the route renders without the questions list |
| 3 | `test_guide.py::test_guide_page_before_the_guide_says_so` | the route drops the empty text |
| 4 | `test_script_tab.py::test_script_tab_links_where_we_are_and_hints_printing` | `script_html` drops the link |
| 5 | `test_cothinker_overview.py::test_questions_phase_shows_questions_per_term` | `cothinker_html` passes no overview |
| 5 | `test_cothinker_overview_chromium.py::test_term_board_shows_the_terms` | term-board rows stay at opacity 0 |
| 6a | `test_listening_states_chromium.py::test_listening_state_shows_the_countdown` | the gate stops waiting for the panel |
| 6b | `test_foreign_phone_chromium.py::test_a_second_phone_sees_the_open_interview` | `chat/state` reports `interviewmodus` false |

Plus readers and pins (§6) and `test_page_text.py` key sets.

Gate checks (D10, acceptance):
- `python3 -m surfaces.inscribe_production.design_gate --all <dir> --viewport laptop` and `--viewport mobile` exit 0;
- md5: `test_design_gate_tabs_chromium.py::test_no_two_tab_renders_of_a_phase_are_identical` (from #357) for both viewports, plus a check over the two `--all` output directories (plan, final task);
- `static/` unchanged (`static/SOURCES.toml` test), no new hex literal (`test_authored_look_file_writes_no_colour_literal`, `surfaces/design/tests/test_no_hardcoded_colors.py`).

## 8. Comparison table (PR body)

Rows = the 34 `group-*` states x 2 viewports (68 rows), columns original
view | new state | verdict. Render evidence comes from the two `--all` runs
into a directory outside the repository; it is never committed. Expected
verdicts (the coder confirms each against the two renders and corrects it
if the render says otherwise):

| new state | original view | expected verdict |
|---|---|---|
| `group-terms-chat` | `1__chat__default` | differs: no conversation in the fixture; intro with suggestion same |
| `group-terms-workbench` | `1__stand__default` | same (rows: #353) |
| `group-terms-script` | `1__textbuch__default` | same |
| `group-terms-cothinker` | `1__buehne__default` | same |
| `group-terms-listening` | `1__chat_mithoeren__listening` | same |
| `group-questions-chat` | `2__chat__default` | differs: no conversation; a "Questions" bubble the original does not have |
| `group-questions-workbench` | `2__stand__default` | differs: own/AI line not ported (#86) |
| `group-questions-script` | `2__textbuch__default` | same |
| `group-questions-cothinker` | `2__buehne__default` | differs: the term-board fragment also shows below the overview |
| `group-questions-listening` | -- | no original counterpart (design-gate only) |
| `group-interviews-chat` | `3__chat__default` | same (intro, suggestion, guide bubble) |
| `group-interviews-workbench` | `3__stand__default` | same (transcripts: operator files, no counterpart) |
| `group-interviews-script` | `3__textbuch__default` | same |
| `group-interviews-listening` | `3__chat_interview__recording-on` | differs: the original render is the foreign-phone variant; evidence `test_foreign_phone_chromium.py` |
| `group-interviews-paused` | -- | no original render; evidence `test_interview_pause_chromium.py` |
| `group-frame-chat` | `4__chat__default` | differs: "phase 4 complete" offer not ported (#353) |
| `group-frame-workbench` | `4__stand__default` | differs: story, format, forms, descriptions not ported (#86) |
| `group-frame-script` | `4__textbuch__default` | same |
| `group-frame-cothinker` | `4__buehne__default` | differs: extension fragments below the empty text |
| `group-frame-listening` | `4__chat_mithoeren__listening` | same |
| `group-selection-chat` | `5__chat__default` | differs: no conversation |
| `group-selection-workbench` | `5__stand__default` | same |
| `group-selection-script` | `5__textbuch__default` | same |
| `group-selection-cothinker` | `5__buehne__default` | not ported: no data source (#86) |
| `group-selection-listening` | -- | no original counterpart (design-gate only) |
| `group-cards-chat` | `6__chat__default` | differs: no conversation |
| `group-cards-workbench` | `6__stand__default` | same |
| `group-cards-script` | `6__textbuch__default` | same |
| `group-cards-cothinker` | `6__buehne__default` | not ported: no data source (#86) |
| `group-cards-listening` | -- | no original counterpart (design-gate only) |
| `group-script-chat` | `7__chat__default` | differs: no stage-script conversation; mic same |
| `group-script-workbench` | `7__stand__default` | differs: speaking shares, dramaturgy not ported (#86) |
| `group-script-script` | `7__textbuch__default` | differs: written/concept badge not ported (#86); PDF, toggle, Setup & roles out of scope (#87, #88, #354) |
| `group-script-listening` | -- | no original counterpart (design-gate only) |

Viewport pairing: `mobile` ↔ `phone`, `laptop` ↔ `desktop`.

## 9. Assumptions (ANNAHME)

- **A1** #353's checklist model is the prerequisite model the 1a offer needs.
- **A2** No German original exists for the long format's phase-2 to phase-4
  suggestion paragraphs; the German table gets a faithful rendering.
- **A3** The term board shows its rows once the gate waits for the tab (#357).
- **A4** The brainstorm listening of the frame phase runs the same room check
  as the terms phase.
- **A5** The interview-questions block keeps writing its guide to
  `artefacts/<block id>/guide.<lang>.md` in `build_guide`'s format; both are
  pinned by tests, so a change there fails here first.

## 10. Hotspots (D9)

Issue #359 (monitor and ticker) is planned in parallel and merges after this
one. Shared files, changed additively only:

| file | this PR |
|---|---|
| `surfaces/inscribe_production/fixture.py` | new keyword arguments with defaults (`details`, `terms`), new `guide_markdown`, one more section in `seed` |
| `surfaces/inscribe_production/fixtures/progress.toml` | new keys per group |
| `surfaces/inscribe_production/design_gate.py` | `_offer` and a flag; one more wait in the listening branch |
| `surfaces/inscribe_production/states.toml` | **unchanged** |
| `surfaces/inscribe_production/page-text.toml` | new tables `phase_suggestion`, `guide`; new keys in `phase_intro`, `workbench`, `script`, `cothinker`; one changed en value (`kal_stille`) |
| `surfaces/inscribe_production/tests/test_page_text.py` | `NEW_KEYS` grows |

Also touched: `progress.py`, `intro.py`, `group_view.py`, `workbench.py`,
`page.py`, `app.py`, `look-dark.css`, new `guide.py`,
`docs/architecture/blocks-inventory.md` (maps `guide.py`;
`tests/test_architecture_inventory.py`). No ADR changes; no block, template or
`static/` change.
