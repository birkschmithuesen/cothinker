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
HEAD = re.compile(r'class="ticker-head">(.*?)</(?:div|summary)>', re.S)
SPAN = re.compile(r'<span class="ticker-(time|age)">(.*?)</span>')
CONTENT_GROUP = re.compile(r'<div class="ticker-content"><h3>(.*?)</h3>')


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
    assert CONTENT_GROUP.findall(_ticker(_interleaved(make_host))) == ["group-a", "group-b", "group-a"]


def test_the_head_is_time_and_age_only(make_host):
    body = _ticker(_interleaved(make_host))
    assert ('<article class="ticker-new"><div class="ticker-head"><span class="ticker-time">14:01</span> '
            '<span class="ticker-age">4 min ago</span></div>') in body
    assert 'class="ticker-group"' not in body


def test_entries_sit_in_one_list(make_host):
    body = _ticker(_interleaved(make_host))
    assert body.count('<div class="ticker-list">') == 1


def test_note_lines_become_a_list_under_the_group(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "\u2022 first\n\n\u2022 second", 4)
    assert ('<div class="ticker-content"><h3>group-a</h3><ul><li>first</li><li>second</li></ul></div>'
            in _ticker(host))


def test_a_note_with_no_line_shows_an_en_dash(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "\u2022\n \u2022 ", 4)
    assert '<h3>group-a</h3><p class="monitor-empty">\u2013</p>' in _ticker(host)


def _tech(group, tech):
    group.runtime.intents.put(ViewIntent(id="note:1", block="demo", kind="prompt", audience="operator",
                                         payload={"text": "x", "at": NOW - 60, "tech": tech}))


def test_tech_lines_fold_into_a_traffic_light(make_host):
    host, a, _ = _groups(make_host)
    _tech(a, "\u26a0 mic 2 silent\nrecorder ok")
    assert ('<details class="ticker-tech" data-key="group-a/note:1/tech"><summary class="ticker-tech-suspect">\u25cf Tech: suspicion (1)</summary>'
            '<ul><li class="ticker-warning">\u26a0 mic 2 silent</li><li>recorder ok</li></ul></details>'
            in _ticker(host))


def test_each_tech_light_has_its_own_key_also_when_merged(make_host):
    host, a, b = _groups(make_host)
    for group, note_id in ((a, "note:1"), (b, "note:2"), (a, "note:3")):
        at = NOW - (60 if note_id == "note:3" else 600)
        group.runtime.intents.put(ViewIntent(id=note_id, block="demo", kind="prompt", audience="operator",
                                             payload={"text": "x", "at": at, "tech": "recorder ok"}))
    b.runtime.intents.put(ViewIntent(id="note:4", block="demo", kind="prompt", audience="operator",
                                     payload={"text": "y", "at": NOW - 600, "tech": "mic <b>"}))
    keys = re.findall(r'<details class="ticker-tech" data-key="([^"]*)">', _ticker(host))
    assert sorted(keys) == ["group-a/note:1/tech", "group-a/note:3/tech",
                            "group-b/note:2/tech", "group-b/note:4/tech"]


def test_empty_tech_is_all_clear(make_host):
    host, a, _ = _groups(make_host)
    _tech(a, "")
    assert ('<summary class="ticker-tech-ok">\u25cf Tech: all clear</summary>'
            '<ul><li>\u25cf Tech: all clear</li></ul>') in _ticker(host)


def test_tech_text_is_escaped(make_host):
    host, a, _ = _groups(make_host)
    _tech(a, "<script>x</script>")
    assert "<script>x</script>" not in _ticker(host)


def test_no_tech_block_without_tech(make_host):
    assert 'class="ticker-tech"' not in _ticker(_interleaved(make_host))


def test_notes_with_the_same_time_are_one_entry(make_host):
    host, a, b = _groups(make_host)
    _note(a, "note:1", "from a", 4)
    _note(b, "note:1", "from b", 4)
    body = _ticker(host)
    assert body.count('<article class="ticker-new">') == 1 and 'class="ticker-old"' not in body
    assert sorted(CONTENT_GROUP.findall(body)) == ["group-a", "group-b"]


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
    assert ('<div class="ticker-status"><span>Last update: 14:01 (4 min ago)</span>'
            '<span>Next ~14:11</span></div>') in _ticker(_interleaved(make_host))


def test_a_note_written_this_minute_is_just_now(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "fresh", 0)
    assert "<span>Last update: 14:05 (just now)</span>" in _ticker(host)


def test_the_status_warns_when_the_ticker_is_stuck(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "old", 16)
    assert ('<span>Next ~13:59</span><span class="ticker-stale">\u26a0 Ticker stuck for 16 min</span>'
            '</div>') in _ticker(host)


def test_fifteen_minutes_is_not_stuck(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "old", 15)
    assert "class=\"ticker-stale\"" not in _ticker(host)


def test_an_untimed_newest_still_has_a_status_line(make_host):
    host, a, _ = _groups(make_host)
    _note(a, "note:1", "untimed")
    assert '<div class="ticker-status"><span>Last update: \u2014 ()</span><span>Next ~\u2014</span></div>' in _ticker(host)


def test_a_note_without_time_comes_last_and_shows_a_dash(make_host):
    host, a, b = _groups(make_host)
    _note(a, "note:1", "untimed")
    _note(b, "note:1", "timed", 2)
    body = _ticker(host)
    heads = _heads(body)
    assert heads[0] == {"time": "14:03", "age": "2 min ago"}
    assert heads[1] == {"time": "—", "age": ""}
    assert CONTENT_GROUP.findall(body) == ["group-b", "group-a"]


def test_seeded_notes_carry_their_time(make_host):
    from surfaces.inscribe_production import fixture
    host, a, _ = _groups(make_host)
    fixture.seed_notes(a, ["one", "two"], ages_min=[14, 4], now=NOW)
    at = {i.id: i.payload[dashboard.NOTE_AT] for i in a.runtime.intents.current()
          if i.id.startswith("note:")}
    assert at == {"note:1": NOW - 14 * 60, "note:2": NOW - 4 * 60}


def test_the_fixture_ticker_shows_two_groups_in_the_older_rows(make_host):
    from surfaces.inscribe_production import fixture
    host, a, b = _groups(make_host)
    data = fixture.load()
    for group in (a, b):
        fixture.seed_notes(group, data[group.group_id]["notes"],
                           ages_min=data[group.group_id]["note_ages_min"], now=NOW)
    assert CONTENT_GROUP.findall(_ticker(host)) == ["group-a", "group-b", "group-a"]


def test_a_malformed_note_time_is_treated_as_untimed(make_host):
    host, a, b = _groups(make_host)
    for n, bad in enumerate((float("nan"), float("inf"), -float("inf"), 1e20, -1.0), 1):
        a.runtime.intents.put(ViewIntent(id=f"note:{n}", block="demo", kind="prompt",
                                         audience="operator", payload={"text": f"bad {n}", "at": bad}))
    _note(b, "note:1", "timed", 2)
    client = TestClient(dashboard.create_app(host, clock=lambda: NOW))
    response = client.get("/dashboard/operator-token/ticker")
    assert response.status_code == 200
    heads = _heads(response.text)
    assert heads[0] == {"time": "14:03", "age": "2 min ago"}
    assert all(h["time"] == "—" for h in heads[1:]) and len(heads) == 6


def test_seed_notes_rejects_ages_of_the_wrong_length(make_host):
    import pytest
    from surfaces.inscribe_production import fixture
    host, a, _ = _groups(make_host)
    with pytest.raises(ValueError, match="ages_min"):
        fixture.seed_notes(a, ["one", "two"], ages_min=[5], now=NOW)
