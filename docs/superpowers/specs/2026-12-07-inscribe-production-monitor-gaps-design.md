# InScribe production monitor and ticker: closing the gaps to the original build (issue #359)

State 2026-12-08, base `main` at `c081978a`. Measurements, `file:line`
evidence and what each original render shows:
[`2026-12-07-inscribe-production-monitor-gaps-measurements.md`](2026-12-07-inscribe-production-monitor-gaps-measurements.md)
(cited below as "M §n"). The original build is cited as
`original:<path>:<line>`.

## 1. Goal and boundaries

Bring the operator monitor (`dashboard-<phase>`) and the ticker
(`dashboard-ticker`) of `surfaces/inscribe_production` to the structure,
flow and content of the original build's `dashboard` and `dashboard_ticker`
views. The look stays the design tokens' (ADR 0023, AGENTS.md rule 11): no
colour, font or size literal, `monitor.css` reads `var(--ct-*)` only.

- The monitor and ticker are changed in place (`dashboard.py`,
  `monitor.css`); no second structure.
- Items with no data source on `main` are not built; they are listed in the
  PR body's comparison table as "not ported + waits on #N".
- Sibling issue #358 (group page) edits `fixtures/progress.toml`,
  `fixture.py`, `design_gate.py`, `page-text.toml`, `progress.py`. This
  work only ADDS to those files (new keys, new optional parameters), never
  renames or reformats. It does not touch `page.py`, `group_view.py`,
  `workbench.py`, `static/`.
- The coder starts after the design-gate tab-wait fix (#357) is on `main`;
  renders are evidence only from the coder's own run.

## 2. Scope corrections against the issue text

The issue's gap list came from last round's side-by-side sheets, some of
which paired the wrong views. Checked against the original renders and code
(M §1-§3, §6):

| issue item | finding | consequence |
|---|---|---|
| 1. cards fill the left half | **confirmed**: `repeat(auto-fill, …)` keeps two empty tracks at 1280 px; two cards span 616 of 1248 px (49 %) (M §6 row 1). The original uses `auto-fit` (`original:interview_theater/web.py:514-515`). | build (§4.1) |
| 2. every block per phase with a source | the original card shows, top to bottom: title, act text, bar, then setting, story, characters, interviews, terms, questions (M §1). On `main` the act text, bar, interviews, terms, questions have a source and are already rendered; the piece fields do not (#352). The interviews block exists but no per-phase test pins it. | add the missing per-phase test (§4.2); piece fields: not ported, #352 |
| 2. phase-specific blocks, "the scene list from phase 6" | **refuted**: the original monitor has no scene list in any phase (`original:interview_theater/web.py:2832-2890`; renders 6, 7, post). The list in last round's sheet came from the mispaired Workbench view (#358). The only scene trace on the original monitor is a scene COUNT inside the collapsed Log (`:2467`). | nothing to build; table row "same / refuted premise" |
| 2. date and time | **confirmed**: original `%Y-%m-%d %H:%M` for "As of", incidents, last activity, bot assignment (`:2286-2305`, `original:texte-en.toml:2030`); new `%H:%M` only (`dashboard.py:82-83`). | build (§4.3) |
| 2. Log shown once per card | **refuted**: both builds have one collapsed Log per card and one page-level Bot assignment (M §6 row 6). The sheets showed the new monitor twice per phase. | nothing to build; table row "same / refuted premise" |
| 3. "Last update", "next ~HH:MM" | "Last update: {time} ({age})" has a source once entries carry a time (§4.4). "Next ~HH:MM" was the newest entry plus the 10-minute interval of a periodic writer outside the original repository (`:2611`, `:2638-2641`); no periodic writer exists on `main`. | "Last update" built; "Next" and the stale warning not ported |
| 3. per entry timestamp and age | **confirmed missing**: `ViewIntent` and `IntentBoard` carry no time (M §6 row 3). | build from a writer-supplied `at` (§4.4) |
| 3. group tag on each entry | present as `<h2>`/`<summary>` text, but not in a head line with time and age | build (§4.5) |
| 3. newest large and open, older collapsed | already so (`dashboard.py:186-194`); kept, with the head line added | keep, add mutant test |
| 3. "two rows both labelled with the first group" | **refuted as a label bug**: the fixture gives group-a two notes and group-b one; host-order reversal puts both group-a notes in the older rows (M §6 row 2). The real gap is that entries have no time, so the order is host order. | order by time (§4.4); fixture times interleave the groups so the render shows two different labels in the older rows (§4.6) |

Also found while checking (not in the issue, no build):

- **Operator notes have no production writer on `main`.** Only the fixture
  writes `prompt` intents for the `operator` audience
  (`fixture.py:110-113`); the two production operator emitters write
  `status` (M §6 row 4). The ticker therefore shows fixture content in the
  design gate only. Table note, no build.
- **Conditional original blocks that no reference render shows**: the
  "Interview mode" badge in the card head (`:2411-2415`, source on `main`:
  `progress.is_recording`) and the attention hint (`_achtung_html`
  `:2790-2829`, partial source: failed tool calls). The issue's reference
  is the renders; neither appears in one. Not built here; listed in the
  table as "not ported: absent from every reference render" and proposed as
  a follow-up.
- **The title link to the group page** (`:2409-2410`) would put a group's
  link token on a projected page, and the monitor app is served apart from
  the group page (`dashboard.py:18-24`), so no group-page base URL is known.
  Not ported, reason in the table.
- **The Log's content differs** (original: recordings by status,
  condensations, scene count, last activity, incidents, call table; new:
  interview/term/question counts, phase changes, tool calls). Both are
  collapsed technical detail; the sources differ by design. Table row
  "differs", no build.
- **No projector viewport** is declared in `states.toml` (M §5); the
  original's projector renders have no counterpart. Table note.

## 3. Approaches considered for the ticker's time

The issue needs per-entry time and age, and time order. Three ways:

1. **Writer-supplied `at` in the note payload (chosen).** The ticker reads
   an optional number `payload["at"]` (epoch seconds) of a `prompt`
   operator intent. This is exactly what the original did: each ticker line
   carried a `zeit` written by its writer (`original:interview_theater/web.py:2584-2588`).
   Surface-local, no `shared/` change, no ADR touched: `PromptIntent` in
   `surfaces/contract/models.py:553-557` ignores extra keys (pydantic
   default), and the only note writer on `main` is the fixture. An entry
   without `at` is still shown, head "—" without age, after every timed
   entry (the original's rendering of an unreadable time, `:2584-2588`).
2. Stamp on the `IntentBoard` in `shared/surface.py`. Every intent of every
   surface would gain a time; touches the Surface API of ADR 0006 and needs
   its own ADR. Too wide for a missing ticker field.
3. Remember the first time the monitor sees an entry. Records when the
   monitor looked, not when the note was written; lost on restart. That
   would be an invented source.

"Next ~HH:MM" stays out: its interval belonged to a writer that does not
exist here; a constant would fake a schedule.

## 4. Design

Single sources of truth: words in `page-text.toml` (`[en.monitor]`,
`[de.monitor]`); look in the tokens (`tokens.css`) read by `monitor.css`;
group data through the `progress.py` readers; the note time from the note
payload. Standard tools only: pytest, FastAPI `TestClient`, playwright
chromium through the existing `chromium` fixture and `design_gate.Gate`.

### 4.1 Layout

`monitor.css:7`: `repeat(auto-fill, minmax(18rem, 1fr))` becomes
`repeat(auto-fit, minmax(18rem, 1fr))`: one word changes. `auto-fit`
collapses the empty tracks, so two cards share the full 1248 px, and one
card alone spans the row as in the original. The original's extra
`min(100%, 21em)` guard (`original:interview_theater/web_gestalt.py:530`)
is not needed: 18 rem (288 px) fits the 358 px content width at 390 px.

### 4.2 Card content per phase

The card keeps its blocks and order: `h2` group id, act text, bar,
interviews, terms, questions, "Nothing decided yet." when empty, one Log.
That is the original's order minus the piece fields (#352). New:
the per-phase acceptance (`test_monitor_acceptance.py`) gains rule R7 —
the card's interview lines are exactly that group's interviews
(`Interview N` + short forms joined by " · ") from the `interviews` phase on,
none before. Its mutant swaps the two groups' interview sections and fires
R7 only.

### 4.3 Date and time

New `[*.monitor] date_time` format word: en `%Y-%m-%d %H:%M` (the
original's, `original:texte-en.toml:2030`), de `%d.%m.%Y %H:%M`.
`dashboard._date_time_text(at, fmt)` formats "As of", the Log's phase
changes and tool calls, and the bot table's last change (the four places
the original used `_dashboard_zeit`). `_clock_text` (`%H:%M`) stays for the
ticker, which used time only in the original (`:2584-2588`).

### 4.4 Ticker entries: time, age, order, status line

`ticker_entries(groups, translate)` returns `TickerEntry(group_id, text,
at, key)` (a frozen dataclass, `at: float | None`, `key =
"<group_id>/<intent id>"`), sorted newest first by `at`;
entries without `at` follow in today's reversed board/host order. The
payload key is `NOTE_AT = "at"`; a bool or a non-number is treated as
absent.

`ticker_html(entries, text, now, language)`:

- status line, only when the newest entry has a time:
  `<p class="ticker-status">Last update: 14:05 (3 min ago)</p>`
  (`last_update = "Last update: {time} ({age})"`);
- age: under one minute `just_now = "just now"`, else
  `minutes_ago = "{minutes} min ago"` with whole minutes, never negative
  (the original's `_ticker_alter_*`, `:2591-2604`);
- `create_app` passes `clock()` as `now`, so tests fix the time.

### 4.5 Ticker entry markup

Every entry has one head line:
`<span class="ticker-time">14:02</span> <span class="ticker-age">3 min ago</span> <span class="ticker-group">group-a</span>`.
The newest is `<article class="ticker-new"><p class="ticker-head">…</p><p>text</p></article>`,
every older one `<details class="ticker-old"><summary class="ticker-head">…</summary><p>text</p></details>`
(never `open`). The group tag sits in the head, not the body as in the
original (where one entry held lines of several groups under `G1`/`G2`
headings, `:2652-2679`): here each entry is one group's note, and a tag in
the head stays visible while the entry is collapsed. The label is each
entry's own `group_id`.

Flow detail: `monitor.js` reopens a `<details>` after its soft reload by
matching the summary text (`monitor.js:9-21`). The age in the summary
changes every minute, so an older entry the operator opened would close on
the next 60 s reload. Every `<details>` the ticker writes therefore carries
`data-key="<group_id>/<intent id>"`, and `monitor.js` matches by
`data-key` when present, by summary text otherwise (the monitor's Log and
Bot assignment keep working unchanged).

### 4.6 Fixture and design gate (additive)

- `fixtures/progress.toml`: new key `note_ages_min` per group, one number
  per note, minutes before the render: group-a `[14, 4]`, group-b `[9]`.
  Time order is then group-a (4), group-b (9), group-a (14): newest
  group-a, older rows group-b and group-a — two different labels.
- `fixture.seed_notes(group, notes, ages_min=(), now=None)`: when
  `ages_min` is given, each payload gains `"at": now - age * 60`; without
  it the payload stays `{"text": …}` as today.
- `design_gate.Gate.render` ticker branch passes
  `ages_min=self.data[group_id].get("note_ages_min", ())` and
  `now=time.time()` (the monitor app's clock in the gate is `time.time`).

### 4.7 Words

New `[*.monitor]` keys (both languages): `date_time`, `last_update`,
`just_now`, `minutes_ago`, `no_time` (`"—"`, same in both; added to
`SAME_IN_BOTH`). `NEW_KEYS["monitor"]` in `tests/test_page_text.py` gains
the five. de values: `Letztes Update: {time} ({age})`, `gerade eben`,
`vor {minutes} min`.

### 4.8 CSS

`monitor.css` adds `.ticker-status` (muted, small, like `.monitor-meta`),
`.ticker-head` (small), `.ticker-time` (weight 600), `.ticker-age` and
`.ticker-group` (muted) — all values `var(--ct-*)`.

## 5. Tests (one rule each)

| test | rule | single-rule mutant that turns it red |
|---|---|---|
| chromium, gate state `dashboard-interviews` at 1280x800 | union of `.monitor-card` boxes spans ≥ 90 % of `.monitor-groups`' content width | `auto-fit` back to `auto-fill` (49 %) |
| acceptance R7, all seven phases | card's interview lines equal the group's interviews from `interviews` on, none before | interview sections of the two groups swapped |
| "As of" | `As of 2026-12-07 14:05` from a fixed clock | format back to `%H:%M` |
| Log / bot table | a phase change's line and the bot table's cell carry the date | `_clock_text` back in `_card` / `_bots` |
| ticker order | entries ordered by `at`, not host order | sort removed |
| ticker head | each entry's head has `HH:MM`, `x min ago`, its own group | label taken from the first entry |
| ticker open/closed | exactly one `ticker-new`, no `<details … open>` | `open` added to an older entry |
| ticker status | `Last update: 14:05 (just now)` | status line removed |
| ticker reopen (chromium) | an opened older entry stays open across a soft reload after its age changed | `data-key` lookup removed from `monitor.js` |
| ticker without `at` | head `—`, no age, placed after timed entries; no status line when the newest has no time | untimed entry sorted first |
| fixture/gate | seeded ticker shows group-a and group-b among the entries and two different labels among the older rows | `note_ages_min` ignored |
| colour | `monitor.css` has no hex literal (existing `test_monitor_page_has_no_colour_literal_and_inlines_the_tokens`, kept) | a hex value in a new ticker rule |

## 6. Comparison table for the PR body

One row per `dashboard-*` state of `states.toml` (7 phases + ticker) and
viewport (laptop ↔ original desktop, mobile ↔ original phone): 16 rows,
columns *original view | new state | verdict*. Pairing:
`dashboard-terms` ↔ `1__dashboard`, … `dashboard-script` ↔ `7__dashboard`,
`dashboard-ticker` ↔ `4__dashboard_ticker` (the first original ticker render
with older entries). Plus an element table: layout, act/bar, interviews,
terms, questions, piece fields (#352), scene list (refuted), Log (refuted
repeat; content differs), Bot assignment, "As of", title link, interview
badge, attention hint, ticker status, next, stale warning, entry head,
group tag, newest open, tech line (no feed), note writer (fixture only).
The coder fills the verdicts from their own renders after #357.

## 7. Risks

- #358 may land first and touch the same files: the plan's first step
  rebases and re-runs the monitor tests.
- The existing `test_monitor_shows_as_of_from_the_clock` pins `As of 14:05`
  and changes with §4.3; `test_ticker_is_newest_first_and_operator_only`
  keeps passing (entries without `at` keep today's order).
