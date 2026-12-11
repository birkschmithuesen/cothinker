# InScribe production monitor and ticker gaps (issue #359): measurements

State 2026-12-07, base `main` at `c081978a`. Numbers, `file:line` and what
each render shows. Two trees are cited:

- **new**: this repository, paths relative to the repository root.
- **original**: the original build at its final long-format tag, cited as
  `original:<path>:<line>`. Read-only reference material, not committed here.

Reference renders of the original (kept outside the repository): surfaces
`dashboard` and `dashboard_ticker`, states `pre, 1..7, post`, viewports
desktop 1280x800, phone 390x844, projector 1920x1080. They were rendered in a
simulation rig with ONE group. The rig's ticker file was invented by the rig
(one entry per state), not written by the original's own ticker writer.

## 1. What each original monitor render shows (desktop 1280x800)

Every render: page heading "Progress of all groups", "As of 2026-12-07 HH:MM"
(date AND time), link "Ticker"; ONE card spanning the full content width
(left edge 18 px, right edge 1262 px of 1280); inside the card the title, a
rule, "Act n/7 · <name>", seven bar segments, the content blocks, a closed
"Log"; below the card ONE closed "Bot assignment".

| render | act text | content blocks, top to bottom |
|---|---|---|
| `pre__dashboard` | Act 1/7 · Terms | "Nothing decided yet." |
| `1__dashboard` | Act 1/7 · Terms | TERMS |
| `2__dashboard` | Act 2/7 · Questions | TERMS, QUESTIONS (3, numbered) |
| `3__dashboard` | Act 3/7 · Interviews | FROM THE INTERVIEWS (3 lines "Interview N" + short forms joined by " · "), TERMS, QUESTIONS |
| `4__dashboard` | Act 4/7 · Frame | SETTING, STORY, CHARACTERS, FROM THE INTERVIEWS, TERMS, QUESTIONS |
| `5__dashboard` | Act 5/7 · Interview Selection | as 4; card title is now the main theme, the group name moves to a small subtitle top right |
| `6__dashboard` | Act 6/7 · Scene Cards | as 5 — **no scene list** |
| `7__dashboard` | Act 7/7 · Stage Script | as 5 |
| `post__dashboard` | Act 7/7 · Stage Script | as 7 |

Text in phases pre-4 is italic, from 5 on upright: that is the original's
"translation pending" marker (`ux-ausstehend`, `original:interview_theater/web.py:2365-2376`),
a translation-cache state of the group fields, not a phase structure.

Phone 390x844 (`3__dashboard__default__phone`): same blocks, one card at
full width (12 px to 378 px), heading and "As of" wrap onto two lines.

## 2. Original code

| element | source |
|---|---|
| card grid | `.gruppen { display: grid; grid-template-columns: repeat(auto-fit, minmax(20rem, 1fr)) }` `original:interview_theater/web.py:514-515`; designed look overrides to `repeat(auto-fit, minmax(min(100%, 21em), 1fr))` `original:interview_theater/web_gestalt.py:530` |
| page "As of" | `original:interview_theater/web.py:2528`, string `As of {zeit}` `original:texte-en.toml:2002` |
| date and time format | `_dashboard_zeit` `original:interview_theater/web.py:2286-2305`, format `%Y-%m-%d %H:%M` `original:texte-en.toml:2030`; used for "As of" (:2528), incidents (:2441), last activity (:2453), bot assignment (:2514) |
| card content | `_dashboard_inhalt_html` `original:interview_theater/web.py:2832-2890`: setting, story (:2855-2858), characters (:2859-2866), interviews (:2867-2872), core theme, main conflict, terms (:2873-2876), questions (:2883-2885), "Nothing decided yet." when empty (:2886-2889). **No scene list.** |
| scenes on the monitor | only as a count with forms inside the collapsed Log: `_szenenzahl` `original:interview_theater/web.py:2317-2329`, used at :2467 |
| Log | one closed `<details>` per card: `_eingeklappt` `original:interview_theater/web.py:2308-2314`, built at :2472, appended once per card at :2490 |
| Bot assignment | one page-level closed `<details>` `original:interview_theater/web.py:2523-2527` |
| attention hint | `_achtung_html` `original:interview_theater/web.py:2790-2829`, only when something is stuck; in no render |
| title link to the group page | `original:interview_theater/web.py:2409-2410` |
| ticker entries | JSON lines, newest first `original:interview_theater/web.py:2550-2576` |
| ticker status line | `_ticker_status_html` `original:interview_theater/web.py:2627-2649`: "Last update: {time} ({age})" + "Next ~{HH:MM}", next = newest entry + `_TICKER_TAKT_MINUTEN` = 10 (:2611, :2638-2641); stale warning after 15 min (:2610, :2646-2648) |
| ticker strings | `original:texte-en.toml:2034-2043` ("Director's ticker", "No entries yet.", "Last update: {uhrzeit} ({alter})", "Next ~{naechste}", "just now", "{minuten} min ago", tech lines) |
| ticker entry | `_ticker_eintrag_html` `original:interview_theater/web.py:2705-2720`: head = time `%H:%M` (:2584-2588) + age; newest `<article class="ticker-eintrag ticker-neu">` open, older `<details class="ticker-eintrag ticker-alt">` with the head as summary |
| ticker group tag | `_TICKER_GRUPPEN_PRAEFIX` `^(G[123]):` `original:interview_theater/web.py:2581`; `_ticker_inhalt_html` (:2652-2679) groups the lines of ONE entry under an `<h3>` per group |
| ticker tech line | `_ticker_technik_html` `original:interview_theater/web.py:2682-2702` |
| ticker reload | 60 s full reload `original:interview_theater/web.py:2765` |
| switches the original ran with | log collapsed, designed dashboard, EN translation `original:profil.toml:173-192` |

## 3. What each original ticker render shows (desktop 1280x800)

| render | status line | entries |
|---|---|---|
| `pre__dashboard_ticker` | (rig: empty-state variant) | — |
| `1__dashboard_ticker` | "Last update: 02:54 (just now)   Next ~03:04" | 1 open entry: head "02:54 just now", group heading "G1", two bullet lines, "● Tech: all clear" |
| `4__dashboard_ticker` | "Last update: 02:57 (just now)   Next ~03:07" | 1 open entry (tech "suspicion (1)"), 3 collapsed rows "02:56 1 min ago", "02:55 2 min ago", "02:54 3 min ago" |
| `7__dashboard_ticker` | "Last update: 03:01 (just now)   Next ~03:11" | 1 open entry, 6 collapsed rows, each "HH:MM x min ago" |

One entry is one writer run covering all groups; the group tag ("G1") is a
heading INSIDE the entry. The rig had one group, so only "G1" appears.

## 4. New code (`c081978a`)

| element | where |
|---|---|
| card grid | `.monitor-groups { display: grid; grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr)) }` `surfaces/inscribe_production/monitor.css:6-7` |
| body padding | `var(--ct-space-16)` `surfaces/inscribe_production/monitor.css:1` |
| time format | `_clock_text` = `%H:%M` only, `surfaces/inscribe_production/dashboard.py:82-83`; used for "As of" (:260), phase changes (:129), tool calls (:134), bot table (:152) |
| card | `_card` `surfaces/inscribe_production/dashboard.py:108-144`: `h2` group id, act text, bar, interviews (:110-116), terms (:117-119), questions (:120-122), "Nothing decided yet." (:123-124), ONE `<details class="monitor-log">` (:136-139, appended once at :144) |
| Bot assignment | ONE `<details class="monitor-bots">` per page `surfaces/inscribe_production/dashboard.py:147-154`, `:168` |
| data readers | `surfaces/inscribe_production/progress.py:47-102` (terms, questions, interviews, piece), `GroupProgress` :134-145, `group_progress` :162-177 |
| ticker entries | `ticker_entries` `surfaces/inscribe_production/dashboard.py:172-183`: `(group_id, text)` pairs, collected per group in `host.groups()` order, then the whole list reversed |
| ticker markup | `ticker_html` `surfaces/inscribe_production/dashboard.py:186-194`: newest `<article class="ticker-new"><h2>group</h2><p>text</p>`, older `<details class="ticker-old"><summary>group</summary>`; no time, no age, no status line |
| reloads | monitor 10 000 ms, ticker 60 000 ms `surfaces/inscribe_production/dashboard.py:51-52`; `monitor.js:9-21` reopens `<details>` matched by summary text |
| words | `[en.monitor]` `surfaces/inscribe_production/page-text.toml:423-443`, `[de.monitor]` :208-228; key set pinned by `NEW_KEYS["monitor"]` `surfaces/inscribe_production/tests/test_page_text.py:38-40`; identical-in-both list `SAME_IN_BOTH` :21-29 |
| test pinning the old time format | `test_monitor_shows_as_of_from_the_clock` asserts `"As of 14:05"` `tests/test_inscribe_production_dashboard.py:110-115` |
| test pinning the ticker classes | `test_ticker_is_newest_first_and_operator_only` asserts `<article class="ticker-new">` and one `<details class="ticker-old">` `tests/test_inscribe_production_dashboard.py:118-130` |
| per-phase acceptance | `check_monitor` R1-R5 (cards, act, bar, terms, questions — NOT interviews) `surfaces/inscribe_production/tests/test_monitor_acceptance.py:89-109` |

## 5. Design gate and fixture

| | value |
|---|---|
| states | `dashboard-terms` … `dashboard-script` (7) + `dashboard-ticker` `surfaces/inscribe_production/states.toml:64-71` |
| viewports | `mobile` 390x844, `laptop` 1280x800 `surfaces/inscribe_production/states.toml:74-80`; no projector viewport |
| `dashboard-<phase>` | group-a at the phase, group-b one phase ahead (wrapping) `surfaces/inscribe_production/design_gate.py:182-187` |
| `dashboard-ticker` | `fixture.seed_notes` per group `surfaces/inscribe_production/design_gate.py:177-181` |
| monitor app in the gate | `dashboard.create_app(host)`, default `clock=time.time` `surfaces/inscribe_production/design_gate.py:134` |
| notes | group-a 2 (`fixtures/progress.toml:7`), group-b 1 (`:46`) |
| note writer | `seed_notes` writes `ViewIntent(id="note:n", kind="prompt", audience="operator", payload={"text": …})` `surfaces/inscribe_production/fixture.py:110-113` |

## 6. Premises of the plan card, checked

| # | premise | verdict | evidence |
|---|---|---|---|
| 1 | `auto-fill` keeps empty tracks at 1280 px, so two cards fill the left part | **confirmed** | `monitor.css:7`; content width 1280 − 2×16 = 1248 px; tracks = ⌊(1248 + 16) / (288 + 16)⌋ = 4; two cards span 2×(1248 − 3×16)/4 + 16 = 616 px = 49 % of 1248. Round-3 sheet `phase3` right side: two cards end at about x = 1225 of a 1630 px sheet whose right half starts at 830. The original uses `auto-fit` (§2). |
| 2 | "two rows both labelled with the first group" is not a label bug | **confirmed (refuted as a bug)** | board order: group-a `note:1`, `note:2`; group-b `note:1`; `ticker_entries` collects `[a1, a2, b1]` and reverses to `[b1, a2, a1]` (`dashboard.py:175-183`): newest group-b, both older rows group-a — the round-3 sheet shows exactly that. The labels are right; the order is host order, not time order, because no entry carries a time. |
| 3 | `ViewIntent` carries no time; `IntentBoard` has a clock but does not stamp | **confirmed** | `shared/surface.py:49-56` (fields `id, block, kind, audience, payload, expires_at`); `IntentBoard.put` `shared/surface.py:104-106` stores the intent unchanged; the clock only expires entries (:112-122). |
| 3b | "Next ~HH:MM" came from a periodic writer | **confirmed** | `_TICKER_TAKT_MINUTEN = 10` `original:interview_theater/web.py:2611`, added to the newest entry's time (:2638-2641). The writer was an external periodic tool outside the original repository. Nothing on `main` writes operator notes periodically (row 4). |
| 4 | only the fixture writes operator `prompt` notes | **confirmed** | operator-audience emitters on `main`: `blocks/status_line/__init__.py:106-110` (`status`), `blocks/intro_round/__init__.py:272-273` (`status`); no `prompt`. Only `fixture.py:112` writes `kind="prompt", audience="operator"`. |
| 5 | phase-6 "scene list" waits on #352 | **refuted: the original monitor has no scene list** | `_dashboard_inhalt_html` `original:interview_theater/web.py:2832-2890` has none; renders `6__`, `7__`, `post__dashboard` show none. The scene list in the round-3 sheet `phase6` came from the mispaired "Stand" (Workbench) row (#358). The monitor's only scene trace is the scene COUNT inside the collapsed Log (`:2467`). Other scene sources on `main` (`write_text` `status` intents `blocks/write_text/__init__.py:95-96`, `blocks/write_text/long/__init__.py:147-148`; `export:script:*` artefacts `blocks/export/__init__.py:148-149`) are therefore not needed here. |
| 6 | "the Log is repeated" | **refuted for both builds** | original: one Log per card (`:2472`, `:2490`) + one page-level Bot assignment (`:2523-2527`); new: one `details.monitor-log` per card (`dashboard.py:136-144`) + one `details.monitor-bots` (`:168`). The round-3 sheets show the new monitor twice per phase (paired once with "dashboard", once with "Stand"), which reads as a repeated Log. |

## 7. Added checks (2026-12-08, for the design)

| item | evidence |
|---|---|
| original ticker entry time came from its writer | each line's `zeit` field, read by `_ticker_uhrzeit` `original:interview_theater/web.py:2584-2588`; an unreadable time renders "—" |
| original age text | `_ticker_alter_minuten` / `_ticker_alter_text` `original:interview_theater/web.py:2591-2604`: whole minutes, never negative, "just now" under one minute |
| original "Interview mode" badge | `original:interview_theater/web.py:2411-2415`, shown only while a group is in interview mode; in no reference render. Source on `main`: `progress.is_recording` `surfaces/inscribe_production/progress.py:125-127` |
| original title link | `original:interview_theater/web.py:2409-2410` links the group page with the group's link token; the original monitor is the projected page (`:2380`). New monitor app is served apart from the group page `surfaces/inscribe_production/dashboard.py:18-24` |
| prompt payload contract | `PromptIntent` `surfaces/contract/models.py:553-557` (`id`, `to_person`, `text`), default pydantic config (extra keys ignored; only `:852`, `:866` set `extra="allow"` on other models) |
| re-checked render | `6__dashboard__default__desktop`: setting, story, characters, interviews, terms, questions, closed Log, closed Bot assignment — no scene list |

## 8. Open issues touching the same area

| issue | state 2026-12-07 | overlap |
|---|---|---|
| #352 | open | piece fields (setting, story, characters, core theme, main conflict, theme as title); scene cards |
| #357 | open | design-gate tab wait; the coder starts after it lands (renders) |
| #358 | open | group page; edits `fixtures/progress.toml`, `fixture.py`, `design_gate.py`, `page-text.toml`, `progress.py`, `page.py`, `group_view.py`, `workbench.py`, `static/` |
