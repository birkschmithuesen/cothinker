# InScribe production monitor and ticker gaps (issue #359) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the remaining gaps between the InScribe production operator monitor/ticker and the original build's dashboard/ticker: full-width cards, date and time, a pinned interview block per phase, and ticker entries with time, age, group tag and time order.

**Architecture:** Change `surfaces/inscribe_production/dashboard.py`, `monitor.css` and `monitor.js` in place. Words come from `page-text.toml` `[*.monitor]`, the look from `var(--ct-*)` tokens, group data from the `progress.py` readers, and a note's time from its own payload key `at` (written by the note's writer; on `main` only the fixture writes notes). No `shared/` change, no ADR change.

**Tech Stack:** Python 3, FastAPI + `TestClient`, pytest, playwright chromium (existing `chromium` fixture in `surfaces/inscribe_production/tests/conftest.py`), the existing design gate (`surfaces/inscribe_production/design_gate.py`).

**Spec:** `docs/superpowers/specs/2026-12-07-inscribe-production-monitor-gaps-design.md` (cited "spec §n"); measurements: `docs/superpowers/specs/2026-12-07-inscribe-production-monitor-gaps-measurements.md`.

## Summary and scope corrections (for a comment on issue #359)

Checked against the original build's renders and code before planning:

- **Layout (item 1) — confirmed.** `auto-fill` keeps two empty grid tracks at 1280 px, so two cards span 49 % of the content width. Fix: `auto-fit` (the original's choice).
- **Scene list from phase 6 (item 2) — refuted.** The original monitor has no scene list in any phase; the list in last round's sheet came from the mispaired Workbench view (that is #358). The only scene trace on the original monitor is a count inside the collapsed Log. Nothing to build; the table says "same / refuted premise".
- **Log repeated (item 2) — refuted.** Both builds show one collapsed Log per card and one page-level Bot assignment; the sheets showed the new monitor twice per phase. Nothing to build.
- **Card blocks with a source on main (item 2)** — act text, bar, interviews, terms, questions are already rendered; the interviews block gets the per-phase test it lacked. Setting, story, characters, core theme, main conflict, theme-as-title wait on #352.
- **Date and time (item 2) — confirmed.** The original formats `%Y-%m-%d %H:%M` for "As of", log and bot assignment.
- **Two ticker rows labelled with the first group (item 3) — refuted as a label bug.** The fixture gives group-a two notes and group-b one, and entries had no time, so host order put both group-a notes in the older rows. Fix: entries carry a time and are ordered by it; the fixture's times interleave the groups.
- **"Next ~HH:MM" and the stale warning — not ported.** They came from the 10-minute interval of a periodic writer outside the original repository; no such writer exists on `main`, and a constant would fake a schedule. "Last update" is ported.
- **Operator notes have no production writer on `main`** (only the fixture). Table note.
- **Not in any reference render, not built:** the "Interview mode" badge (source exists: `progress.is_recording`) and the attention hint. Proposed follow-up.
- **Title link to the group page — not ported:** it would show a group's link token on a projected page, and the monitor app has no group-page base URL.

## Global Constraints

- Look from tokens only: no hex colour literal, no new font or size literal; `monitor.css` reads `var(--ct-*)` (ADR 0023, AGENTS.md rule 11).
- No dual structure: change the existing monitor and ticker in place.
- No invented data source: items without a source on `main` go into the PR body's table as "not ported + reason / waits on #N".
- Edits to `fixtures/progress.toml`, `fixture.py`, `design_gate.py`, `page-text.toml` are additive (new keys, new optional parameters; no renames, no reformatting). Do not touch `page.py`, `group_view.py`, `workbench.py`, `static/` (#358).
- English for all repo text. Never write the original workshop's city, an instance name, a person's name, a card id, or a filesystem path outside the repository into code, docs or commits. Say "the original build".
- One command per shell call; test command `python3 -m pytest -q <path>`.
- Every commit: `git commit -s`, body ends with `Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)`. No push, no merge.
- Renders are evidence only from your own run after #357 is on `main`; never commit a render.

## File map

| file | change | responsibility |
|---|---|---|
| `surfaces/inscribe_production/monitor.css` | modify | grid `auto-fit`; ticker head/status rules |
| `surfaces/inscribe_production/dashboard.py` | modify | `_date_time_text`, `TickerEntry`, `ticker_entries`, `ticker_html(…, now, …)` |
| `surfaces/inscribe_production/monitor.js` | modify | reopen `<details>` by `data-key` |
| `surfaces/inscribe_production/page-text.toml` | add keys | `date_time`, `last_update`, `just_now`, `minutes_ago`, `no_time` in `[en.monitor]`, `[de.monitor]` |
| `surfaces/inscribe_production/fixture.py` | add optional params | `seed_notes(…, ages_min=(), now=None)` |
| `surfaces/inscribe_production/fixtures/progress.toml` | add keys | `note_ages_min` per group |
| `surfaces/inscribe_production/design_gate.py` | modify one call | ticker state passes note ages |
| `surfaces/inscribe_production/tests/test_monitor_layout_chromium.py` | create | width rule at 1280 px |
| `surfaces/inscribe_production/tests/test_monitor_acceptance.py` | modify | rule R7 interviews + mutants |
| `surfaces/inscribe_production/tests/test_monitor_times.py` | create | date and time rules |
| `surfaces/inscribe_production/tests/test_monitor_ticker.py` | create | ticker rules, fixture rules |
| `surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py` | create | reopen across reload |
| `surfaces/inscribe_production/tests/test_page_text.py` | modify | `NEW_KEYS`, `SAME_IN_BOTH` |
| `surfaces/inscribe_production/tests/test_design_gate.py` | add one param row | gate ticker shows a status line |
| `tests/test_inscribe_production_dashboard.py` | modify two assertions | "As of" date, `ticker-old` with attribute |
| `docs/superpowers/specs/2026-12-07-inscribe-production-monitor-gaps-comparison.md` | create | the PR body's comparison table |

---

### Task 0: Start from the newest main

**Files:** none.

- [ ] **Step 1: Fetch**

Run: `git fetch origin`
Expected: exits 0.

- [ ] **Step 2: Check #357 is on main** (the design-gate tab-wait fix; render steps depend on it)

Run: `gh issue view 357 -R birkschmithuesen/cothinker --json state`
Expected: `{"state":"CLOSED"}`. If it is still open, stop and end with `FRAGE: #357 is not on main yet; wait or continue without renders?`

- [ ] **Step 3: Rebase**

Run: `git rebase origin/main`
Expected: "Successfully rebased" or "is up to date".

- [ ] **Step 4: If #358 has landed, re-check the shared files and run the monitor tests**

Run: `gh issue view 358 -R birkschmithuesen/cothinker --json state`
Then run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_acceptance.py surfaces/inscribe_production/tests/test_page_text.py surfaces/inscribe_production/tests/test_fixture.py tests/test_inscribe_production_dashboard.py`
Expected: all pass. If #358 changed `seed_notes`, `[*.monitor]` or `fixtures/progress.toml`, re-read them and keep this plan's edits additive on top.

---

### Task 1: Cards use the full width at 1280 px

**Files:**
- Modify: `surfaces/inscribe_production/monitor.css:7`
- Create: `surfaces/inscribe_production/tests/test_monitor_layout_chromium.py`

**Interfaces:** Consumes `design_gate.Gate(directory)`, `Gate.render(browser, state, viewport) -> page`, fixture `chromium`. Produces nothing new.

- [ ] **Step 1: Write the failing test**

```python
# CoThinker — InScribe production monitor: the group cards use the full width
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: at 1280 px the cards of the monitor span at least 90 % of
the content width of the grid's container (the original build's cards use
the full width).

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_layout_chromium.py
"""
from __future__ import annotations

from surfaces.inscribe_production import design_gate

SPAN_JS = """() => {
  const grid = document.querySelector('.monitor-groups');
  const box = grid.parentElement;
  const s = getComputedStyle(box);
  const content = box.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
  const cards = [...grid.querySelectorAll(':scope > .monitor-card')].map(c => c.getBoundingClientRect());
  const left = Math.min(...cards.map(r => r.left));
  const right = Math.max(...cards.map(r => r.right));
  return {cards: cards.length, union: right - left, content: content};
}"""


def test_cards_span_the_content_width_at_1280(chromium, tmp_path):
    with design_gate.Gate(tmp_path) as gate:
        page = gate.render(chromium, "dashboard-interviews", "laptop")
        try:
            page.wait_for_selector(".monitor-card", timeout=design_gate.SETTLE_MS)
            got = page.evaluate(SPAN_JS)
        finally:
            page.context.close()
    assert got["cards"] == 2, got
    assert got["union"] >= 0.9 * got["content"], got
```

- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_layout_chromium.py`
Expected: FAIL, `union` about 616 against `content` 1248.

- [ ] **Step 3: Change the grid**

In `surfaces/inscribe_production/monitor.css` line 7 replace
`grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr)); }` with
`grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr)); }`.

- [ ] **Step 4: Run it to see it pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_layout_chromium.py`
Expected: `1 passed`.

Single-rule mutant: `auto-fit` back to `auto-fill` → this test fails (49 %).

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/monitor.css surfaces/inscribe_production/tests/test_monitor_layout_chromium.py
git commit -s -m "fix(inscribe-production): monitor cards use the full width" -m "auto-fill kept two empty tracks at 1280 px, so two cards filled the left half; auto-fit collapses them, as in the original build." -m "Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)"
```

---

### Task 2: The interview block is pinned per phase (rule R7)

The block exists (`dashboard.py:110-116`); only its per-phase test is missing. The new rule passes at once on the current code; its mutants prove it can fail.

**Files:**
- Modify: `surfaces/inscribe_production/tests/test_monitor_acceptance.py`

**Interfaces:** Consumes `fixture.load()`, `fixture.seed`, `progress.short_forms` semantics (first three `short` values joined by " · "). Produces `check_monitor` rule `R7`.

- [ ] **Step 1: Extend the docstring rule list** (after R6):

```
R7 the card's interview lines are exactly that group's interviews
   ("<name> <short> · <short>"), from the interviews phase on, none before
```

- [ ] **Step 2: Collect the interview lines in `_Monitor`**

In `handle_starttag`, the card dict becomes
`{"act": "", "bar": [], "terms": [], "questions": [], "interviews": []}` and a new branch goes after the questions branch:

```python
        elif tag == "li" and self._section == "monitor-interviews":
            self._card["interviews"].append("")
            self._field = "interview"
```

In `handle_data` add:

```python
        elif self._field == "interview":
            self._card["interviews"][-1] += data
```

- [ ] **Step 3: Add R7 to `check_monitor`** (after R5, inside the loop):

```python
        lines = [" ".join(x.split()) for x in card["interviews"]]
        if lines != list(want["interviews"]):
            out.append(f"R7 {group_id}: interviews {lines}")
```

- [ ] **Step 4: Expect the interview lines in `_expected`**

```python
def _interview_line(iv):
    shorts = [f["short"] for f in iv["findings"] if f.get("short")][:3]
    return " ".join(f"{iv['name']} {' · '.join(shorts)}".split())


def _expected(group_id, phase, data):
    upto = PHASES.index(phase)
    return {"number": upto + 1, "name": NAMES[upto],
            "terms": data["terms"],
            "questions": data["questions"] if upto >= PHASES.index("questions") else [],
            "interviews": ([_interview_line(iv) for iv in data["interviews"]]
                           if upto >= PHASES.index("interviews") else [])}
```

- [ ] **Step 5: Add the mutants**

```python
def test_mutant_interviews_swapped_fires_r7_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    a, b = _first_and_second(r'<section class="monitor-interviews">.*?</section>', html)
    swapped = html.replace(a, "\0").replace(b, a).replace("\0", b)
    assert _rules(check_monitor(swapped, expected)) == ["R7"]


def test_mutant_interviews_dropped_fires_r7_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "frame")
    cut = re.sub(r'<section class="monitor-interviews">.*?</section>', "", html, count=1, flags=re.S)
    assert cut != html
    assert _rules(check_monitor(cut, expected)) == ["R7"]
```

- [ ] **Step 6: Run**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_acceptance.py`
Expected: all pass (7 phase cases + 7 record-offer cases + 8 mutants).

Check the rule can go red: temporarily change `_card` in `dashboard.py` to `if False and p.interviews:`, re-run, expect `test_monitor_shows_each_group_per_phase[interviews|frame|selection|cards|script]` to FAIL with `R7`; revert the change (`git diff surfaces/inscribe_production/dashboard.py` shows nothing).

- [ ] **Step 7: Commit**

```bash
git add surfaces/inscribe_production/tests/test_monitor_acceptance.py
git commit -s -m "test(inscribe-production): the monitor's interview lines per phase" -m "Rule R7 pins each card's interview lines from the interviews phase on, with two single-rule mutants." -m "Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)"
```

---

### Task 3: Date and time on the monitor

**Files:**
- Modify: `surfaces/inscribe_production/page-text.toml` (`[de.monitor]`, `[en.monitor]`: one new line each)
- Modify: `surfaces/inscribe_production/tests/test_page_text.py` (`NEW_KEYS["monitor"]`)
- Modify: `surfaces/inscribe_production/dashboard.py` (`_card`, `_bots`, `create_app.dashboard`)
- Modify: `tests/test_inscribe_production_dashboard.py:115`
- Create: `surfaces/inscribe_production/tests/test_monitor_times.py`

**Interfaces:** Produces `dashboard._date_time_text(at: float | None, fmt: str) -> str` and word `[*.monitor] date_time`. `monitor_html(progresses, text, as_of: str, …)` keeps its signature; callers pass the formatted date-time string. `_clock_text` stays (`%H:%M`, used by the ticker in Task 4).

- [ ] **Step 1: Write the failing tests**

```python
# CoThinker — InScribe production monitor: times carry the date
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: "As of", the Log's lines and the bot table show date and
time (`[*.monitor] date_time`), as the original build did.

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_times.py
"""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from surfaces.inscribe_production import dashboard, page
from surfaces.inscribe_production.progress import GroupProgress

AT = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))


def _progress() -> GroupProgress:
    return GroupProgress(
        group_id="group-a", number=2, total=7, phase_name="Questions", interviews=[],
        terms=[], questions=[],
        phase_changes=[{"from": "terms", "to": "questions", "cause": "test", "at": AT}],
        tool_calls=[{"tool": "note", "block": "demo", "ok": True, "at": AT}],
        bot={"role": "main", "model": None, "last_change": AT})


def _html() -> str:
    return dashboard.monitor_html([_progress()], page.page_text("en")["monitor"], "x")


def test_as_of_carries_date_and_time(make_host):
    host = make_host()
    body = TestClient(dashboard.create_app(host, clock=lambda: AT)).get("/dashboard/operator-token").text
    assert "As of 2026-12-07 14:05" in body


def test_a_phase_change_in_the_log_carries_the_date():
    assert "<li>2026-12-07 14:05 terms → questions (test)</li>" in _html()


def test_a_tool_call_in_the_log_carries_the_date():
    assert "<li>2026-12-07 14:05 note (demo) ok</li>" in _html()


def test_the_bot_table_carries_the_date():
    assert "<td>2026-12-07 14:05</td>" in _html()
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_times.py`
Expected: 4 failed (the page shows `14:05` without the date).

- [ ] **Step 3: Add the word**

In `page-text.toml` add one line at the end of `[de.monitor]` (after `index = …`):

```toml
date_time = "%d.%m.%Y %H:%M"
```

and one line at the end of `[en.monitor]`:

```toml
date_time = "%Y-%m-%d %H:%M"
```

In `tests/test_page_text.py`, `NEW_KEYS["monitor"]` gains `"date_time"`.

- [ ] **Step 4: Format with date and time**

In `dashboard.py`, after `_clock_text` add:

```python
def _date_time_text(at: float | None, fmt: str) -> str:
    """Date and time in the language's `[*.monitor] date_time` format; the
    original build's monitor showed both everywhere it showed a time."""
    return time.strftime(fmt, time.localtime(at)) if at is not None else ""
```

In `_card` replace both `_clock_text(c["at"])` with `_date_time_text(c["at"], text["date_time"])`.
In `_bots` replace `_clock_text(p.bot['last_change'])` with `_date_time_text(p.bot['last_change'], text['date_time'])`.
In `create_app.dashboard`:

```python
    @app.get("/dashboard/{token}", response_class=HTMLResponse)
    def dashboard(token: str):
        require_operator(token)
        text = words()
        progresses = [progress.group_progress(g, language) for g in host.groups()]
        return html_response(monitor_html(progresses, text, _date_time_text(clock(), text["date_time"]),
                                          language=language, ticker_href=f"/dashboard/{token}/ticker"))
```

In `tests/test_inscribe_production_dashboard.py:115` replace `assert "As of 14:05" in body` with `assert "As of 2026-12-07 14:05" in body`.

- [ ] **Step 5: Run**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_times.py surfaces/inscribe_production/tests/test_page_text.py tests/test_inscribe_production_dashboard.py`
Expected: all pass.

Single-rule mutants: `as_of` fed `_clock_text(clock())` → only `test_as_of_carries_date_and_time` fails; `_bots` back to `_clock_text` → only the bot-table test fails; `en date_time = "%H:%M"` → all four fail (the word is the shared source).

- [ ] **Step 6: Commit**

```bash
git add surfaces/inscribe_production/page-text.toml surfaces/inscribe_production/dashboard.py surfaces/inscribe_production/tests/test_monitor_times.py surfaces/inscribe_production/tests/test_page_text.py tests/test_inscribe_production_dashboard.py
git commit -s -m "feat(inscribe-production): the monitor shows date and time" -m "As of, the Log's lines and the bot table use the language's date_time word (en %Y-%m-%d %H:%M, the original build's format)." -m "Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)"
```

---

### Task 4: Ticker entries with time, age, group tag, order and status line

**Files:**
- Modify: `surfaces/inscribe_production/dashboard.py` (`ticker_entries`, `ticker_html`, `create_app.ticker`, new `TickerEntry`, `NOTE_AT`, `_age_text`, `_ticker_head`)
- Modify: `surfaces/inscribe_production/page-text.toml` (four lines in each of `[de.monitor]`, `[en.monitor]`)
- Modify: `surfaces/inscribe_production/tests/test_page_text.py` (`NEW_KEYS`, `SAME_IN_BOTH`)
- Modify: `surfaces/inscribe_production/monitor.css` (append four rules)
- Modify: `tests/test_inscribe_production_dashboard.py:129`
- Create: `surfaces/inscribe_production/tests/test_monitor_ticker.py`

**Interfaces:**
- Produces `dashboard.NOTE_AT = "at"`;
  `@dataclass(frozen=True) class TickerEntry: group_id: str; text: str; at: float | None; key: str` (`key = f"{group_id}/{intent.id}"`);
  `ticker_entries(groups, translate) -> list[TickerEntry]`;
  `ticker_html(entries: Sequence[TickerEntry], text: Mapping[str, str], now: float, language: str = "en") -> str`.
- Markup consumed by Task 5: every older entry is `<details class="ticker-old" data-key="…">`.

- [ ] **Step 1: Write the failing tests**

```python
# CoThinker — InScribe production ticker: time, age, group tag, order
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: each ticker entry has a head line with its time, its age and
its own group; entries are ordered by the note's time (`payload["at"]`,
written by the note's writer); the newest is open, older ones collapsed; a
status line names the last update.

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_ticker.py
"""
from __future__ import annotations

import re
import time

from fastapi.testclient import TestClient

from shared.surface import ViewIntent
from surfaces.inscribe_production import dashboard

NOW = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))
HEAD = re.compile(r'class="ticker-head">(.*?)</(?:p|summary)>', re.S)
SPAN = re.compile(r'<span class="ticker-(time|age|group)">(.*?)</span>')


def _note(group, note_id, text, minutes_ago=None):
    payload = {"text": text}
    if minutes_ago is not None:
        payload["at"] = NOW - minutes_ago * 60
    group.runtime.intents.put(ViewIntent(id=note_id, block="demo", kind="prompt",
                                         audience="operator", payload=payload))


def _groups(make_host):
    host = make_host()
    a = host.start_group("group-a", "tok-a", language="en")
    b = host.start_group("group-b", "tok-b", language="en")
    return host, a, b


def _ticker(host) -> str:
    client = TestClient(dashboard.create_app(host, clock=lambda: NOW))
    return client.get("/dashboard/operator-token/ticker").text


def _heads(body):
    return [dict(SPAN.findall(h)) for h in HEAD.findall(body)]


def _interleaved(make_host):
    host, a, b = _groups(make_host)
    _note(a, "note:1", "a first", 14)
    _note(a, "note:2", "a second", 4)
    _note(b, "note:1", "b first", 9)
    return host


def test_entries_are_ordered_by_their_time_not_by_group(make_host):
    host = _interleaved(make_host)
    keys = [x.key for x in dashboard.ticker_entries(host.groups(), lambda t: t)]
    assert keys == ["group-a/note:2", "group-b/note:1", "group-a/note:1"]


def test_each_head_carries_its_time_and_age(make_host):
    heads = _heads(_ticker(_interleaved(make_host)))
    assert [(h["time"], h["age"]) for h in heads] == [
        ("14:01", "4 min ago"), ("13:56", "9 min ago"), ("13:51", "14 min ago")]


def test_each_head_carries_its_own_group(make_host):
    heads = _heads(_ticker(_interleaved(make_host)))
    assert [h["group"] for h in heads] == ["group-a", "group-b", "group-a"]
    assert len({h["group"] for h in heads[1:]}) == 2


def test_only_the_newest_entry_is_open(make_host):
    body = _ticker(_interleaved(make_host))
    assert body.count('<article class="ticker-new">') == 1
    assert body.count('<details class="ticker-old"') == 2
    assert not re.search(r"<details[^>]*\bopen\b", body)
    assert body.index("a second") < body.index("b first")


def test_older_entries_carry_a_stable_key(make_host):
    body = _ticker(_interleaved(make_host))
    assert '<details class="ticker-old" data-key="group-b/note:1">' in body


def test_the_status_line_names_the_newest_entry(make_host):
    assert '<p class="ticker-status">Last update: 14:01 (4 min ago)</p>' in _ticker(_interleaved(make_host))


def test_a_note_written_this_minute_is_just_now(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "fresh", 0)
    assert '<p class="ticker-status">Last update: 14:05 (just now)</p>' in _ticker(host)


def test_a_note_without_time_comes_last_and_shows_a_dash(make_host):
    host, a, b = _groups(make_host)
    _note(a, "note:1", "untimed")
    _note(b, "note:1", "timed", 2)
    heads = _heads(_ticker(host))
    assert heads[0] == {"time": "14:03", "age": "2 min ago", "group": "group-b"}
    assert heads[1] == {"time": "—", "group": "group-a"}


def test_no_status_line_when_the_newest_has_no_time(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "untimed")
    assert "ticker-status" not in _ticker(host)
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_ticker.py`
Expected: FAIL — `ticker_entries` returns tuples (`AttributeError: 'tuple' object has no attribute 'key'`), no `ticker-head` in the page.

- [ ] **Step 3: Add the words**

At the end of `[de.monitor]` in `page-text.toml`:

```toml
last_update = "Letztes Update: {time} ({age})"
just_now = "gerade eben"
minutes_ago = "vor {minutes} min"
no_time = "—"
```

At the end of `[en.monitor]`:

```toml
last_update = "Last update: {time} ({age})"
just_now = "just now"
minutes_ago = "{minutes} min ago"
no_time = "—"
```

In `tests/test_page_text.py`: `NEW_KEYS["monitor"]` gains `"last_update", "just_now", "minutes_ago", "no_time"`; `SAME_IN_BOTH` gains `("monitor", "no_time")`.

- [ ] **Step 4: Implement the entries**

In `dashboard.py` add `from dataclasses import dataclass` to the imports, `NOTE_AT = "at"` under `NOTE_KIND` with the comment `#: The payload key of a note's time (epoch seconds), written by the note's writer.`, and replace `ticker_entries` and `ticker_html`:

```python
@dataclass(frozen=True)
class TickerEntry:
    group_id: str
    text: str
    at: float | None
    key: str


def _note_time(payload: Mapping) -> float | None:
    at = payload.get(NOTE_AT)
    return float(at) if isinstance(at, (int, float)) and not isinstance(at, bool) else None


def ticker_entries(groups: Sequence[Group], translate) -> list[TickerEntry]:
    """Operator notes of every group, newest first by the note's own time
    (`payload["at"]`, set by whoever wrote the note). Notes without a time
    follow, in reverse board order across groups in `host.groups()` order."""
    entries = []
    for group in groups:
        for intent in _operator_intents(group):
            if intent.kind != NOTE_KIND or not isinstance(intent.payload, Mapping):
                continue
            text = intent.payload.get("text")
            if isinstance(text, str) and text.strip():
                entries.append(TickerEntry(group.group_id, translate(text), _note_time(intent.payload),
                                           f"{group.group_id}/{intent.id}"))
    entries.reverse()
    timed = sorted((x for x in entries if x.at is not None), key=lambda x: x.at, reverse=True)
    return timed + [x for x in entries if x.at is None]


def _age_text(at: float, now: float, text: Mapping[str, str]) -> str:
    minutes = max(0, int((now - at) // 60))
    return text["just_now"] if minutes < 1 else text["minutes_ago"].format(minutes=minutes)


def _ticker_head(entry: TickerEntry, now: float, text: Mapping[str, str]) -> str:
    if entry.at is None:
        when = f'<span class="ticker-time">{e(text["no_time"])}</span>'
    else:
        when = (f'<span class="ticker-time">{e(_clock_text(entry.at))}</span> '
                f'<span class="ticker-age">{e(_age_text(entry.at, now, text))}</span>')
    return f'{when} <span class="ticker-group">{e(entry.group_id)}</span>'


def ticker_html(entries: Sequence[TickerEntry], text: Mapping[str, str], now: float,
                language: str = "en") -> str:
    """The newest entry open as an `<article>`, every older one a closed
    `<details>` keyed for `monitor.js`; a status line when the newest has a
    time. The original's "Next ~HH:MM" is not shown: it came from a periodic
    writer's interval, and no such writer exists (issue #359)."""
    if not entries:
        body = f'<p class="monitor-empty">{e(text["ticker_empty"])}</p>'
    else:
        newest, older = entries[0], entries[1:]
        status = ("" if newest.at is None else
                  '<p class="ticker-status">' + e(text["last_update"].format(
                      time=_clock_text(newest.at), age=_age_text(newest.at, now, text))) + "</p>")
        body = (status
                + f'<article class="ticker-new"><p class="ticker-head">{_ticker_head(newest, now, text)}</p>'
                  f"<p>{e(newest.text)}</p></article>"
                + "".join(f'<details class="ticker-old" data-key="{e(x.key, quote=True)}">'
                          f'<summary class="ticker-head">{_ticker_head(x, now, text)}</summary>'
                          f"<p>{e(x.text)}</p></details>" for x in older))
    return _shell(text["ticker_heading"], body, TICKER_RELOAD_MS, language)
```

In `create_app.ticker`:

```python
        return html_response(ticker_html(ticker_entries(host.groups(), translate), words(), clock(), language))
```

In `tests/test_inscribe_production_dashboard.py:129` replace `body.count('<details class="ticker-old">') == 1` with `body.count('<details class="ticker-old"') == 1`.

- [ ] **Step 5: Add the look** (append to `monitor.css`; tokens only)

```css
.ticker-status { color: var(--ct-muted); font-size: var(--ct-size-sm); margin: 0 0 var(--ct-space-12); }
.ticker-head { font-size: var(--ct-size-sm); margin: 0 0 var(--ct-space-4); }
.ticker-time { font-weight: 600; }
.ticker-age, .ticker-group { color: var(--ct-muted); }
```

- [ ] **Step 6: Run**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_ticker.py surfaces/inscribe_production/tests/test_page_text.py tests/test_inscribe_production_dashboard.py`
Expected: all pass (the existing `test_ticker_is_newest_first_and_operator_only` keeps its order: its notes have no time).

Single-rule mutants (each must turn exactly the named test red):
- remove the `sorted(…)` line (return `entries`) → `test_entries_are_ordered_by_their_time_not_by_group`;
- `_ticker_head(newest, …)` used for every older entry (label taken from the first entry) → `test_each_head_carries_its_own_group`;
- `<details class="ticker-old" open …>` → `test_only_the_newest_entry_is_open`;
- `status = ""` always → `test_the_status_line_names_the_newest_entry`;
- `minutes < 1` changed to `minutes < 0` → `test_a_note_written_this_minute_is_just_now`;
- untimed entries placed first → `test_a_note_without_time_comes_last_and_shows_a_dash`.

- [ ] **Step 7: Commit**

```bash
git add surfaces/inscribe_production/dashboard.py surfaces/inscribe_production/page-text.toml surfaces/inscribe_production/monitor.css surfaces/inscribe_production/tests/test_monitor_ticker.py surfaces/inscribe_production/tests/test_page_text.py tests/test_inscribe_production_dashboard.py
git commit -s -m "feat(inscribe-production): ticker entries show time, age and group" -m "A note's time comes from its own payload (at), as the original build's ticker lines carried their writer's time. Entries are ordered by it; each has a head line with time, age and group; a status line names the last update. Next ~HH:MM is not ported: no periodic writer exists." -m "Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)"
```

---

### Task 5: An opened ticker entry stays open across the soft reload

**Files:**
- Modify: `surfaces/inscribe_production/monitor.js`
- Create: `surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py`

**Interfaces:** Consumes `<details data-key>` from Task 4, `dashboard.TICKER_RELOAD_MS` (read at render time), `surfaces.contract.check._ServerThread` (as in `design_gate.py`).

- [ ] **Step 1: Write the failing test**

```python
# CoThinker — InScribe production ticker: an opened entry survives a reload
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: the age in an older entry's summary changes every minute;
an entry the operator opened stays open after the soft reload.

python3 -m pytest -q surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py
"""
from __future__ import annotations

import time

from shared.surface import ViewIntent
from surfaces.inscribe_production import dashboard

NOW = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))
KEY = 'details[data-key="group-a/note:1"]'


def test_an_opened_entry_stays_open_when_its_age_changes(chromium, make_host, monkeypatch):
    from surfaces.contract.check import _ServerThread
    monkeypatch.setattr(dashboard, "TICKER_RELOAD_MS", 300)
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    for note_id, minutes in (("note:1", 9), ("note:2", 4)):
        group.runtime.intents.put(ViewIntent(id=note_id, block="demo", kind="prompt", audience="operator",
                                             payload={"text": note_id, "at": NOW - minutes * 60}))
    clock = [NOW]
    server = _ServerThread(dashboard.create_app(host, clock=lambda: clock[0]))
    base = server.start()
    page = chromium.new_page(viewport={"width": 1280, "height": 800})
    try:
        page.goto(f"{base}/dashboard/operator-token/ticker")
        page.click(f"{KEY} > summary")
        assert page.evaluate(f"() => document.querySelector('{KEY}').open")
        clock[0] = NOW + 120
        page.wait_for_function(
            f"() => document.querySelector('{KEY} > summary').textContent.includes('11 min ago')",
            timeout=5000)
        assert page.evaluate(f"() => document.querySelector('{KEY}').open")
    finally:
        page.close()
        server.stop()
```

- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py`
Expected: FAIL on the last assertion (the summary text changed, so the old match closes the entry).

- [ ] **Step 3: Match by `data-key`**

Replace the body of `monitor.js` (keep its header comment, extend it by "or by its data-key"):

```js
// CoThinker — InScribe production monitor: soft reload (issue #347).
// Re-fetches the page every data-reload-ms, swaps <body>, reopens every
// <details> that was open, matched by its data-key or else its summary text
// (a ticker summary carries an age that changes every minute, issue #359).
(function () {
  var ms = parseInt(document.body.getAttribute('data-reload-ms'), 10);
  if (!ms) { return; }
  function keyOf(d) {
    var s = d.querySelector(':scope > summary');
    return d.getAttribute('data-key') || (s ? s.textContent.trim() : '');
  }
  setInterval(function () {
    var open = {};
    document.querySelectorAll('details[open]').forEach(function (d) { open[keyOf(d)] = true; });
    fetch(location.href, { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        if (!doc.body) { return; }
        document.body.innerHTML = doc.body.innerHTML;
        document.querySelectorAll('details').forEach(function (d) {
          if (open[keyOf(d)]) { d.setAttribute('open', ''); }
        });
      })
      .catch(function () {});
  }, ms);
})();
```

- [ ] **Step 4: Run it to see it pass**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py`
Expected: `1 passed`.

Single-rule mutant: `keyOf` returns only the summary text → this test fails.

- [ ] **Step 5: Commit**

```bash
git add surfaces/inscribe_production/monitor.js surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py
git commit -s -m "fix(inscribe-production): an opened ticker entry stays open across reloads" -m "The soft reload matched open details by summary text; a ticker summary now carries an age that changes every minute, so the match uses the entry's data-key." -m "Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)"
```

---

### Task 6: Fixture notes carry a time; the design gate's ticker shows two groups

**Files:**
- Modify: `surfaces/inscribe_production/fixtures/progress.toml` (one new line under each group's `notes`)
- Modify: `surfaces/inscribe_production/fixture.py` (`seed_notes`, `import time`)
- Modify: `surfaces/inscribe_production/design_gate.py` (ticker branch of `Gate.render`, `import time`)
- Modify: `surfaces/inscribe_production/tests/test_monitor_ticker.py` (append two tests)
- Modify: `surfaces/inscribe_production/tests/test_design_gate.py` (one parametrize row)

**Interfaces:** Produces `fixture.seed_notes(group, notes: Sequence[str], ages_min: Sequence[float] = (), now: float | None = None) -> None`; fixture key `note_ages_min` (one number per note, minutes before `now`). Consumes `dashboard.NOTE_AT` from Task 4.

- [ ] **Step 1: Write the failing tests** (append to `test_monitor_ticker.py`)

```python
def test_seeded_notes_carry_their_time(make_host):
    from surfaces.inscribe_production import fixture
    host, a, _ = _groups(make_host)
    fixture.seed_notes(a, ["one", "two"], ages_min=[14, 4], now=NOW)
    at = {i.id: i.payload[dashboard.NOTE_AT] for i in a.runtime.intents.current()}
    assert at == {"note:1": NOW - 14 * 60, "note:2": NOW - 4 * 60}


def test_the_fixture_ticker_shows_two_groups_in_the_older_rows(make_host):
    from surfaces.inscribe_production import fixture
    host, a, b = _groups(make_host)
    data = fixture.load()
    for group in (a, b):
        fixture.seed_notes(group, data[group.group_id]["notes"],
                           ages_min=data[group.group_id]["note_ages_min"], now=NOW)
    heads = _heads(_ticker(host))
    assert [h["group"] for h in heads] == ["group-a", "group-b", "group-a"]
```

In `test_design_gate.py`, add to the parametrize list of `test_one_state_of_each_family_renders`:

```python
    ("dashboard-ticker", "p.ticker-status"),
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_ticker.py surfaces/inscribe_production/tests/test_design_gate.py`
Expected: the two new ticker tests fail (`TypeError: seed_notes() got an unexpected keyword argument 'ages_min'`), the new gate row times out waiting for `p.ticker-status`.

- [ ] **Step 3: Add the fixture key** (one new line after each `notes = …` line; nothing else in the file changes)

Under `["group-a"]`: `note_ages_min = [14, 4]`
Under `["group-b"]`: `note_ages_min = [9]`

- [ ] **Step 4: Extend `seed_notes`** (add `import time` to `fixture.py`'s imports)

```python
def seed_notes(group, notes: Sequence[str], ages_min: Sequence[float] = (),
               now: float | None = None) -> None:
    """Operator notes. With `ages_min` (one per note, minutes before `now`)
    each note carries its writer's time `at`, the ticker's time source."""
    stamp = time.time() if now is None else now
    for n, text in enumerate(notes, 1):
        payload = {"text": text}
        if ages_min:
            payload["at"] = stamp - ages_min[n - 1] * 60
        group.runtime.intents.put(ViewIntent(id=f"note:{n}", block=FIXTURE_BLOCK, kind="prompt",
                                             audience="operator", payload=payload))
```

- [ ] **Step 5: Pass the ages in the design gate** (add `import time` to `design_gate.py`'s imports)

```python
        if family == "ticker":
            for group_id, group in self.groups.items():
                fixture.seed_notes(group, self.data[group_id]["notes"],
                                   ages_min=self.data[group_id].get("note_ages_min", ()), now=time.time())
            page.goto(f"{self.monitor_url}/ticker")
            return page
```

- [ ] **Step 6: Run**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_ticker.py surfaces/inscribe_production/tests/test_design_gate.py surfaces/inscribe_production/tests/test_fixture.py`
Expected: all pass.

Single-rule mutants: `ages_min` ignored in `seed_notes` → `test_seeded_notes_carry_their_time` and the gate row fail; group-b's ages set to `[20]` → only `test_the_fixture_ticker_shows_two_groups_in_the_older_rows` fails.

- [ ] **Step 7: Commit**

```bash
git add surfaces/inscribe_production/fixtures/progress.toml surfaces/inscribe_production/fixture.py surfaces/inscribe_production/design_gate.py surfaces/inscribe_production/tests/test_monitor_ticker.py surfaces/inscribe_production/tests/test_design_gate.py
git commit -s -m "test(inscribe-production): fixture notes carry a time for the ticker" -m "The design gate's ticker shows entries in time order with two different groups among the older rows." -m "Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)"
```

---

### Task 7: Renders and the comparison table for the PR body

Runs only after #357 is on `main` (Task 0 Step 2). Render into a directory outside the tracked tree that you choose (called `<render-dir>` below); never commit a render.

**Files:**
- Create: `docs/superpowers/specs/2026-12-07-inscribe-production-monitor-gaps-comparison.md`

- [ ] **Step 1: Render laptop**

Run: `python3 -m surfaces.inscribe_production.design_gate --all <render-dir>/laptop --viewport laptop`
Expected: exit 0, one `wrote …` line per state.

- [ ] **Step 2: Render mobile**

Run: `python3 -m surfaces.inscribe_production.design_gate --all <render-dir>/mobile --viewport mobile`
Expected: exit 0.

- [ ] **Step 3: Look at every `dashboard-*__laptop.png` and `dashboard-*__mobile.png`** (Read the PNGs) next to the original renders, pairing laptop ↔ original desktop, mobile ↔ original phone.

- [ ] **Step 4: Write the comparison file**, filling the verdict column from what you saw. Skeleton (the expected verdicts are from the spec; change any your renders contradict and say why):

```markdown
# InScribe production monitor and ticker (issue #359): comparison with the original build

Original views: the original build's renders (desktop 1280x800, phone 390x844).
New states: `python3 -m surfaces.inscribe_production.design_gate --all … --viewport laptop|mobile`
on <commit>. The original rig had one group; the new states have two (group-b one phase ahead).

## Per state

| original view | new state | verdict |
|---|---|---|
| `1__dashboard` desktop | `dashboard-terms` laptop | |
| `1__dashboard` phone | `dashboard-terms` mobile | |
| `2__dashboard` desktop | `dashboard-questions` laptop | |
| `2__dashboard` phone | `dashboard-questions` mobile | |
| `3__dashboard` desktop | `dashboard-interviews` laptop | |
| `3__dashboard` phone | `dashboard-interviews` mobile | |
| `4__dashboard` desktop | `dashboard-frame` laptop | |
| `4__dashboard` phone | `dashboard-frame` mobile | |
| `5__dashboard` desktop | `dashboard-selection` laptop | |
| `5__dashboard` phone | `dashboard-selection` mobile | |
| `6__dashboard` desktop | `dashboard-cards` laptop | |
| `6__dashboard` phone | `dashboard-cards` mobile | |
| `7__dashboard` desktop | `dashboard-script` laptop | |
| `7__dashboard` phone | `dashboard-script` mobile | |
| `4__dashboard_ticker` desktop | `dashboard-ticker` laptop | |
| `4__dashboard_ticker` phone | `dashboard-ticker` mobile | |

Not compared: the original's `pre` and `post` states and its projector size
(1920x1080) — `states.toml` declares neither.

## Per element

| element | original | new | verdict |
|---|---|---|---|
| card layout | cards span the full width | `auto-fit`, cards span the width | same |
| act text and bar | "Act n/7 · name", 7 segments | same | same |
| interviews | "Interview N" + short forms | same, pinned by R7 | same |
| terms, questions | from their phases | same | same |
| setting, story, characters, core theme, main conflict, theme as title | from phase 4/5 | — | not ported, waits on #352 |
| scene list | none on the monitor | none | same / refuted premise |
| Log | one closed per card | one closed per card | same / refuted premise ("repeated") |
| Log content | recordings, condensations, scene count, last activity, incidents, calls | counts, phase changes, tool calls | differs: different sources by design |
| Bot assignment | one closed per page | one closed per page | same |
| "As of" | date and time | date and time | same |
| title link to the group page | link with the group's token | — | not ported: a link token on a projected page; no group-page base URL in the monitor app |
| "Interview mode" badge | while recording; in no reference render | — | not ported: absent from every reference render; follow-up (source: `progress.is_recording`) |
| attention hint | when stuck; in no reference render | — | not ported: absent from every reference render; follow-up |
| ticker "Last update" | time and age of the newest entry | same | same |
| ticker "Next ~HH:MM", stale warning | newest + 10-minute writer interval | — | not ported: no periodic writer exists |
| ticker entry head | time + age | time + age + group | same (group added, see next row) |
| ticker group tag | heading inside an entry that spans several groups | in the head of each one-group entry | differs: one entry is one group's note here |
| newest open, older collapsed | yes | yes | same |
| ticker tech line | "Tech: all clear" | — | not ported: no technical feed |
| note writer | an external periodic tool | the fixture only; no production writer on main | note |
```

- [ ] **Step 5: Commit**

```bash
git add docs/superpowers/specs/2026-12-07-inscribe-production-monitor-gaps-comparison.md
git commit -s -m "docs(inscribe-production): comparison of the monitor and ticker with the original build" -m "Per state and viewport and per element, from this branch's own renders." -m "Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)"
```

---

### Task 8: Final verification

- [ ] **Step 1: Surface suite**

Run: `python3 -m pytest -q surfaces/inscribe_production`
Expected: exit 0, no failures (chromium tests pass or skip only when chromium is absent).

- [ ] **Step 2: Root dashboard test**

Run: `python3 -m pytest -q tests/test_inscribe_production_dashboard.py`
Expected: exit 0.

- [ ] **Step 3: No hex literal in the monitor's stylesheet**

Run: `grep -nE "#[0-9a-fA-F]{3,8}\b" surfaces/inscribe_production/monitor.css`
Expected: no output, exit 1.

- [ ] **Step 4: Publish check of the tree and history**

Run: `python3 tools/publish_check.py`
Expected: exit 0.

- [ ] **Step 5: PR body material** — the comparison file from Task 7, "Closes #359", and the not-ported list (#352 piece fields; ticker tech line: no feed; "Next ~HH:MM": no periodic writer; title link; badge and attention hint as follow-up).

## Self-review against the spec

| spec | task |
|---|---|
| §4.1 layout | 1 |
| §4.2 interviews R7 | 2 |
| §4.3 date and time | 3 |
| §4.4 entries, order, age, status | 4 |
| §4.5 head line, group tag, data-key reopen | 4, 5 |
| §4.6 fixture and gate | 6 |
| §4.7 words | 3, 4 |
| §4.8 CSS | 1, 4 |
| §5 tests and mutants | 1-6 |
| §6 comparison table | 7 |
| §7 risks (#358 rebase, changed assertions) | 0, 3, 4 |

---

## Addendum (2026-12-09): 1:1 port of remaining original elements

**Scope update (maintainer, binding, overrides the "not ported" decisions in the summary above):** this is a 1:1 port of the original build's operator monitor and ticker, not a redesign. Structure, text, flow and scripts come from the original as they are; only the data source (the group boards, read through `progress.py`) and the look (`var(--ct-*)` tokens, ADR 0023) change. Nothing the original shows in any phase is dropped. Where a source is missing on `main`, the difference is kept minimal and listed under "Deliberate differences / QUESTIONS FOR THE MAINTAINER" at the end.

Numbering continues after the existing Task 8 (final verification), so the addendum starts at Task 9. Task 0's rebase rules and the Global Constraints above still hold, with one change: the "not ported" items are now in scope, and a word that the port no longer uses may be removed from `page-text.toml` (together with its `NEW_KEYS` / `SAME_IN_BOTH` entry).

**Language convention (checked):** every user-visible word lives in `page-text.toml` `[en.monitor]` and `[de.monitor]`. English strings are the original's English text table, verbatim; German strings are the original's German constants, verbatim. Placeholders use the repo's English names (`{time}`, `{count}`, ...).

**Source of truth for the original:** the original build's `web.py` (`dashboard_html`, `_dashboard_inhalt_html`, `_fortschritt_html`, `_achtung_html`, `_ergebnisse_html`, `_fragen_dashboard_html`, `_ticker_*`, `ticker_html`, `_SCROLL_JS`, `_TICKER_JS`), its English text table (section `web`), its `web_daten.dashboard` and `web_gestalt.css_dashboard`. The original profile had `dashboard_log_einklappen`, `dashboard_gestaltet` and `dashboard_uebersetzen_en` all on, so the gestaltet + collapsed-log + translated branch is the one being ported.

### Gap list (original vs. this branch, after Tasks 0-8)

| # | element (phase) | original | this branch | task |
|---|---|---|---|---|
| G1 | page heading (all) | `<h1>Progress of all groups <span class="stand">As of …</span> <a class="tab-ticker">Ticker</a></h1>` | `<h1>` then a separate `p.monitor-meta` "As of … · Ticker" | 9 |
| G2 | `<title>` | "… — Dashboard" / "… — Ticker" | the heading text | 9 |
| G3 | viewport meta | `width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content` | `width=device-width, initial-scale=1` | 9 |
| G4 | no groups | "No group has written yet.", Bot assignment still shown | "No group has started yet.", no Bot assignment | 10 |
| G5 | `/` without token | 404 | a page "The operator monitor is at its own token." | 10 |
| G6 | German words | "Arbeitsstand aller Gruppen", "Phase n/7 · …", "Noch nichts festgelegt.", "Log", "Noch keine Gruppe hat geschrieben.", "%d.%m.%Y %H:%M · ", "Letztes Update: … Uhr (…)" | "Fortschritt aller Gruppen", "Akt …", "Noch nichts entschieden.", "Protokoll", "… gestartet.", no " · ", no "Uhr" | 11 |
| G7 | card head (all) | "Interview mode" badge while recording | none | 12 |
| G8 | card head (all) | title links to the group page | plain text | 13 |
| G9 | interviews (3-7) | every short form of an interview | the first three | 14 |
| G10 | Setting, Characters (4-7) | before the interviews | not shown | 15 |
| G11 | Story, Core theme, Main conflict, theme as card title (4-7) | shown when set | not shown, no field on the board | question Q3 |
| G12 | questions (2-7) | grouped by term (`h4`), numbered as in the chat (`li value`), while sorting only kept rows plus "Sorting in progress · {n} kept so far" | one flat list of every non-rejected row | 16 |
| G13 | question origin marks, "previous list" fallback | "own"/"AI" per question; previous list while nothing kept | none | question Q4 |
| G14 | attention hint (all) | "Needs attention" box when something is stuck | none | 17 (+ Q5) |
| G15 | Log numbers | "Recordings — …", "Summaries: n", "Scenes: n", "Last activity: …" | "Interviews written up: … · Terms: … · Questions: …" | 18 |
| G16 | Log extras | — | phase-change list, tool-call list | 18 (removed, Q6) |
| G17 | Log calls table | "Call / Today / Failed / Median" or "no model calls yet today" | none | 19 |
| G18 | Bot assignment | columns "Bot / Group / chat_id / Last activity", plain `<table><tr>` | "Group / Agent / Model / Last phase change" | 20 (+ Q7) |
| G19 | ticker status | `div` with "Last update: …", "Next ~HH:MM", "⚠ Ticker stuck for n min"; always present when there are entries | `p` with "Last update" only; absent when the newest is untimed | 21 |
| G20 | ticker entry | head = time + age; body = content list grouped under group headings + "● Tech" traffic light; list wrapper | head = time + age + group span; body = one `<p>` | 22 |
| G21 | monitor reload script | skips when hidden, unchanged or in flight; keeps scroll; reopens by summary text | swaps every time; no scroll restore | 23 |
| G22 | ticker reload script | `location.reload()` every 60 s | soft reload that keeps opened entries (Task 5) | 24 (gated, Q10) |
| G23 | card translation | card fields in the operator language, untranslated ones marked | card fields untranslated | 25 (gated, Q12) |
| G24 | acceptance | side-by-side sheet per state, 390 and 1280 px | comparison table without original renders | 26 (+ Q13) |

Tasks are ordered so that each builds on the previous ones (12 before 18 for `recording`, 15 before 18 for `scenes`, 18 before 20 for `last_activity`, 21 before 22 for the status markup).

**Shared test helpers.** Task 9 creates `surfaces/inscribe_production/tests/test_monitor_port.py`; later monitor tasks append to it. Ticker tasks append to the existing `test_monitor_ticker.py` (helpers `NOW`, `_note`, `_groups`, `_ticker`, `_interleaved`, `_heads` are already there).

---

### Task 9: Page head, title and viewport as in the original

*Mechanical.*

**Files:**
- Modify: `surfaces/inscribe_production/dashboard.py` (`_shell`, `monitor_html`, `ticker_html`)
- Modify: `surfaces/inscribe_production/page-text.toml`, `surfaces/inscribe_production/tests/test_page_text.py`
- Modify: `surfaces/inscribe_production/monitor.css`
- Create: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Write the failing tests** (new file)

```python
# CoThinker — InScribe production monitor: 1:1 port of the original build
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359 (scope update): the monitor shows what the original build's
dashboard showed, in its structure and words; only data source and look differ.

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_port.py
"""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from shared.surface import ViewIntent
from surfaces.inscribe_production import dashboard, page
from surfaces.inscribe_production.progress import GroupProgress

NOW = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))
TEXT = page.page_text("en")["monitor"]


def _progress(**over) -> GroupProgress:
    base = dict(group_id="group-a", number=3, total=7, phase_name="Interviews", interviews=[],
                terms=[], questions=[], phase_changes=[], tool_calls=[],
                bot={"role": "main", "model": None, "last_change": None})
    base.update(over)
    return GroupProgress(**base)


def _html(*progresses, **kw) -> str:
    return dashboard.monitor_html(list(progresses), TEXT, "2026-12-07 14:05", **kw)


def _page(host, path: str = "/dashboard/operator-token") -> str:
    return TestClient(dashboard.create_app(host, clock=lambda: NOW)).get(path).text


def test_as_of_and_ticker_link_sit_in_the_heading():
    body = _html(_progress(), ticker_href="/dashboard/t/ticker")
    assert ('<h1>Progress of all groups <span class="monitor-as-of">As of 2026-12-07 14:05</span> '
            '<a class="monitor-tab-ticker" href="/dashboard/t/ticker">Ticker</a></h1>') in body
    assert "monitor-meta" not in body


def test_page_titles_follow_the_original():
    assert "<title>CoThinker — Dashboard</title>" in _html(_progress())
    assert "<title>CoThinker — Ticker</title>" in dashboard.ticker_html([], TEXT, NOW)
    assert "<h1>Director's ticker</h1>" in dashboard.ticker_html([], TEXT, NOW)


def test_viewport_meta_is_the_original():
    assert ('<meta name="viewport" content="width=device-width, initial-scale=1, '
            'viewport-fit=cover, interactive-widget=resizes-content">') in _html(_progress())
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_port.py`
Expected: 3 failed.

- [ ] **Step 3: Words.** Add to `[en.monitor]`: `title = "CoThinker — Dashboard"`, `ticker_title = "CoThinker — Ticker"`; the same two lines to `[de.monitor]` (the original used one product name in both languages). `NEW_KEYS["monitor"]` gains both; `SAME_IN_BOTH` gains `("monitor", "title")`, `("monitor", "ticker_title")`. The product name is question Q1.

- [ ] **Step 4: Implement.** `_shell(title, heading_html, body, reload_ms, language)` writes `<title>{e(title)}</title>`, the viewport line read from `static/viewport-meta.html` (the original's line, already extracted; read the file, do not retype it), and `<h1>{heading_html}</h1>` (already escaped by the caller). `monitor_html` builds the heading exactly as the original: `f'{e(text["heading"])} <span class="monitor-as-of">{e(text["as_of"].format(time=as_of))}</span> <a class="monitor-tab-ticker" href="{e(ticker_href, quote=True)}">{e(text["ticker_link"])}</a>'`, and drops `p.monitor-meta`. `ticker_html` passes `text["ticker_title"]` and `e(text["ticker_heading"])`. Keep `MONITOR_RELOAD_MS`/`TICKER_RELOAD_MS` as they are.

- [ ] **Step 5: Look** (`monitor.css`, tokens only): remove the two `.monitor-meta` rules; add
  `h1 .monitor-as-of { font-weight: normal; font-size: var(--ct-size-sm); color: var(--ct-muted); white-space: nowrap; }` and
  `h1 .monitor-tab-ticker { font-size: var(--ct-size-sm); color: var(--ct-accent); }`.

- [ ] **Step 6: Run**

Run: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_port.py surfaces/inscribe_production/tests/test_page_text.py tests/test_inscribe_production_dashboard.py`
Expected: all pass.

- [ ] **Step 7: Commit**

```bash
git add surfaces/inscribe_production/dashboard.py surfaces/inscribe_production/page-text.toml surfaces/inscribe_production/monitor.css surfaces/inscribe_production/tests/test_monitor_port.py surfaces/inscribe_production/tests/test_page_text.py
git commit -s -m "feat(inscribe-production): monitor heading, title and viewport as in the original build" -m "As of and the Ticker link sit inside the heading, the page titles name the product and the page, the viewport line is the original's." -m "Reason: issue #359 (InScribe production: close the operator monitor and ticker gaps to the original build)"
```

---

### Task 10: Empty monitor, bot table always, and `/` answers 404

*Mechanical.*

**Files:**
- Modify: `surfaces/inscribe_production/dashboard.py` (`monitor_html`, `create_app.index`)
- Modify: `surfaces/inscribe_production/page-text.toml` (`no_groups` en/de; remove `index`), `tests/test_page_text.py` (`NEW_KEYS`)
- Modify: `tests/test_inscribe_production_dashboard.py:98`
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append)

```python
def test_no_groups_uses_the_original_sentence_and_keeps_the_bot_table(make_host):
    body = _page(make_host())
    assert '<p class="monitor-empty">No group has written yet.</p>' in body
    assert body.count('<details class="monitor-bots">') == 1


def test_root_answers_404(make_host):
    assert TestClient(dashboard.create_app(make_host())).get("/").status_code == 404
```

- [ ] **Step 2: Run** — expect 2 failed.

- [ ] **Step 3: Implement.** `[en.monitor] no_groups = "No group has written yet."`, `[de.monitor] no_groups = "Noch keine Gruppe hat geschrieben."` (original `_TEXT_KEINE_GRUPPE_GESCHRIEBEN`). Remove the `index` key in both languages and from `NEW_KEYS`. In `monitor_html` render `_bots(ordered, text)` in both branches (the original always rendered the Bot assignment). Delete the `index` route (FastAPI then answers 404 for `/`, like the original with a dashboard token set). In `tests/test_inscribe_production_dashboard.py:98` assert `"No group has written yet."`.

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_port.py surfaces/inscribe_production/tests/test_page_text.py tests/test_inscribe_production_dashboard.py` — all pass. Also `grep -rn '"index"' surfaces/inscribe_production` shows no remaining reader of the removed word.

- [ ] **Step 5: Commit** — `fix(inscribe-production): empty monitor and root path as in the original build`, body "The empty state uses the original's sentence and still shows the Bot assignment; / answers 404 as the original did behind a dashboard token.", then the Reason line.

---

### Task 11: German monitor and ticker words as in the original

*Mechanical.*

**Files:**
- Modify: `surfaces/inscribe_production/page-text.toml` (`[de.monitor]` only)
- Modify: `surfaces/inscribe_production/tests/test_page_text.py` (`SAME_IN_BOTH` gains `("monitor", "log")`)
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append)

```python
DE = page.page_text("de")["monitor"]


def test_german_words_are_the_original_ones():
    assert DE["heading"] == "Arbeitsstand aller Gruppen"
    assert DE["act"] == "Phase {number}/{total} · {name}"
    assert DE["nothing_yet"] == "Noch nichts festgelegt."
    assert DE["log"] == "Log"
    assert DE["last_update"] == "Letztes Update: {time} Uhr ({age})"


def test_german_as_of_keeps_the_original_separator():
    as_of = dashboard._date_time_text(NOW, DE["date_time"])
    body = dashboard.monitor_html([_progress()], DE, as_of, language="de")
    assert "Stand 07.12.2026 14:05 · " in body
```

- [ ] **Step 2: Run** — expect 2 failed.

- [ ] **Step 3: Change exactly these `[de.monitor]` values** (original German constants): `heading = "Arbeitsstand aller Gruppen"`, `act = "Phase {number}/{total} · {name}"`, `nothing_yet = "Noch nichts festgelegt."`, `log = "Log"`, `date_time = "%d.%m.%Y %H:%M · "`, `last_update = "Letztes Update: {time} Uhr ({age})"`. English stays as it is (already the original's English).

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production` — all pass (fix any German-language assertion elsewhere to the new value; none is expected).

- [ ] **Step 5: Commit** — `fix(inscribe-production): German monitor words as in the original build`, Reason line.

---

### Task 12: "Interview mode" badge in the card head

*Mechanical.*

**Files:**
- Modify: `surfaces/inscribe_production/progress.py` (`GroupProgress.recording`, `group_progress`)
- Modify: `surfaces/inscribe_production/dashboard.py` (`_card`), `page-text.toml` (`interview_mode`), `tests/test_page_text.py`, `monitor.css`
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append)

```python
def test_interview_mode_badge_while_recording():
    body = _html(_progress(recording=True))
    assert ('<div class="monitor-head"><h2>group-a</h2>'
            '<span class="monitor-badge">Interview mode</span></div>') in body


def test_no_badge_otherwise():
    assert "monitor-badge" not in _html(_progress())


def test_recording_is_read_from_the_board(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(ViewIntent(id="interview-round:status", block="interview-round",
                                         kind="status", audience="room",
                                         payload={"interview:recording": True}))
    assert '<span class="monitor-badge">Interview mode</span>' in _page(host)
```

- [ ] **Step 2: Run** — expect failures (`TypeError: unexpected keyword argument 'recording'`).

- [ ] **Step 3: Implement.** `GroupProgress` gains `recording: bool = False` as the last field (a default keeps every existing constructor call working). `group_progress` passes `recording=is_recording(intents)`. `_card` wraps the head: `<div class="monitor-head"><h2>…</h2>{badge}</div>`, badge `<span class="monitor-badge">{e(text["interview_mode"])}</span>` only when `p.recording` (original: `marke` inside `div.kopf`). Words: en `interview_mode = "Interview mode"`, de `interview_mode = "Interviewmodus"`; `NEW_KEYS` gains it.

- [ ] **Step 4: Look:** `.monitor-head { display: flex; justify-content: space-between; align-items: center; gap: var(--ct-space-8); border-bottom: 1px solid var(--ct-rule); padding-bottom: var(--ct-space-4); margin-bottom: var(--ct-space-8); }`, `.monitor-head h2 { margin: 0; }`, `.monitor-badge { font-size: var(--ct-size-xs); font-weight: 600; padding: 0 var(--ct-space-8); border-radius: var(--ct-radius-999); background: var(--ct-danger); color: var(--ct-sheet); white-space: nowrap; }` (the original used its recording colour). Check the acceptance parser still finds every card: `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_acceptance.py`.

- [ ] **Step 5: Run** `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_port.py surfaces/inscribe_production/tests/test_monitor_acceptance.py surfaces/inscribe_production/tests/test_page_text.py` — all pass.

- [ ] **Step 6: Commit** — `feat(inscribe-production): interview mode badge on the monitor card`, Reason line.

---

### Task 13: The card title links to the group page

*Integration-heavy* (crosses the monitor app and the group-page app).

**Files:**
- Modify: `surfaces/inscribe_production/progress.py` (`GroupProgress.link_token`)
- Modify: `surfaces/inscribe_production/dashboard.py` (`monitor_html(..., group_href=None)`, `_card`, `create_app(..., group_base="")`)
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append)

```python
def test_card_title_links_to_the_group_page(make_host):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    assert '<h2><a href="/g/tok-a">group-a</a></h2>' in _page(host)


def test_group_base_prefixes_the_link(make_host):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    app = dashboard.create_app(host, clock=lambda: NOW, group_base="https://example.test/p")
    body = TestClient(app).get("/dashboard/operator-token").text
    assert '<h2><a href="https://example.test/p/g/tok-a">group-a</a></h2>' in body


def test_no_link_without_a_token():
    assert "<h2>group-a</h2>" in _html(_progress())
```

- [ ] **Step 2: Run** — expect 2 failed.

- [ ] **Step 3: Implement.** `GroupProgress` gains `link_token: str = ""`; `group_progress` sets `link_token=group.link_token`. `create_app` gains `group_base: str = ""` (no trailing slash) and passes `group_href=lambda t: f"{group_base}/g/{t}"` to `monitor_html`. `_card` renders `<h2><a href="{e(href, quote=True)}">{e(p.group_id)}</a></h2>` when `p.link_token` and `group_href` are set, else `<h2>{e(p.group_id)}</h2>` (original: link from `praefix` + `/g/<web_token>`). Verify with `app.py` that `GET /g/{token}` (no trailing path) serves the group page; if it needs a trailing segment, use the canonical root path `app.py` registers and adjust both test strings to it. The page is only served behind the operator token (as the original's was behind its dashboard token).

- [ ] **Step 4: Look:** `.monitor-head h2 a { color: var(--ct-ink); text-decoration: none; }`, `.monitor-head h2 a:hover, .monitor-head h2 a:focus-visible { color: var(--ct-accent); text-decoration: underline; }`.

- [ ] **Step 5: Run** `python3 -m pytest -q surfaces/inscribe_production tests/test_inscribe_production_dashboard.py` — all pass.

- [ ] **Step 6: Commit** — `feat(inscribe-production): monitor card title links to the group page`, body "As in the original build; the base is configurable for a monitor served apart from the group pages.", Reason line.

---

### Task 14: Every short form of an interview

*Mechanical.*

**Files:**
- Modify: `surfaces/inscribe_production/progress.py` (`short_forms(entry, limit: int | None = 3)`)
- Modify: `surfaces/inscribe_production/dashboard.py` (`_card`)
- Modify: `surfaces/inscribe_production/tests/test_monitor_acceptance.py` (`_interview_line`), `tests/test_monitor_port.py`

- [ ] **Step 1: Failing test** (append)

```python
def test_interview_line_shows_every_short_form():
    iv = {"name": "Interview 1", "findings": [{"short": s} for s in ("a", "b", "c", "d")]}
    assert "<li><b>Interview 1</b> a · b · c · d</li>" in _html(_progress(interviews=[iv]))
```

- [ ] **Step 2: Run** — 1 failed.

- [ ] **Step 3: Implement.** `short_forms` takes `limit: int | None = 3` (slice `[:limit]`, so `None` is all; the Workbench keeps its default). `_card` calls `progress.short_forms(iv, limit=None)` (original `_ergebnisse_html` joins every `kurzform` with " · "). In `test_monitor_acceptance._interview_line` drop the `[:3]`.

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_port.py surfaces/inscribe_production/tests/test_monitor_acceptance.py surfaces/inscribe_production/tests/test_tabs_workbench.py` — all pass.

- [ ] **Step 5: Commit** — `fix(inscribe-production): monitor shows every short form of an interview`, Reason line.

---

### Task 15: Setting and Characters from the piece, before the interviews

*Integration-heavy* (new reader over the `piece:*` artefact; production writer waits on #352).

**Files:**
- Modify: `surfaces/inscribe_production/progress.py` (`piece_fields`, `GroupProgress.setting`, `GroupProgress.characters`)
- Modify: `surfaces/inscribe_production/dashboard.py` (`_card`), `page-text.toml` (`setting`, `characters`), `tests/test_page_text.py`
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append)

```python
def test_setting_and_characters_come_before_the_interviews():
    iv = {"name": "Interview 1", "findings": [{"short": "x"}]}
    body = _html(_progress(setting="a quay, before dawn", characters=["Ada", "Ben"], interviews=[iv]))
    assert '<section class="monitor-setting"><h3>Setting</h3><p>a quay, before dawn</p></section>' in body
    assert ('<section class="monitor-characters"><h3>Characters</h3>'
            '<p><b>Ada</b> · <b>Ben</b></p></section>') in body
    assert body.index("monitor-setting") < body.index("monitor-characters") < body.index("monitor-interviews")


def test_piece_fields_are_read_from_the_board(make_host):
    from surfaces.inscribe_production import fixture
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    fixture.seed(group, "frame", fixture.load()["group-a"])
    body = _page(host)
    assert "<p>a quay, before dawn</p>" in body and "<p><b>Ada</b> · <b>Ben</b></p>" in body


def test_no_piece_no_sections():
    body = _html(_progress())
    assert "monitor-setting" not in body and "monitor-characters" not in body
```

- [ ] **Step 2: Run** — expect failures.

- [ ] **Step 3: Implement.** `progress.piece_fields(intents) -> dict` reads `piece_of(intents)`: `setting = ", ".join(str(v).strip() for v in (frame or {}).values() if str(v).strip())`, `characters = [c["name"] for c in cast if isinstance(c, Mapping) and isinstance(c.get("name"), str) and c["name"].strip()]`, `scenes = len(scenes list)` (used in Task 18). `GroupProgress` gains `setting: str = ""`, `characters: list = field(default_factory=list)`, `scenes: int = 0`. `_card` order (original `_dashboard_inhalt_html`): setting, characters, interviews, terms, questions. Characters are `<b>name</b>` joined by " · " (original `dd.figuren`). Words: en `setting = "Setting"`, `characters = "Characters"`; de `setting = "Setting"`, `characters = "Figuren"`; `SAME_IN_BOTH` gains `("monitor", "setting")`.

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_port.py surfaces/inscribe_production/tests/test_monitor_acceptance.py surfaces/inscribe_production/tests/test_page_text.py surfaces/inscribe_production/tests/test_progress_readers.py` — all pass.

- [ ] **Step 5: Commit** — `feat(inscribe-production): monitor card shows setting and characters`, body "Read from the piece artefact when one is on the board, in the original's order before the interviews. Story, core theme and main conflict wait on #352.", Reason line.

---

### Task 16: Questions grouped by term, numbered, with the sorting line

*Integration-heavy* (reader change; R5 must stay green).

**Files:**
- Modify: `surfaces/inscribe_production/progress.py` (`question_list`, `questions_of`, `GroupProgress.question_groups`, `GroupProgress.sorting`)
- Modify: `surfaces/inscribe_production/dashboard.py` (`_card`), `page-text.toml` (`sorting`), `tests/test_page_text.py`, `monitor.css`
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append)

```python
def _questions(groups):
    payload = {"groups": [{"heading": h, "rows": [{"id": f"{h}-{i}", "text": t, "state": s}
                                                  for i, (t, s) in enumerate(rows)]}
                          for h, rows in groups]}
    return ViewIntent(id="choices:questions", block="demo", kind="choice_list", audience="room",
                      payload=payload)


def test_while_sorting_only_kept_rows_by_term_and_the_progress_line(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(_questions([
        ("harbour", [("Who opens the gate?", "accepted"), ("Why?", "open")]),
        ("waiting", [("How long?", "edited"), ("No.", "rejected")])]))
    assert ('<section class="monitor-questions"><h3>Questions</h3>'
            '<h4 class="monitor-question-term">harbour</h4><ol><li value="1">Who opens the gate?</li></ol>'
            '<h4 class="monitor-question-term">waiting</h4><ol><li value="2">How long?</li></ol>'
            '<p class="monitor-sorting">Sorting in progress · 2 kept so far</p></section>') in _page(host)


def test_a_closed_list_has_no_progress_line_and_no_empty_heading(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(_questions([("", [("A?", "accepted"), ("B?", "rejected"), ("C?", "edited")])]))
    body = _page(host)
    assert ('<section class="monitor-questions"><h3>Questions</h3>'
            '<ol><li value="1">A?</li><li value="2">C?</li></ol></section>') in body
    assert "monitor-sorting" not in body


def test_sorting_with_nothing_kept_shows_no_questions(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(_questions([("harbour", [("Why?", "open")])]))
    assert "monitor-questions" not in _page(host)
```

- [ ] **Step 2: Run** — expect 3 failed.

- [ ] **Step 3: Implement** (original `auswahl.dashboard_fragen` + `_fragen_dashboard_html`). `progress.question_list(intents) -> dict | None`: rows of `choices:questions`; `sorting = any(row.state == "open")`; while sorting the shown rows are `accepted`/`edited` only, otherwise every non-`rejected` row; numbers run 1..n across groups in list order; groups with no shown row are dropped; `None` when nothing is shown. Shape `{"sorting": bool, "kept": int, "groups": [{"heading": str, "rows": [{"n": int, "text": str}]}]}`. `questions_of` returns the flat texts of the shown rows (so R5 and the Workbench read the same rule; the fixture's rows are all `accepted`, so R5 is unchanged). `GroupProgress` gains `question_groups: list = field(default_factory=list)`, `sorting: bool = False`, `kept: int = 0`. `_card` renders `h4.monitor-question-term` only for a non-empty heading, `<ol>` per group with `<li value="n">`, then `<p class="monitor-sorting">` while sorting. Words: en `sorting = "Sorting in progress · {kept} kept so far"`, de `sorting = "Sortierung läuft · {kept} schon behalten"`.

- [ ] **Step 4: Look:** `.monitor-question-term { font-size: var(--ct-size-xs); text-transform: uppercase; letter-spacing: .08em; color: var(--ct-muted); margin: var(--ct-space-8) 0 0; }`, `.monitor-sorting { color: var(--ct-muted); font-style: italic; font-size: var(--ct-size-sm); }`. (`letter-spacing` is not a colour, font or size literal; if the design gate disallows it, drop it.)

- [ ] **Step 5: Run** `python3 -m pytest -q surfaces/inscribe_production` — all pass; the acceptance parser still collects the questions (`li` inside `section.monitor-questions`).

- [ ] **Step 6: Commit** — `feat(inscribe-production): monitor questions by term with the sorting line`, Reason line.

---

### Task 17: "Needs attention" hint

*Integration-heavy* (`group_progress` needs the clock).

**Files:**
- Modify: `surfaces/inscribe_production/progress.py` (`group_progress(group, language="en", now=None)`, `GroupProgress.failed_recent`)
- Modify: `surfaces/inscribe_production/dashboard.py` (`_attention`, `_card`, `create_app.dashboard` passes `now=clock()`), `page-text.toml`, `tests/test_page_text.py`, `monitor.css`
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append)

```python
def test_attention_hint_names_failed_calls():
    one = _html(_progress(failed_recent=1))
    assert ('<div class="monitor-attention" role="status"><b>Needs attention</b>'
            '<ul><li>1 failed model call in the last 2 hours</li></ul></div>') in one
    assert "<li>3 failed model calls in the last 2 hours</li>" in _html(_progress(failed_recent=3))
    assert "monitor-attention" not in _html(_progress())


def test_attention_hint_sits_between_bar_and_content():
    body = _html(_progress(failed_recent=1, terms=["x"]))
    assert body.index("monitor-bar") < body.index("monitor-attention") < body.index("monitor-terms")


def test_only_failures_of_the_last_two_hours_count(make_host, monkeypatch):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    calls = [{"tool": "t", "block": "b", "ok": False, "at": NOW - 60},
             {"tool": "t", "block": "b", "ok": False, "at": NOW - 3 * 3600},
             {"tool": "t", "block": "b", "ok": True, "at": NOW - 60}]
    monkeypatch.setattr(group.runtime, "tool_calls_since", lambda t: [c for c in calls if c["at"] >= t])
    assert "<li>1 failed model call in the last 2 hours</li>" in _page(host)
```

- [ ] **Step 2: Run** — expect failures.

- [ ] **Step 3: Implement** (original `_achtung_html`, failed-calls trigger; window `VORFALL_FENSTER` = 2 h). `ATTENTION_WINDOW_S = 7200` in `progress.py`; `group_progress(..., now=None)` counts `not c["ok"] and c["at"] >= (now or time.time()) - ATTENTION_WINDOW_S` into `failed_recent: int = 0`. `_card` inserts `_attention(p, text)` right after `_bar(p)`. Words: en `attention = "Needs attention"`, `failed_one = "{count} failed model call in the last 2 hours"`, `failed_many = "{count} failed model calls in the last 2 hours"`; de `attention = "Braucht Aufmerksamkeit"`, `failed_one = "{count} fehlgeschlagener Modellaufruf in den letzten 2 Stunden"`, `failed_many = "{count} fehlgeschlagene Modellaufrufe in den letzten 2 Stunden"`. The other three triggers (incidents, cost cap, unanswered messages) are question Q5.

- [ ] **Step 4: Look:** `.monitor-attention { margin: 0 0 var(--ct-space-12); padding: var(--ct-space-8) var(--ct-space-12); border: 1px solid var(--ct-rule); border-left: var(--ct-space-4) solid var(--ct-danger); border-radius: var(--ct-radius-4); }`, `.monitor-attention b { font-size: var(--ct-size-xs); text-transform: uppercase; background: var(--ct-danger); color: var(--ct-sheet); padding: 0 var(--ct-space-8); border-radius: var(--ct-radius-4); }`, `.monitor-attention ul { margin: var(--ct-space-4) 0 0; }`.

- [ ] **Step 5: Run** `python3 -m pytest -q surfaces/inscribe_production tests/test_inscribe_production_dashboard.py` — all pass.

- [ ] **Step 6: Commit** — `feat(inscribe-production): needs-attention hint on the monitor card`, Reason line.

---

### Task 18: The Log's numbers row as in the original

*Integration-heavy* (replaces the Log content; touches Task 3's tests).

**Files:**
- Modify: `surfaces/inscribe_production/progress.py` (`GroupProgress.last_activity`, `scenes` from Task 15)
- Modify: `surfaces/inscribe_production/dashboard.py` (`_card` log)
- Modify: `surfaces/inscribe_production/page-text.toml` (add `recordings`, `none`, `status_done`, `status_running`, `summaries`, `scenes`, `last_activity`; remove `counts`, `phase_change`, `tool_ok`, `tool_failed`), `tests/test_page_text.py`
- Modify: `surfaces/inscribe_production/tests/test_monitor_times.py` (the two Log-line tests become one last-activity test), `tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append to `test_monitor_port.py`)

```python
def test_log_numbers_follow_the_original():
    iv = {"name": "Interview 1", "findings": [{"short": "x"}]}
    body = _html(_progress(interviews=[iv, iv], recording=True, scenes=3, last_activity=NOW))
    assert ('<details class="monitor-log"><summary>Log</summary><div class="monitor-numbers">'
            '<span>Recordings — done: <b>2</b>, running: <b>1</b></span>'
            '<span>Summaries: <b>2</b></span><span>Scenes: <b>3</b></span>'
            '<span>Last activity: 2026-12-07 14:05</span></div>') in body


def test_log_without_recordings_says_none():
    assert '<span>Recordings — <span class="monitor-none">none</span></span>' in _html(_progress())


def test_log_has_no_phase_change_or_tool_call_list():
    body = _html(_progress())
    assert "monitor-phase-changes" not in body and "monitor-tool-calls" not in body
    assert "monitor-counts" not in body
```

In `test_monitor_times.py` replace `test_a_phase_change_in_the_log_carries_the_date` and `test_a_tool_call_in_the_log_carries_the_date` with

```python
def test_last_activity_in_the_log_carries_the_date():
    html = dashboard.monitor_html([dataclasses.replace(_progress(), last_activity=AT)],
                                  page.page_text("en")["monitor"], "x")
    assert "<span>Last activity: 2026-12-07 14:05</span>" in html
```

(add `import dataclasses`).

- [ ] **Step 2: Run** — expect failures.

- [ ] **Step 3: Implement** (original `zahlen` block). `GroupProgress` gains `last_activity: float | None = None`; `group_progress` sets it to the newest `at` across phase changes and tool calls (None when neither exists). Recordings list: `done` = number of written-up interviews, `running` = 1 when `recording`, each as `{label}: <b>{n}</b>` joined ", ", in that order; empty → `<span class="monitor-none">{none}</span>`. Build each span as the original does: escape the word, then `.format()` with the markup (`e(text["summaries"]).format(count=f"<b>{n}</b>")`). "Last activity" uses `_date_time_text(p.last_activity, text["date_time"])` (empty when None, as the original). Remove the phase-change and tool-call lists and their four words (question Q6). Words: en `recordings = "Recordings — {list}"`, `none = "none"`, `status_done = "done"`, `status_running = "running"`, `summaries = "Summaries: {count}"`, `scenes = "Scenes: {count}"`, `last_activity = "Last activity: {time}"`; de `recordings = "Aufnahmen — {list}"`, `none = "keine"`, `status_done = "fertig"`, `status_running = "laeuft"`, `summaries = "Verdichtungen: {count}"`, `scenes = "Szenen: {count}"`, `last_activity = "zuletzt: {time}"`. `SAME_IN_BOTH` loses the removed keys.

- [ ] **Step 4: Look:** `.monitor-numbers { display: flex; flex-wrap: wrap; gap: 0 var(--ct-space-12); }`, `.monitor-numbers b { font-weight: 600; }`, `.monitor-none { font-style: italic; }`; drop the `.monitor-counts` rule if any.

- [ ] **Step 5: Run** `python3 -m pytest -q surfaces/inscribe_production tests/test_inscribe_production_dashboard.py` — all pass.

- [ ] **Step 6: Commit** — `feat(inscribe-production): the monitor Log shows the original's numbers`, body "Recordings, summaries, scenes and last activity, as in the original build; the phase-change and tool-call lists it never had are gone.", Reason line.

---

### Task 19: The Log's calls table

*Mechanical.*

**Files:**
- Modify: `surfaces/inscribe_production/progress.py` (`GroupProgress.calls_today`)
- Modify: `surfaces/inscribe_production/dashboard.py` (`_card` log), `page-text.toml` (`call_columns`, `no_calls`), `tests/test_page_text.py`
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing tests** (append)

```python
def test_calls_table_counts_today_per_tool():
    body = _html(_progress(calls_today=[{"tool": "note", "count": 2, "failed": 1}]))
    assert ('<table class="monitor-calls"><tr><th>Call</th><th>Today</th><th>Failed</th><th>Median</th></tr>'
            '<tr><td>note</td><td>2</td><td>1</td><td>—</td></tr></table></details>') in body


def test_no_calls_today():
    assert '<p class="monitor-empty">no model calls yet today</p></details>' in _html(_progress())


def test_calls_today_from_the_runtime(make_host, monkeypatch):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    day = NOW - NOW % 86400
    calls = [{"tool": "b", "block": "x", "ok": True, "at": day + 1},
             {"tool": "a", "block": "x", "ok": False, "at": NOW - 1},
             {"tool": "a", "block": "x", "ok": True, "at": day - 1}]
    monkeypatch.setattr(group.runtime, "tool_calls_since", lambda t: [c for c in calls if c["at"] >= t])
    body = _page(host)
    assert "<tr><td>a</td><td>1</td><td>1</td><td>—</td></tr><tr><td>b</td><td>1</td><td>0</td><td>—</td></tr>" in body
```

- [ ] **Step 2: Run** — expect failures.

- [ ] **Step 3: Implement** (original `_aufrufe_heute` + `aufrufe_html`). `calls_today: list = field(default_factory=list)`; `group_progress(now)` takes the calls since the start of the UTC day (`now - now % 86400`, the original's day), grouped by tool, sorted by tool name, `{"tool", "count", "failed"}`. Median is always `text["no_model"]` ("—"): the tool log has no duration (question Q6). The table follows the numbers row and any incidents (none here), inside the Log: `<table class="monitor-calls"><tr>{th…}</tr>{rows}</table>` (no thead, as the original), else `<p class="monitor-empty">{no_calls}</p>`. Words: en `call_columns = "Call|Today|Failed|Median"`, `no_calls = "no model calls yet today"`; de `call_columns = "Aufruf|heute|Fehl|Median"`, `no_calls = "heute noch keine Modellaufrufe"`.

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_port.py surfaces/inscribe_production/tests/test_page_text.py` — all pass. Reuse the `.monitor-bots` table rules for `.monitor-calls` (one selector list, tokens only).

- [ ] **Step 5: Commit** — `feat(inscribe-production): calls table in the monitor Log`, Reason line.

---

### Task 20: Bot assignment with the original's columns

*Mechanical.*

**Files:**
- Modify: `surfaces/inscribe_production/dashboard.py` (`_bots`), `page-text.toml` (`bot_columns` en/de), `tests/test_monitor_times.py` (`test_the_bot_table_carries_the_date`), `tests/test_monitor_port.py`

- [ ] **Step 1: Failing test** (append)

```python
def test_bot_table_has_the_original_columns():
    body = _html(_progress(bot={"role": "main", "model": "m-1", "last_change": None}, last_activity=NOW))
    assert ('<details class="monitor-bots"><summary>Bot assignment</summary><table>'
            '<tr><th>Bot</th><th>Group</th><th>chat_id</th><th>Last activity</th></tr>'
            '<tr><td>m-1</td><td>group-a</td><td>—</td><td>2026-12-07 14:05</td></tr></table></details>') in body
```

- [ ] **Step 2: Run** — 1 failed.

- [ ] **Step 3: Implement.** en `bot_columns = "Bot|Group|chat_id|Last activity"`, de `bot_columns = "Bot|Gruppe|chat_id|letzte Aktivität"` (original `_ZUORDNUNG_KOEPFE`). Row: Bot = `p.bot["model"] or text["no_model"]`, Group = `p.group_id`, chat_id = `text["no_model"]` ("—"; question Q7), Last activity = `_date_time_text(p.last_activity, …)`. Table without thead/tbody. In `test_monitor_times._progress` set `last_activity=AT` so `test_the_bot_table_carries_the_date` keeps its assertion.

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production tests/test_inscribe_production_dashboard.py` — all pass.

- [ ] **Step 5: Commit** — `fix(inscribe-production): bot assignment with the original's columns`, Reason line.

---

### Task 21: Ticker status line with "Next ~" and the stuck warning

*Mechanical.*

**Files:**
- Modify: `surfaces/inscribe_production/dashboard.py` (`TICKER_INTERVAL_MIN = 10`, `TICKER_STALE_MIN = 15`, `_ticker_status`, `ticker_html`), `page-text.toml` (`next_update`, `stuck`), `tests/test_page_text.py`, `monitor.css`
- Modify: `surfaces/inscribe_production/tests/test_monitor_ticker.py` (two existing status tests change, four new), `tests/test_design_gate.py` (row `"p.ticker-status"` → `"div.ticker-status"`)

- [ ] **Step 1: Failing tests** (append to `test_monitor_ticker.py`; replace the bodies of `test_the_status_line_names_the_newest_entry`, `test_a_note_written_this_minute_is_just_now` and `test_no_status_line_when_the_newest_has_no_time` as shown)

```python
def test_the_status_line_names_the_newest_entry(make_host):
    assert ('<div class="ticker-status"><span>Last update: 14:01 (4 min ago)</span>'
            '<span>Next ~14:11</span></div>') in _ticker(_interleaved(make_host))


def test_a_note_written_this_minute_is_just_now(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "fresh", 0)
    assert "<span>Last update: 14:05 (just now)</span>" in _ticker(host)


def test_the_status_warns_when_the_ticker_is_stuck(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "old", 16)
    assert ('<span>Next ~14:00</span><span class="ticker-stale">⚠ Ticker stuck for 16 min</span>'
            '</div>') in _ticker(host)


def test_fifteen_minutes_is_not_stuck(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "old", 15)
    assert "ticker-stale" not in _ticker(host)


def test_an_untimed_newest_still_has_a_status_line(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "untimed")
    assert '<div class="ticker-status"><span>Last update: — ()</span><span>Next ~—</span></div>' in _ticker(host)
```

Delete `test_no_status_line_when_the_newest_has_no_time` (the original always shows the line).

- [ ] **Step 2: Run** — expect failures.

- [ ] **Step 3: Implement** (original `_ticker_status_html`). `<div class="ticker-status">` with `<span>{last_update}</span><span>{next_update}</span>` and, when the newest entry's age in minutes is greater than `TICKER_STALE_MIN`, `<span class="ticker-stale">{stuck}</span>`. Next = newest time + `TICKER_INTERVAL_MIN` minutes as `%H:%M`, "—" when untimed; untimed newest gives time "—" and age "" (the original's values). Words: en `next_update = "Next ~{time}"`, `stuck = "⚠ Ticker stuck for {minutes} min"`; de `next_update = "Nächstes ~{time}"`, `stuck = "⚠ Ticker steht seit {minutes} min"`. Update `ticker_html`'s docstring (the "not shown" sentence goes). Question Q8 covers the writer interval.

- [ ] **Step 4: Look:** `.ticker-status { display: flex; flex-wrap: wrap; gap: var(--ct-space-4) var(--ct-space-16); color: var(--ct-muted); font-size: var(--ct-size-sm); margin: 0 0 var(--ct-space-16); }`, `.ticker-stale { color: var(--ct-warn); font-weight: 600; }`.

- [ ] **Step 5: Run** `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_ticker.py surfaces/inscribe_production/tests/test_design_gate.py surfaces/inscribe_production/tests/test_page_text.py` — all pass.

- [ ] **Step 6: Commit** — `feat(inscribe-production): ticker status with next update and stuck warning`, Reason line.

---

### Task 22: Ticker entries with the original's head, content list and tech light

*Integration-heavy* (changes the entry markup several tests and the design gate read).

**Files:**
- Modify: `surfaces/inscribe_production/dashboard.py` (`TickerEntry.tech`, `ticker_entries`, `_ticker_head`, `_ticker_content`, `_ticker_tech`, `ticker_html`), `page-text.toml` (`tech_ok`, `tech_suspect`), `tests/test_page_text.py`, `monitor.css`
- Modify: `surfaces/inscribe_production/tests/test_monitor_ticker.py` (`HEAD`, `SPAN`, group tests), `tests/test_inscribe_production_dashboard.py:129` only if the class strings change (they do not)

- [ ] **Step 1: Failing tests** (append; and replace the group tests as shown)

```python
CONTENT_GROUP = re.compile(r'<div class="ticker-content"><h3>(.*?)</h3>')


def test_each_head_carries_its_own_group(make_host):          # replaces the old body
    assert CONTENT_GROUP.findall(_ticker(_interleaved(make_host))) == ["group-a", "group-b", "group-a"]


def test_the_head_is_time_and_age_only(make_host):
    body = _ticker(_interleaved(make_host))
    assert ('<article class="ticker-new"><div class="ticker-head"><span class="ticker-time">14:01</span> '
            '<span class="ticker-age">4 min ago</span></div>') in body
    assert "ticker-group" not in body


def test_entries_sit_in_one_list(make_host):
    body = _ticker(_interleaved(make_host))
    assert body.count('<div class="ticker-list">') == 1


def test_note_lines_become_a_list_under_the_group(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "• first\n\n• second", 4)
    assert ('<div class="ticker-content"><h3>group-a</h3><ul><li>first</li><li>second</li></ul></div>'
            in _ticker(host))


def test_tech_lines_fold_into_a_traffic_light(make_host):
    host, a, _ = _groups(make_host)
    a.runtime.intents.put(ViewIntent(id="note:1", block="demo", kind="prompt", audience="operator",
                                     payload={"text": "x", "at": NOW - 60,
                                              "tech": "⚠ mic 2 silent\nrecorder ok"}))
    assert ('<details class="ticker-tech"><summary class="ticker-tech-suspect">● Tech: suspicion (1)</summary>'
            '<ul><li class="ticker-warning">⚠ mic 2 silent</li><li>recorder ok</li></ul></details>'
            in _ticker(host))


def test_empty_tech_is_all_clear(make_host):
    host, a, _ = _groups(make_host)
    a.runtime.intents.put(ViewIntent(id="note:1", block="demo", kind="prompt", audience="operator",
                                     payload={"text": "x", "at": NOW - 60, "tech": ""}))
    assert ('<summary class="ticker-tech-ok">● Tech: all clear</summary>'
            '<ul><li>● Tech: all clear</li></ul>') in _ticker(host)


def test_no_tech_block_without_tech(make_host):
    assert "ticker-tech" not in _ticker(_interleaved(make_host))
```

Also: `HEAD = re.compile(r'class="ticker-head">(.*?)</(?:div|summary)>', re.S)`, `SPAN = re.compile(r'<span class="ticker-(time|age)">(.*?)</span>')`; in `test_a_note_without_time_comes_last_and_shows_a_dash` expect `{"time": "14:03", "age": "2 min ago"}` and `{"time": "—", "age": ""}` and add `assert CONTENT_GROUP.findall(body) == ["group-b", "group-a"]` (`body = _ticker(host)`); in `test_the_fixture_ticker_shows_two_groups_in_the_older_rows` compare `CONTENT_GROUP.findall(_ticker(host))`.

- [ ] **Step 2: Run** — expect failures.

- [ ] **Step 3: Implement** (original `_ticker_eintrag_html`, `_ticker_inhalt_html`, `_ticker_technik_html`). `TickerEntry` gains `tech: str | None = None` (`payload["tech"]` when it is a string). Head: `<span class="ticker-time">{time or "—"}</span> <span class="ticker-age">{age or ""}</span>`. Content: translated text split into lines, each stripped, leading "•" removed, empty lines dropped → `<div class="ticker-content"><h3>{group}</h3><ul>{li…}</ul></div>`; no line → `<div class="ticker-content"><h3>{group}</h3><p class="monitor-empty">–</p></div>` (en dash, as the original). Tech (only when `tech is not None`): lines stripped and non-empty; `count` = lines starting "⚠"; summary class `ticker-tech-suspect` + `tech_suspect.format(count=…)` or `ticker-tech-ok` + `tech_ok`; `li.ticker-warning` for "⚠" lines; no lines → one `<li>{label}</li>`; never `open`. Newest: `<article class="ticker-new"><div class="ticker-head">…</div>{content}{tech}</article>`; older: `<details class="ticker-old" data-key="…"><summary class="ticker-head">…</summary>{content}{tech}</details>`; all inside `<div class="ticker-list">` after the status line. Words: en `tech_ok = "● Tech: all clear"`, `tech_suspect = "● Tech: suspicion ({count})"`; de `tech_ok = "● Technik unauffällig"`, `tech_suspect = "● Technik: Verdacht ({count})"`. Question Q9 covers one entry per note.

- [ ] **Step 4: Look** (tokens only; the original: list text larger, every entry a box, newest larger, older dimmed): `.ticker-list { font-size: var(--ct-size-lg); }`, `.ticker-new, .ticker-old { display: block; margin-bottom: var(--ct-space-12); padding: var(--ct-space-12) var(--ct-space-16); border: 1px solid var(--ct-rule); border-radius: var(--ct-radius-8); background: var(--ct-sheet); }`, `.ticker-new { border-left: var(--ct-space-4) solid var(--ct-accent); }`, `.ticker-old { color: var(--ct-muted); font-size: var(--ct-size-md); }`, `.ticker-old summary, .ticker-tech summary { cursor: pointer; }`, `.ticker-content h3 { margin: var(--ct-space-8) 0 var(--ct-space-4); font-size: var(--ct-size-xs); text-transform: uppercase; color: var(--ct-muted); }`, `.ticker-content h3:first-child { margin-top: 0; }`, `.ticker-tech summary { list-style: none; font-weight: 600; }`, `.ticker-tech summary::-webkit-details-marker { display: none; }`, `.ticker-tech-ok { color: var(--ct-ok); }`, `.ticker-tech-suspect { color: var(--ct-warn); }`, `.ticker-warning { color: var(--ct-danger); }`. Replace the old `.ticker-new`, `.ticker-old`, `.ticker-head`, `.ticker-age, .ticker-group` rules.

- [ ] **Step 5: Run** `python3 -m pytest -q surfaces/inscribe_production tests/test_inscribe_production_dashboard.py` — all pass (chromium tests included where chromium is present).

- [ ] **Step 6: Commit** — `feat(inscribe-production): ticker entries as in the original build`, body "Head is time and age; the note's lines are a list under its group heading; an optional tech field becomes the original's traffic light.", Reason line.

---

### Task 23: The monitor's soft reload is the original script

*Integration-heavy* (chromium).

**Files:**
- Modify: `surfaces/inscribe_production/monitor.js`
- Create: `surfaces/inscribe_production/tests/test_monitor_reload_chromium.py`

- [ ] **Step 1: Failing tests**

```python
# CoThinker — InScribe production monitor: the original's soft reload
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: like the original build's reload script, the monitor swaps
<body> only when the fetched page changed, and keeps the scroll position.

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_reload_chromium.py
"""
from __future__ import annotations

import time

from surfaces.inscribe_production import dashboard

NOW = time.mktime((2026, 12, 7, 14, 5, 0, 0, 0, -1))


def _serve(make_host, monkeypatch, clock, groups=1):
    from surfaces.contract.check import _ServerThread
    monkeypatch.setattr(dashboard, "MONITOR_RELOAD_MS", 300)
    host = make_host()
    for n in range(groups):
        host.start_group(f"group-{n}", f"tok-{n}", language="en")
    server = _ServerThread(dashboard.create_app(host, clock=lambda: clock[0]))
    return server, server.start()


def test_an_unchanged_page_is_not_swapped(chromium, make_host, monkeypatch):
    server, base = _serve(make_host, monkeypatch, [NOW])
    page = chromium.new_page(viewport={"width": 1280, "height": 800})
    try:
        page.goto(f"{base}/dashboard/operator-token")
        page.evaluate("() => { document.querySelector('.monitor-card').dataset.probe = '1'; }")
        page.wait_for_timeout(1200)
        assert page.evaluate("() => document.querySelector('.monitor-card').dataset.probe") == "1"
    finally:
        page.close()
        server.stop()


def test_a_changed_page_keeps_scroll_and_the_open_log(chromium, make_host, monkeypatch):
    clock = [NOW]
    server, base = _serve(make_host, monkeypatch, clock, groups=8)
    page = chromium.new_page(viewport={"width": 390, "height": 600})
    try:
        page.goto(f"{base}/dashboard/operator-token")
        page.click("details.monitor-log > summary")
        page.evaluate("() => window.scrollTo(0, 400)")
        clock[0] = NOW + 60
        page.wait_for_function("() => document.querySelector('h1').textContent.includes('14:06')", timeout=5000)
        assert page.evaluate("() => window.scrollY") == 400
        assert page.evaluate("() => document.querySelector('details.monitor-log').open")
    finally:
        page.close()
        server.stop()
```

- [ ] **Step 2: Run** — the first test fails (the current script swaps on every tick), the second may fail on scroll.

- [ ] **Step 3: Port the original reload script** into `monitor.js` (keep the file header comment, say "the original build's reload script"): interval from `data-reload-ms`; `open()` collects `details[open] > summary` text (trimmed) — keep the `data-key` preference of `keyOf` until Task 24 decides; `restore(state)` reopens; `editing()` returns true when the focus is inside `.field` or a `.field[data-dirty="1"]` exists (the original's guard, renamed to English; the monitor has no such fields today); `last = document.body.innerHTML`, `running` guard; each tick returns early when `running || document.hidden || editing()`; `fetch(location.href, {cache: 'no-store', headers: {'X-Reload': '1'}})`; parse; if the new body equals `last`, do nothing; else remember open details and `scrollY`, swap, restore, `scrollTo(0, y)`, `last = new`; `.finally` clears `running`. Question Q11 covers summary-text matching.

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_reload_chromium.py surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py` — both pass.

- [ ] **Step 5: Commit** — `fix(inscribe-production): monitor soft reload is the original build's script`, body "Swaps only on change, skips hidden tabs and overlapping fetches, keeps the scroll position.", Reason line.

---

### Task 24: The ticker reloads fully every 60 s (gated on Q10)

*Integration-heavy.* Start only once the maintainer has answered Q10; if the maintainer keeps the soft reload, skip this task and record the difference in the comparison file.

**Files:**
- Modify: `surfaces/inscribe_production/dashboard.py` (`_shell(..., script=None)`, `ticker_html`, `TICKER_RELOAD_MS` removed or kept as `TICKER_RELOAD_MS = 60_000` used in the script)
- Modify: `surfaces/inscribe_production/monitor.js` (drop the `data-key` branch)
- Delete: `surfaces/inscribe_production/tests/test_ticker_reopen_chromium.py`
- Modify: `surfaces/inscribe_production/tests/test_monitor_ticker.py` (`test_older_entries_carry_a_stable_key` replaced)

- [ ] **Step 1: Failing test** (replaces `test_older_entries_carry_a_stable_key`)

```python
def test_the_ticker_reloads_fully_every_minute(make_host):
    body = _ticker(_interleaved(make_host))
    assert "<script>setInterval(function () { location.reload(); }, 60000);</script>" in body
    assert "data-key" not in body and "data-reload-ms" not in body
```

- [ ] **Step 2: Run** — 1 failed.

- [ ] **Step 3: Implement** (original `_TICKER_JS`, `nachladen=False`). `_shell` takes `script: str | None`; the monitor passes `monitor.js` and `data-reload-ms`, the ticker passes exactly `setInterval(function () { location.reload(); }, 60000);` and no `data-reload-ms`. Remove `data-key` from `details.ticker-old` and the `key` field from `TickerEntry` (update `test_entries_are_ordered_by_their_time_not_by_group` to compare `(x.group_id, x.text)`). `monitor.js` matches by summary text only.

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production tests/test_inscribe_production_dashboard.py` — all pass.

- [ ] **Step 5: Commit** — `fix(inscribe-production): ticker reloads fully every minute as in the original build`, Reason line.

---

### Task 25: Card text in the operator language (gated on Q12)

*Integration-heavy.* Start only once the maintainer has answered Q12 (model calls in the request path, or a cache-only lookup added to `blocks/translation` first).

**Files:**
- Modify: `surfaces/inscribe_production/dashboard.py` (`monitor_html(..., translate=None)`, `_card`, `create_app.dashboard`)
- Modify: `surfaces/inscribe_production/tests/test_monitor_port.py`

- [ ] **Step 1: Failing test** (append)

```python
class _FixedLlm:
    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def complete(self, system, user, *, timeout_s=60):
        self.calls += 1
        return self.reply


def test_card_terms_follow_the_operator_language(make_host, tmp_path):
    from shared.modules import StateStore
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="de")
    group.runtime.intents.put(ViewIntent(id="terms:board", block="demo", kind="choice_list",
                                         audience="room", payload={"terms": [{"term": "Hafen"}]}))
    app = dashboard.create_app(host, operator_language="en", llm=_FixedLlm("harbour"),
                               state=StateStore(tmp_path / ".dashboard"), clock=lambda: NOW)
    body = TestClient(app).get("/dashboard/operator-token").text
    assert '<section class="monitor-terms"><h3>Terms</h3><p>harbour</p></section>' in body
```

- [ ] **Step 2: Run** — 1 failed.

- [ ] **Step 3: Implement** (original `uebersetzung.englisch` + `_en_oder_original`): `monitor_html` takes `translate: Callable[[str], str] | None`; `_card` passes every free text through it — setting, character names, interview short forms, terms, question headings and questions (labels, numbers and times stay). `create_app.dashboard` passes the same `translate` the ticker uses. If Q12 brings a cache-only lookup, an untranslated text is shown as is inside `<span class="monitor-pending">` (`.monitor-pending { font-style: italic; color: var(--ct-muted); }`), as the original marked it.

- [ ] **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production tests/test_inscribe_production_dashboard.py` — all pass.

- [ ] **Step 5: Commit** — `feat(inscribe-production): monitor card text in the operator language`, Reason line.

---

### Task 26: Design gate shows the new elements; side-by-side sheets; comparison file

*Integration-heavy.* Needs Q13 answered for the original-side renders.

**Files:**
- Modify (additive): `surfaces/inscribe_production/fixtures/progress.toml` (`["group-b"] recording = true`; `["group-a"] note_tech = ["", "⚠ mic 2 silent"]`)
- Modify: `surfaces/inscribe_production/fixture.py` (`seed` puts the `interview-round` recording status from the interviews phase on when `recording`; `seed_notes(..., tech=())` writes `payload["tech"]` for a non-empty entry)
- Modify: `surfaces/inscribe_production/design_gate.py` (ticker branch passes `tech`)
- Modify: `surfaces/inscribe_production/tests/test_design_gate.py` (rows `("dashboard-interviews", "span.monitor-badge")`, `("dashboard-ticker", "details.ticker-tech")`), `tests/test_fixture.py` (the new keys)
- Modify: `docs/superpowers/specs/2026-12-07-inscribe-production-monitor-gaps-comparison.md`

- [ ] **Step 1: Failing tests:** the two gate rows above, plus in `test_fixture.py`

```python
def test_fixture_marks_group_b_recording_from_the_interviews_phase(make_host):
    from surfaces.inscribe_production import fixture, progress
    host = make_host()
    group = host.start_group("group-b", "tok-b", language="en")
    data = fixture.load()["group-b"]
    fixture.seed(group, "questions", data)
    assert not progress.is_recording(progress.room_intents(group))
    fixture.seed(group, "interviews", data)
    assert progress.is_recording(progress.room_intents(group))
```

- [ ] **Step 2: Run** — expect failures. **Step 3: Implement** the fixture and gate changes (additive only, no reformatting). **Step 4: Run** `python3 -m pytest -q surfaces/inscribe_production` — all pass.

- [ ] **Step 5: Renders.** As Task 7 Steps 1-2 into `<render-dir>/laptop` and `<render-dir>/mobile` (1280 and 390 px). For each state build one side-by-side sheet (original render | new render, same phase, same tab, 390 and 1280 px) and attach the sheets to issue #359 (never commit a render or a sheet).

- [ ] **Step 6: Comparison file.** Rewrite the per-element table of the comparison file so that every row of the gap list above reads "same" or names its question; the "not ported" rows go.

- [ ] **Step 7: Commit** — `test(inscribe-production): design gate shows the ported monitor and ticker elements` (fixture, gate, tests) and separately `docs(inscribe-production): comparison after the 1:1 port`, each with the Reason line.

---

### Task 27: Final verification after the port

*Mechanical.*

- [ ] **Step 1:** `python3 -m pytest -q surfaces/inscribe_production` — exit 0.
- [ ] **Step 2:** `python3 -m pytest -q tests/test_inscribe_production_dashboard.py` — exit 0.
- [ ] **Step 3:** `python3 -m pytest -q` — exit 0 (root suite; `stt/` untouched, so its suite is not needed).
- [ ] **Step 4:** `grep -nE "#[0-9a-fA-F]{3,8}\b" surfaces/inscribe_production/monitor.css` — no output.
- [ ] **Step 5:** `python3 tools/publish_check.py` — exit 0.
- [ ] **Step 6:** PR body: "Closes #359", the comparison file, the answered questions and every remaining deliberate difference.

### Deliberate differences / QUESTIONS FOR THE MAINTAINER

Deliberate differences kept (no visible effect beyond the look):
- Class names are English (`monitor-*`, `ticker-*`); the card uses `section`/`h3` where the original used `dt`/`dd`, and the act bar is `ol`/`li` where the original used `i` segments.
- No "Ticker off." state and the Ticker link is always shown: the ticker here is always available behind the operator token (the original showed both only when a ticker file was configured).
- Calls are counted per UTC day, as in the original.
- The German date format keeps the original's trailing " · " ("Stand 07.12.2026 14:05 · ").

QUESTIONS FOR THE MAINTAINER:
- **Q1** Page titles: "CoThinker — Dashboard" / "CoThinker — Ticker" in place of the original product name. OK?
- **Q2** Title link (Task 13): the monitor shows each group's link token in its card link, as the original did behind its dashboard token; the base is a new `create_app(group_base=…)` option, default same-origin `/g/<token>`. OK?
- **Q3** Story, core theme, main conflict and the theme as card title have no field in the piece payload yet. Name the keys in #352 and port them there, or now?
- **Q4** Question origin marks ("own"/"AI") and the "previous list" shown while nothing is kept: choice-list rows carry no origin and the board has no previous list. Add `origin` to the choice-list row payload (a block change), or leave both out?
- **Q5** Attention hint: only "failed model calls in the last 2 hours" has a source (failed tool calls). Incidents, the daily cost cap and unanswered messages have none. Leave them out?
- **Q6** Log: recordings are derived (done = written-up interviews, running = interview mode); "Questions kept: own/AI" stays hidden (no origin, as the original hid it without data); incidents are never shown; the calls table counts tool calls and its Median is always "—" (the tool log has no duration). The phase-change and tool-call lists (not in the original) are removed. OK, or keep the two lists?
- **Q7** Bot assignment: "Bot" shows the model, "chat_id" has no equivalent and shows "—". Keep the column with "—", or fill it with something else?
- **Q8** "Next ~HH:MM" and "Ticker stuck" use the original's fixed 10/15 minutes against the newest note's time; `main` has no periodic note writer yet. OK?
- **Q9** The original's entry was one writer run with lines grouped under group headings; here one entry is one note with its group heading. Merge notes with the same time into one entry instead?
- **Q10** Ticker reload: the original reloaded fully every 60 s, which closes opened entries; Task 5 keeps them open. Port 1:1 (Task 24, reverts Task 5) or keep the soft reload?
- **Q11** Monitor reload reopens details by summary text, so opening one card's Log reopens every card's Log after a change (original behaviour). Keep 1:1?
- **Q12** Card translation (Task 25): the original read a translation cache only and marked untranslated text; `blocks/translation` has no cache-only lookup, so the port would call the model in the request path on a cache miss. Allow that, or add a cache-only lookup to the block first?
- **Q13** The side-by-side sheets need the original's renders per state at 390 and 1280 px; the earlier comparison had none. Where do they come from (for example, the original build run locally on equivalent example data)?

ANSWERS (maintainer):
- **Q1** Answered: keep "CoThinker — Dashboard" / "CoThinker — Ticker"; the original build's titles name its product.
- **Q9** Answered: one entry per note, never merged by time (the original build never merges either).
- **Q10** Answered: port 1:1, a full page reload every 60 s (Task 24).
- **Q11** Answered: keep 1:1, open details are matched by summary text.
- **Q12** Answered: cache-only lookup in the page request; a background filler started with the dashboard app fills the cache (Task 25).
