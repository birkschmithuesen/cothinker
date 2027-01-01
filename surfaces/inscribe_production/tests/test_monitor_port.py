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

import logging
import threading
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


def test_no_groups_uses_the_original_sentence_and_keeps_the_bot_table(make_host):
    body = _page(make_host())
    assert '<p class="monitor-empty">No group has written yet.</p>' in body
    assert body.count('<details class="monitor-bots">') == 1


def test_root_answers_404(make_host):
    assert TestClient(dashboard.create_app(make_host())).get("/").status_code == 404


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


def test_interview_mode_badge_while_recording():
    body = _html(_progress(recording=True))
    assert ('<div class="monitor-head"><h2>group-a</h2>'
            '<span class="monitor-badge">Interview mode</span></div>') in body


def test_no_badge_otherwise():
    assert '<span class="monitor-badge">' not in _html(_progress())


def test_recording_is_read_from_the_board(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(ViewIntent(id="interview-round:status", block="interview-round",
                                         kind="status", audience="room",
                                         payload={"interview:recording": True}))
    assert '<span class="monitor-badge">Interview mode</span>' in _page(host)


def test_card_title_links_to_the_group_page(make_host):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    assert '<h2><a href="/g/tok-a/">group-a</a></h2>' in _page(host)


def test_group_base_prefixes_the_link(make_host):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    app = dashboard.create_app(host, clock=lambda: NOW, group_base="https://example.test/p")
    body = TestClient(app).get("/dashboard/operator-token").text
    assert '<h2><a href="https://example.test/p/g/tok-a/">group-a</a></h2>' in body


def test_group_base_trailing_slash_is_normalized(make_host):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    app = dashboard.create_app(host, clock=lambda: NOW, group_base="https://x/p/")
    body = TestClient(app).get("/dashboard/operator-token").text
    assert '<a href="https://x/p/g/tok-a/">' in body


def test_token_is_escaped_in_the_href(make_host):
    host = make_host()
    host.start_group("group-a", 'to"k', language="en")
    body = _page(host)
    assert 'href="/g/to&quot;k/"' in body
    assert 'to"k' not in body


def test_no_link_without_a_token():
    assert "<h2>group-a</h2>" in _html(_progress())


def test_interview_line_shows_every_short_form():
    iv = {"name": "Interview 1", "findings": [{"short": s} for s in ("a", "b", "c", "d")]}
    assert "<li><b>Interview 1</b> a · b · c · d</li>" in _html(_progress(interviews=[iv]))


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


def _piece(frame, cast=()):
    return ViewIntent(id="piece:main", block="piece_model", kind="artefact", audience="room",
                      payload={"frame": frame, "cast": [{"name": n} for n in cast], "scenes": []})


def test_piece_fields_read_story_theme_conflict_and_title_and_setting_only_from_frame_setting():
    from surfaces.inscribe_production import progress
    fields = progress.piece_fields([_piece({
        "title": "Tide", "setting": "a quay", "story": "A ferry fails.", "core_theme": "trust",
        "main_conflict": "stay or leave", "format": "radio play"})])
    assert fields["setting"] == "a quay"
    assert (fields["title"], fields["story"], fields["core_theme"], fields["main_conflict"]) == (
        "Tide", "A ferry fails.", "trust", "stay or leave")


def test_piece_fields_leave_unset_frame_keys_empty():
    from surfaces.inscribe_production import progress
    fields = progress.piece_fields([_piece({"format": "radio play", "story": "  "})])
    assert (fields["setting"], fields["title"], fields["story"],
            fields["core_theme"], fields["main_conflict"]) == ("",) * 5


def test_entry_shows_each_set_field_and_only_those():
    body = _html(_progress(title="Tide", story="A ferry fails.", core_theme="trust"))
    assert '<span class="monitor-piece-title">Tide</span>' in body
    assert '<section class="monitor-story"><h3>Story</h3><p>A ferry fails.</p></section>' in body
    assert '<section class="monitor-core-theme"><h3>Core theme</h3><p>trust</p></section>' in body
    assert "monitor-main-conflict" not in body and "monitor-setting" not in body


def test_entry_shows_the_main_conflict_and_no_title_when_unset():
    body = _html(_progress(main_conflict="stay or leave"))
    assert '<section class="monitor-main-conflict"><h3>Main conflict</h3><p>stay or leave</p></section>' in body
    assert "monitor-piece-title" not in body


def test_seeded_board_piece_shows_the_new_fields(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(_piece({"title": "Tide", "story": "A ferry fails.", "format": "x"}))
    body = _page(host)
    assert "<p>A ferry fails.</p>" in body and "Tide" in body
    assert "monitor-core-theme" not in body and "monitor-main-conflict" not in body


def test_no_piece_no_sections():
    body = _html(_progress())
    assert "monitor-setting" not in body and "monitor-characters" not in body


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
    assert "class=\"monitor-sorting\"" not in body


def test_sorting_with_nothing_kept_shows_no_questions(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(_questions([("harbour", [("Why?", "open")])]))
    assert "monitor-questions" not in _page(host)


def test_malformed_question_data_does_not_break_the_page(make_host):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(ViewIntent(id="choices:questions", block="demo", kind="choice_list",
                                         audience="room",
                                         payload={"groups": [None, {"heading": 5, "rows": [None, {"text": 3}]},
                                                             {"heading": "<b>", "rows": [{"text": "<i>?", "state": "accepted"}]}]}))
    body = _page(host)
    assert '<h4 class="monitor-question-term">&lt;b&gt;</h4>' in body
    assert "<li value=\"1\">&lt;i&gt;?</li>" in body


def test_attention_hint_names_failed_calls():
    one = _html(_progress(failed_recent=1))
    assert ('<div class="monitor-attention" role="status"><b>Needs attention</b>'
            '<ul><li>1 failed model call in the last 2 hours</li></ul></div>') in one
    assert "<li>3 failed model calls in the last 2 hours</li>" in _html(_progress(failed_recent=3))
    assert "<div class=\"monitor-attention\"" not in _html(_progress())


def test_attention_hint_sits_between_bar_and_content():
    body = _html(_progress(failed_recent=1, terms=["x"]))
    assert body.index("<ol class=\"monitor-bar\"") < body.index("<div class=\"monitor-attention\"") < body.index("<section class=\"monitor-terms\"")


def test_only_failures_of_the_last_two_hours_count(make_host, monkeypatch):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    calls = [{"tool": "t", "block": "b", "ok": False, "at": NOW - 60},
             {"tool": "t", "block": "b", "ok": False, "at": NOW - 3 * 3600},
             {"tool": "t", "block": "b", "ok": False, "at": NOW - 120},
             {"tool": "t", "block": "b", "ok": True, "at": NOW - 60}]
    monkeypatch.setattr(group.runtime, "tool_calls_since", lambda t: [c for c in calls if c["at"] >= t])
    # 2 failed + 1 OK inside the window, 1 failed outside: only the failed ones inside count.
    assert "<li>2 failed model calls in the last 2 hours</li>" in _page(host)


def test_a_non_finite_clock_does_not_break_the_page(make_host):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    app = dashboard.create_app(host, clock=lambda: float("nan"))
    assert TestClient(app).get("/dashboard/operator-token").status_code == 200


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



def test_bot_table_has_the_original_columns():
    body = _html(_progress(bot={"role": "main", "model": "m-1", "last_change": None}, last_activity=NOW))
    assert ('<details class="monitor-bots"><summary>Bot assignment</summary><table>'
            '<tr><th>Bot</th><th>Group</th><th>chat_id</th><th>Last activity</th></tr>'
            '<tr><td>m-1</td><td>group-a</td><td>—</td><td>2026-12-07 14:05</td></tr></table></details>') in body


class _RaisingLlm:
    def __init__(self):
        self.calls = 0

    def complete(self, system, user, *, timeout_s=60):
        self.calls += 1
        raise AssertionError("no model call during a page request")


def _seeded_state(tmp_path, pairs, to="en"):
    from plugins.translation.ui import CACHE_FILE, _cache_key
    from shared.modules import StateStore
    state = StateStore(tmp_path / ".dashboard")
    state.write(CACHE_FILE, {_cache_key(k, to): v for k, v in pairs.items()})
    return state


def _terms_group(host):
    group = host.start_group("group-a", "tok-a", language="de")
    group.runtime.intents.put(ViewIntent(id="terms:board", block="demo", kind="choice_list",
                                         audience="room", payload={"terms": [{"term": "Hafen"}]}))
    return group


def test_card_terms_follow_the_operator_language_from_the_cache(make_host, tmp_path):
    host = make_host()
    _terms_group(host)
    llm = _RaisingLlm()
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {"Hafen": "harbour"}), clock=lambda: NOW)
    body = TestClient(app).get("/dashboard/operator-token").text
    assert '<section class="monitor-terms"><h3>Terms</h3><p>harbour</p></section>' in body
    assert llm.calls == 0


def test_a_cache_miss_keeps_the_original_text_marked_pending_and_calls_no_model(make_host, tmp_path):
    host = make_host()
    _terms_group(host)
    llm = _RaisingLlm()
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    response = TestClient(app).get("/dashboard/operator-token")
    assert response.status_code == 200
    assert '<p><span class="monitor-pending">Hafen</span></p>' in response.text
    assert llm.calls == 0


def test_the_ticker_also_uses_the_cache_only(make_host, tmp_path):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="de")
    group.runtime.intents.put(ViewIntent(id="note:1", block="demo", kind="prompt",
                                         audience="operator", payload={"text": "Hallo Team"}))
    llm = _RaisingLlm()
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    body = TestClient(app).get("/dashboard/operator-token/ticker").text
    assert "Hallo Team" in body and llm.calls == 0


def test_every_free_text_goes_through_the_lookup_but_labels_stay():
    seen = []

    def translate(text):
        seen.append(text)
        return text.upper()
    body = _html(_progress(setting="a quay", characters=["Ada"], terms=["Hafen"],
                           interviews=[{"name": "Interview 1", "findings": [{"short": "kurz"}]}],
                           question_groups=[{"heading": "Hafen", "rows": [{"n": 2, "text": "Why?"}]}],
                           sorting=False), translate=translate)
    assert "<p>A QUAY</p>" in body and "<b>ADA</b>" in body and "<p>HAFEN</p>" in body
    assert "<li><b>Interview 1</b> KURZ</li>" in body
    assert 'value="2">WHY?</li>' in body and "Terms" in body and "Interviews" in body
    assert "a quay" in seen and "Ada" in seen and "Hafen" in seen and "Why?" in seen and "kurz" in seen


def test_translated_text_is_escaped():
    body = _html(_progress(setting="x"), translate=lambda t: "<script>alert(1)</script>")
    assert "<script>alert" not in body.split("<body", 1)[1]
    assert "&lt;script&gt;" in body


def test_a_lookup_that_misbehaves_does_not_break_the_page():
    def broken(text):
        raise RuntimeError("cache gone")
    assert "a quay" in _html(_progress(setting="a quay"), translate=broken)


class _SwitchLlm:
    """Translates as `[en] <text>` until `raising` is set, then every call fails."""

    def __init__(self):
        self.calls = 0
        self.raising = False

    def complete(self, system, user, *, timeout_s=60):
        self.calls += 1
        if self.raising:
            raise AssertionError("no model call during a page request")
        return f"[en] {user}"


def _filled_host(make_host):
    host = make_host()
    group = _terms_group(host)
    group.runtime.intents.put(ViewIntent(id="note:1", block="demo", kind="prompt",
                                         audience="operator", payload={"text": "Hallo Team"}))
    return host


def test_the_background_fill_writes_the_cache_and_a_later_page_request_shows_it(make_host, tmp_path):
    host = _filled_host(make_host)
    llm = _SwitchLlm()
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    app.state.fill_operator_cache()
    assert llm.calls == 2
    llm.raising = True
    client = TestClient(app)
    assert "<p>[en] Hafen</p>" in client.get("/dashboard/operator-token").text
    assert "[en] Hallo Team" in client.get("/dashboard/operator-token/ticker").text
    assert llm.calls == 2


def test_the_fill_never_translates_a_text_twice(make_host, tmp_path):
    host = _filled_host(make_host)
    llm = _SwitchLlm()
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    app.state.fill_operator_cache()
    app.state.fill_operator_cache()
    assert llm.calls == 2


def test_a_failing_model_does_not_break_the_fill(make_host, tmp_path):
    host = _filled_host(make_host)
    llm = _SwitchLlm()
    llm.raising = True
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    app.state.fill_operator_cache()
    assert llm.calls == 1


def test_a_failing_model_is_logged_and_stops_the_pass_at_the_first_failure(make_host, tmp_path, caplog):
    host = _filled_host(make_host)
    llm = _SwitchLlm()
    llm.raising = True
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    with caplog.at_level(logging.WARNING):
        app.state.fill_operator_cache()
    assert llm.calls == 1
    assert any("operator-text fill" in r.getMessage() for r in caplog.records)


def test_a_pass_makes_at_most_max_calls_per_pass(make_host, tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "MAX_CALLS_PER_PASS", 3)
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="de")
    group.runtime.intents.put(ViewIntent(id="terms:board", block="demo", kind="choice_list",
                                         audience="room",
                                         payload={"terms": [{"term": f"T{i}"} for i in range(8)]}))
    llm = _SwitchLlm()
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    app.state.fill_operator_cache()
    assert llm.calls == 3


def test_a_group_without_a_usable_language_does_not_abort_the_pass(make_host, tmp_path):
    host = make_host()
    bad = host.start_group("group-0", "tok-0", language="de")
    bad.language = None
    good = _terms_group(host)
    llm = _SwitchLlm()
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    app.state.fill_operator_cache()
    assert llm.calls == 1


def test_the_lifespan_starts_one_filler_thread_and_stops_it(make_host, tmp_path):
    host = _filled_host(make_host)
    app = dashboard.create_app(host, operator_language="en", llm=_SwitchLlm(),
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW,
                               fill_interval_s=0.05)
    def fillers():
        return [t for t in threading.enumerate() if t.name == "operator-text-fill"]
    assert fillers() == []
    with TestClient(app):
        assert len(fillers()) == 1
    assert fillers() == []


def test_the_fill_skips_a_group_already_in_the_operator_language(make_host, tmp_path):
    host = make_host()
    group = host.start_group("group-a", "tok-a", language="en")
    group.runtime.intents.put(ViewIntent(id="terms:board", block="demo", kind="choice_list",
                                         audience="room", payload={"terms": [{"term": "Harbour"}]}))
    llm = _SwitchLlm()
    app = dashboard.create_app(host, operator_language="en", llm=llm,
                               state=_seeded_state(tmp_path, {}), clock=lambda: NOW)
    app.state.fill_operator_cache()
    assert llm.calls == 0


def test_a_miss_in_the_operator_language_is_not_marked_pending():
    body = _html(_progress(setting="a quay", language="en"), translate=lambda t: None)
    assert "<p>a quay</p>" in body and "<span class=\"monitor-pending\">" not in body


def test_a_miss_in_another_language_is_still_marked_pending():
    body = _html(_progress(setting="ein Kai", language="de"), translate=lambda t: None)
    assert '<span class="monitor-pending">ein Kai</span>' in body
