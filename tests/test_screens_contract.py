# CoThinker — screens through the call lane and the surface contract (issue #314)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #314's acceptance at levels 1/2 (ADR 0022), the whole path with
real pieces and a fake agent:

- a screen registers through `POST /actions` (the contract's user action);
- an order (a chat message, the lane a spoken wake order shares) whose answer
  carries a ```screen:<name>``` block produces EXACTLY ONE new revision on
  that screen -- the file in the session folder, the `screen:<name>` view
  intent on `/events`, the entry in `/snapshot`;
- `all` updates every screen; an answer without a marker, or a turn that is
  no order, changes nothing;
- every call-lane turn carries one line per connected screen;
- the content route answers with the sandbox's CSP and nothing else is
  readable through it.

Real: the contract app (`build_live_app`), the actions spool and reader, the
block host with the real `screens` block, `CallLane`, `StageSurface`,
`StageState`. Fake: the agent (a lane factory) and the stage writer.

    python3 -m pytest -q tests/test_screens_contract.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gateway"))

from blocks.screens import MAX_HTML_BYTES  # noqa: E402
from surfaces.contract.models import StageStateSnapshot  # noqa: E402
from tests.screens_harness import Session, fence  # noqa: E402


@pytest.fixture
def session(tmp_path):
    s = Session(tmp_path)
    app = s.app()
    s.register(app, "wall-left")
    s.register(app, "wall-right", 1080, 1920, "portrait")
    s.app_instance = app
    return s


def _snapshot_with_screens(session):
    """`/snapshot` follows `buehne.json` by polling (LivePlayer.run)."""
    with TestClient(session.app_instance) as client:
        deadline = time.monotonic() + 5.0
        while True:
            snap = StageStateSnapshot.model_validate(client.get("/snapshot").json())
            if snap.screens is not None or time.monotonic() > deadline:
                return snap
            time.sleep(0.1)


def test_an_order_produces_exactly_one_new_revision_on_the_named_screen(session):
    session.order("Here you go.\n" + fence("wall-left", "<h1>Big</h1>"))

    assert session.revisions() == {"wall-left": 1}
    assert session.html("wall-left") == "<h1>Big</h1>"
    assert session.html("wall-right") is None
    snap = _snapshot_with_screens(session)
    assert [(s.name, s.revision) for s in snap.screens.screens] == [("wall-left", 1)]


def test_the_html_never_reaches_the_stage_text(session):
    session.order("Here you go.\n" + fence("wall-left", "<h1>Big</h1>"))
    assert "<h1>" not in session.state.call_answer
    assert "Here you go." in session.state.call_answer


def test_an_answer_that_is_only_html_still_says_something(session):
    session.order(fence("wall-left", "<h1>Big</h1>"))
    assert session.state.call_answer.strip() not in ("", "Robo:")
    assert "wall-left" in session.state.call_answer


def test_a_refused_image_line_after_the_block_does_not_break_the_block(session):
    """F3: the image line is taken from what is left after the screen blocks,
    so its refusal note can never end up on a fence line."""
    session.order("Here it is.\n" + fence("wall-left", "<p>a</p>") + "\nBILD: foo.png")
    assert session.revisions() == {"wall-left": 1}
    assert session.html("wall-left") == "<p>a</p>"
    assert "```" not in session.state.call_answer
    assert "<p>a</p>" not in session.state.call_answer
    assert "Bild nicht zeigbar" in session.state.call_answer


def test_an_image_line_inside_the_html_stays_part_of_the_html(session):
    session.order(fence("wall-left", "<p>a</p>\nBILD: foo.png"))
    assert session.revisions() == {"wall-left": 1}
    assert session.html("wall-left") == "<p>a</p>\nBILD: foo.png"
    assert "```" not in session.state.call_answer
    assert "Bild nicht zeigbar" not in session.state.call_answer


def test_an_order_for_a_screen_that_is_not_connected_says_so(session):
    session.order(fence("nowhere", "<p>a</p>"))
    assert session.revisions() == {}
    answer = session.state.call_answer
    assert "Auf dem Bildschirm" not in answer
    assert "nowhere" in answer and "nicht verbunden" in answer


def test_an_oversize_page_is_refused_and_the_answer_says_so(session):
    session.order(fence("wall-left", "x" * (MAX_HTML_BYTES + 1)))
    assert session.revisions() == {}
    answer = session.state.call_answer
    assert "Auf dem Bildschirm" not in answer
    assert "wall-left" in answer and "zu gross" in answer


def test_a_mixed_order_names_what_played_and_what_was_refused(session):
    session.order(fence("wall-left", "<p>a</p>") + "\n" + fence("nowhere", "<p>b</p>"))
    assert session.revisions() == {"wall-left": 1}
    answer = session.state.call_answer
    assert "Auf dem Bildschirm: wall-left" in answer
    assert "nowhere" in answer and "nicht verbunden" in answer


def test_all_updates_every_screen(session):
    session.order(fence("all", "<p>same</p>"))
    assert session.revisions() == {"wall-left": 1, "wall-right": 1}
    assert session.html("wall-left") == session.html("wall-right") == "<p>same</p>"


def test_two_screens_one_order(session):
    session.order(fence("wall-left", "<p>a</p>") + "\n" + fence("wall-right", "<p>b</p>"))
    assert session.revisions() == {"wall-left": 1, "wall-right": 1}
    assert (session.html("wall-left"), session.html("wall-right")) == ("<p>a</p>", "<p>b</p>")


def test_a_turn_without_a_marker_changes_nothing(session):
    session.order(fence("wall-left", "<p>a</p>"))
    before = (session.revisions(), session.html("wall-left"))
    session.order("Just words, no screen content.")
    session.order("```html\n<p>not tagged</p>\n```")
    assert (session.revisions(), session.html("wall-left")) == before


def test_a_result_that_is_not_an_order_changes_nothing(session):
    """A lane job without a call behind it (no `calls` meta) never plays."""
    from lanes import Job
    job = Job(id="x-1", prompt="p", timeout=1.0, meta={})
    session.call_lane._on_call_result(
        job, {"ok": True, "final": fence("wall-left", "<p>x</p>")}, 0.1)
    assert session.revisions() == {} and session.html("wall-left") is None


def test_every_turn_carries_one_line_per_connected_screen(session):
    session.order(fence("wall-left", "<title>Roadmap</title><p>a</p>"))
    session.order("Anything.")
    prompt = session.lane.jobs[-1].prompt
    assert "wall-left: 1920x1080 landscape, showing \"Roadmap\" (revision 1)" in prompt
    assert "wall-right: 1080x1920 portrait, showing nothing" in prompt
    first = session.lane.jobs[0].prompt
    assert "wall-left: 1920x1080 landscape, showing nothing" in first


def test_the_intent_reaches_events_with_a_shared_start_time(session):
    with TestClient(session.app_instance) as client:
        with client.stream("GET", "/events") as stream:
            session.order(fence("all", "<p>same</p>"))
            seen = {}
            deadline = time.monotonic() + 5.0
            for line in stream.iter_lines():
                if time.monotonic() > deadline:
                    break
                if line and line.startswith("data:"):
                    payload = json.loads(line[len("data: "):])
                    if payload["kind"] == "screen":
                        seen[payload["id"]] = payload
                        if len(seen) == 2:
                            break
    assert sorted(seen) == ["screen:wall-left", "screen:wall-right"]
    assert len({p["start_at"] for p in seen.values()}) == 1
    assert {p["revision"] for p in seen.values()} == {1}


def test_the_content_route_serves_the_stored_html_under_the_sandbox_csp(session):
    session.order(fence("wall-left", "<h1>Big</h1>"))
    with TestClient(session.app_instance) as client:
        r = client.get("/screens/wall-left/content")
        assert r.status_code == 200 and r.text == "<h1>Big</h1>"
        csp = r.headers["content-security-policy"]
        assert "default-src 'none'" in csp and "connect-src 'none'" in csp
        assert "sandbox allow-scripts" in csp
        assert "allow-same-origin" not in csp
        assert client.get("/screens/wall-right/content").status_code == 404
        assert client.get("/screens/..%2Fbuehne/content").status_code in (404, 422)


def test_an_empty_order_report_never_claims_the_screen_shows_it(session):
    """G3(i): a lane whose block reports nothing must not say "Auf dem
    Bildschirm"; the answer says the targets were not shown.

    Mutant: delete the fallback `not_connected = targets` in
    `CallLane._take_screens` (red: the answer says nothing about the refusal).
    """
    session.call_lane.screen_order_result = lambda: {}
    session.order(fence("wall-left", "<p>a</p>"))
    answer = session.state.call_answer
    assert "Auf dem Bildschirm" not in answer
    assert "wall-left" in answer and "nicht verbunden" in answer


def test_a_screen_that_could_not_be_written_is_not_called_played(session, monkeypatch):
    """G3(ii): `_play` returning False (the write fails) keeps the name out of
    `played`, so the answer does not say it is on the screen.

    Mutant: `if self._play(...) or True and ...` in `_on_order` (red).
    """
    import blocks.screens as screens_block

    def broken(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(screens_block.os, "replace", broken)
    session.order(fence("wall-left", "<p>a</p>"))
    assert session.revisions() == {}
    assert "Auf dem Bildschirm" not in session.state.call_answer


def test_an_unterminated_screen_fence_never_reaches_the_stage(session):
    """An answer cut off inside a ```screen:<name>``` block: the open fence
    and everything after it stay off the stage, and nothing is played.

    Mutant: drop the unterminated-fence cut in `screen_marker.extract_blocks`
    (red: the raw HTML is on the stage).
    """
    session.order("Here you go.\n```screen:wall-left\n<p>d</p>")
    answer = session.state.call_answer
    assert "<p>" not in answer and "```" not in answer
    assert "Here you go." in answer
    assert session.revisions() == {}
    assert "unvollständig" in answer


def test_a_complete_block_then_an_unterminated_one(session):
    session.order(fence("wall-left", "<p>a</p>") + "\n```screen:wall-right\n<p>cut")
    answer = session.state.call_answer
    assert "<p>" not in answer and "```" not in answer
    assert session.revisions() == {"wall-left": 1}
