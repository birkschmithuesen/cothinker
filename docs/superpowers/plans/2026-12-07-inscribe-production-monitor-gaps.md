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
