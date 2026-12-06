"""Issue #312, in the browser: the live transcript (speaker per line, the
utterance in progress) on the left and the shared meeting chat on the right,
against the contract's fixture mode and against a live replay (the live
contract app reading a session's `buehne.json`)."""
from __future__ import annotations

import json

from surfaces.contract.__main__ import build_live_app
from surfaces.contract.check import _ServerThread
from surfaces.contract.fixtures import Frame
from surfaces.contract.models import TranscriptLine, TranscriptPartialIntent, TranscriptRecentIntent
from surfaces.meet_dev.sample_states import LINES, frames as _frames, snapshot as _snapshot


def _assert_both_panes(page):
    page.wait_for_selector('#thread li[data-id="agent-p-a-1"]')
    rows = page.locator("#transcript li")
    assert rows.count() == 4
    assert rows.nth(0).locator(".who").inner_text() == "Mira"
    assert rows.nth(0).locator(".text").inner_text() == "Let us start with the budget."
    assert rows.nth(1).locator(".who").inner_text() == "Unknown"
    assert rows.nth(2).locator(".who").inner_text() == "Jonas"
    last = rows.nth(3)
    assert last.get_attribute("data-partial") == "true"
    assert last.locator(".who").inner_text() == "Tamar"
    assert last.locator(".text").inner_text() == "And the catering is"
    chat = page.locator("#thread li")
    assert chat.count() == 2
    assert chat.nth(1).locator(".text").inner_text() == "The budget was agreed in principle."
    assert page.console_errors == []


def test_fixture_mode_shows_transcript_and_chat_side_by_side(page, contract, surface_url):
    api = contract(_frames())
    page.goto(f"{surface_url}?api={api}/")
    _assert_both_panes(page)
    left = page.locator("#transcript-pane").bounding_box()
    right = page.locator("#chat").bounding_box()
    assert left["x"] + left["width"] <= right["x"] + 1, "transcript left of chat"
    assert abs(left["y"] - right["y"]) < 2, "side by side, not stacked"


def test_live_replay_shows_the_same_two_panes(page, surface_url, tmp_path):
    (tmp_path / "buehne.json").write_text(_snapshot().model_dump_json(), encoding="utf-8")
    server = _ServerThread(build_live_app(tmp_path, cors_origins=["*"]))
    try:
        api = server.start()
        page.goto(f"{surface_url}?api={api}/")
        _assert_both_panes(page)
    finally:
        server.stop()


def test_a_finished_line_replaces_the_partial_one(page, contract, surface_url):
    done = LINES + [TranscriptLine(speaker="Tamar", started_at="2026-12-05T10:00:12+01:00",
                                   text="And the catering is on me.")]
    snapshot = _snapshot(partial=None, lines=done)
    frames = [Frame(delay_s=0.2, snapshot=snapshot,
                    view_intents=[TranscriptRecentIntent(id="VI9", lines=done)])]
    api = contract(frames)
    page.goto(f"{surface_url}?api={api}/")
    page.wait_for_selector('#transcript li:nth-child(4)')
    assert page.locator('#transcript li[data-partial="true"]').count() == 0
    assert page.locator("#transcript li").nth(3).locator(".text").inner_text() == "And the catering is on me."


def test_the_transcript_follows_the_newest_line(page, contract, surface_url):
    many = [TranscriptLine(speaker="Mira", started_at="2026-12-05T10:00:00+01:00", text=f"Line number {i} " + "word " * 12)
            for i in range(10)]
    api = contract(_frames(lines=many, partial=None, messages=()))
    page.set_viewport_size({"width": 1024, "height": 300})
    page.goto(f"{surface_url}?api={api}/")
    page.wait_for_selector("#transcript li:nth-child(10)")
    page.wait_for_timeout(200)
    at_bottom = page.evaluate(
        "() => { const e = document.getElementById('transcript');"
        " return e.scrollHeight > e.clientHeight && e.scrollHeight - e.scrollTop - e.clientHeight <= 2; }")
    assert at_bottom


def test_enter_posts_the_chat_message_action(page, contract, surface_url):
    api = contract(_frames())
    page.goto(f"{surface_url}?api={api}/")
    page.fill("#message", "  What did Jonas say?  ")
    with page.expect_request(lambda r: r.url.endswith("/actions") and r.method == "POST") as req:
        page.press("#message", "Enter")
    assert json.loads(req.value.post_data) == {
        "kind": "message", "intent_id": "chat:room", "text": "What did Jonas say?"}


# The tests below take their content ONLY from the SSE view intents: the
# snapshot the page fetches once is empty (or old), so the live path of
# `transcript.js` is the only way the pane can show anything. The player
# starts with the server and does not replay, so the intents come late
# enough for the page to have connected.
_LATE_S = 1.5


def _empty_snapshot():
    return _snapshot(lines=[], partial=None, messages=())


def _partial_intent(text):
    return TranscriptPartialIntent(id="transcript:partial", turn_id="t-4", speaker="Tamar",
                                   text=text, started_at="2026-12-05T10:00:12+01:00")


def test_view_intents_alone_bring_the_finished_lines(page, contract, surface_url):
    empty = _empty_snapshot()
    api = contract([Frame(delay_s=_LATE_S, snapshot=empty,
                          view_intents=[TranscriptRecentIntent(id="VI9", lines=LINES)])])
    page.goto(f"{surface_url}?api={api}/")
    assert page.locator("#transcript li").count() == 0, "the snapshot gave nothing"
    page.wait_for_selector("#transcript li:nth-child(3)", timeout=8000)
    assert page.locator("#transcript li").nth(0).locator(".text").inner_text() == "Let us start with the budget."
    assert page.locator("#transcript-empty").is_hidden()


def test_a_partial_intent_shows_grey_and_an_empty_one_clears_it(page, contract, surface_url):
    empty = _empty_snapshot()
    api = contract([
        Frame(delay_s=_LATE_S, snapshot=empty, view_intents=[_partial_intent("And the catering is")]),
        Frame(delay_s=_LATE_S, snapshot=empty, view_intents=[_partial_intent("")]),
    ])
    page.goto(f"{surface_url}?api={api}/")
    page.wait_for_selector('#transcript li[data-partial="true"]', timeout=8000)
    assert page.locator('#transcript li[data-partial="true"] .text').inner_text() == "And the catering is"
    page.wait_for_selector('#transcript li[data-partial="true"]', state="detached", timeout=8000)
    assert page.locator("#transcript li").count() == 0, "no empty grey line is left behind"
    assert page.locator("#transcript-empty").is_visible()


def test_a_reader_who_scrolled_up_is_not_pulled_down_by_a_new_line(page, contract, surface_url):
    many = [TranscriptLine(speaker="Mira", started_at="2026-12-05T10:00:00+01:00",
                           text=f"Line number {i} " + "word " * 12) for i in range(10)]
    newer = many + [TranscriptLine(speaker="Jonas", started_at="2026-12-05T10:01:00+01:00", text="A brand new line.")]
    first = _snapshot(lines=many, partial=None, messages=())
    api = contract([Frame(delay_s=0.0, snapshot=first),
                    Frame(delay_s=_LATE_S, snapshot=first,
                          view_intents=[TranscriptRecentIntent(id="VI9", lines=newer)])])
    page.set_viewport_size({"width": 1024, "height": 300})
    page.goto(f"{surface_url}?api={api}/")
    page.wait_for_selector("#transcript li:nth-child(10)")
    page.evaluate("() => { document.getElementById('transcript').scrollTop = 0; }")
    page.wait_for_selector("#transcript li:nth-child(11)", timeout=8000)
    assert page.evaluate("() => document.getElementById('transcript').scrollTop") == 0


def test_a_phone_width_stacks_the_panes_without_sideways_scroll(page, contract, surface_url):
    api = contract(_frames())
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"{surface_url}?api={api}/")
    _assert_both_panes(page)
    widths = page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    assert widths[0] <= widths[1], f"horizontal overflow: {widths}"
    top = page.locator("#transcript-pane").bounding_box()
    bottom = page.locator("#chat").bounding_box()
    assert top["y"] + top["height"] <= bottom["y"] + 1, "transcript above chat, stacked"
    assert bottom["x"] + bottom["width"] <= 390 + 1


# Issue #313 (ADR 0030): a line whose speaker attribution is below the embedding
# threshold is marked; the value is on hover; a line with no measurement stays
# unmarked and says "not measured".
def _confidence_lines():
    stamp = "2026-12-05T10:00:00+01:00"
    return [
        TranscriptLine(speaker="Mira", started_at=stamp, text="Sure line.",
                       speaker_confidence=0.62, speaker_source="embedding"),
        TranscriptLine(speaker="Jonas", started_at=stamp, text="Unsure line.",
                       speaker_confidence=0.31, speaker_source="embedding"),
        TranscriptLine(speaker="Tamar", started_at=stamp, text="Unmeasured line."),
    ]


def _confidence_marks(page, surface_url, api):
    page.goto(f"{surface_url}?api={api}/")
    page.wait_for_selector("#transcript li:nth-child(3)")
    return page.evaluate(
        "() => [...document.querySelectorAll('#transcript li')].map(li => ({"
        " low: li.dataset.lowConfidence === 'true', title: li.title,"
        " color: getComputedStyle(li.querySelector('.who')).textDecorationColor}))")


def test_a_low_confidence_line_is_marked_and_shows_its_value_on_hover(page, contract, surface_url):
    api = contract(_frames(lines=_confidence_lines(), partial=None, messages=()))
    sure, unsure, unmeasured = _confidence_marks(page, surface_url, api)
    assert unsure["low"] is True and "0.31" in unsure["title"]
    assert sure["low"] is False and "0.62" in sure["title"]
    assert unmeasured["low"] is False and "not measured" in unmeasured["title"]


def test_the_marker_takes_its_colour_from_a_design_token(page, contract, surface_url):
    api = contract(_frames(lines=_confidence_lines(), partial=None, messages=()))
    sure, unsure, _ = _confidence_marks(page, surface_url, api)
    assert unsure["color"] != sure["color"], "the mark must change how the line looks"


def test_the_threshold_is_the_one_named_constant_of_adr_0030():
    from pathlib import Path
    js = (Path(__file__).resolve().parents[1] / "transcript.js").read_text(encoding="utf-8")
    assert "LOW_CONFIDENCE_BELOW = 0.35" in js and "ADR 0030" in js


def test_mutation_dropping_the_marker_turns_the_marking_check_red(page, contract, surface_url, tmp_path):
    """Named mutation `drop-marker`: serve a copy of the surface whose
    transcript.js never sets `data-low-confidence` and the check above must
    see the unsure line unmarked (so the real test would fail)."""
    import shutil
    from pathlib import Path
    from surfaces.contract.check import _StaticServerThread
    src = Path(__file__).resolve().parents[1]
    copy = tmp_path / "meet_dev"
    shutil.copytree(src, copy, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    js = copy / "transcript.js"
    text = js.read_text(encoding="utf-8")
    marker = 'li.dataset.lowConfidence = "true";'
    assert marker in text, "the mutation anchor moved; update this test"
    js.write_text(text.replace(marker, ""), encoding="utf-8")
    server = _StaticServerThread(copy)
    try:
        base = server.start()
        api = contract(_frames(lines=_confidence_lines(), partial=None, messages=()))
        _, unsure, _ = _confidence_marks(page, f"{base}/index.html", api)
        assert unsure["low"] is False
    finally:
        server.stop()
