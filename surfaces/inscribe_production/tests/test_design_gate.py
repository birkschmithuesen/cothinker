# CoThinker — InScribe production surface: the design-gate launcher
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_design_gate.py"""
from __future__ import annotations

import threading

import pytest

from surfaces.inscribe_production import design_gate


@pytest.mark.parametrize("state,parsed", [
    ("group-terms-chat", ("group", "terms", "chat")),
    ("group-interviews-paused", ("group", "interviews", "paused")),
    ("group-cards-workbench", ("group", "cards", "workbench")),
    ("dashboard-frame", ("dashboard", "frame", None)),
    ("dashboard-ticker", ("ticker", None, None)),
])
def test_parse_state_accepts_every_family(state, parsed):
    assert design_gate.parse_state(state) == parsed


@pytest.mark.parametrize("state", ["dashboard", "group-terms-paused", "group-nowhere-chat", "other"])
def test_parse_state_refuses_undeclared_states(state):
    with pytest.raises(ValueError):
        design_gate.parse_state(state)


def test_main_refuses_an_unknown_state():
    assert design_gate.main(["nothing-here", "out.png"]) == 2


@pytest.mark.parametrize("state,selector", [
    ("group-cards-workbench", '#tab-stand:not([hidden]) details.wb-phase[open][data-phase="6"]'),
    ("group-script-script", "#tab-textbuch:not([hidden]) .tb-text"),
    ("group-interviews-paused", '#interview[data-pausiert="1"]'),
    ("dashboard-interviews", '.monitor-card[data-group="group-b"][data-act="4"]'),
    ("dashboard-ticker", "article.ticker-new"),
    ("dashboard-ticker", "div.ticker-status"),
    ("dashboard-interviews", "span.monitor-badge"),
    ("dashboard-ticker", "details.ticker-tech"),
])
def test_one_state_of_each_family_renders(chromium, tmp_path, state, selector):
    with design_gate.Gate(tmp_path) as gate:
        page = gate.render(chromium, state, "mobile")
        try:
            page.wait_for_selector(selector, timeout=design_gate.SETTLE_MS)
        finally:
            page.context.close()


def test_all_writes_every_state(tmp_path, monkeypatch):
    # `main` starts its own Playwright, which cannot run in the thread of the
    # shared `chromium` fixture's session; it runs in a thread of its own.
    pytest.importorskip("playwright.sync_api")
    monkeypatch.setattr(design_gate, "declared", lambda: {
        "states": ["group-terms-chat", "dashboard-terms"],
        "viewports": {"mobile": {"width": 390, "height": 844}}})
    result = []
    worker = threading.Thread(target=lambda: result.append(
        design_gate.main(["--all", str(tmp_path / "out"), "--viewport", "mobile"])))
    worker.start()
    worker.join()
    assert result == [0]
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [
        "dashboard-terms__mobile.png", "group-terms-chat__mobile.png"]


def test_gate_moves_phases_beyond_the_message_rate_limit(tmp_path):
    # `--all` moves a phase for every state: far more than the per-minute
    # message cap a real group is held to.
    from surfaces.inscribe_production import limits
    with design_gate.Gate(tmp_path) as gate:
        for _ in range(limits.MESSAGES_PER_MINUTE + 5):
            gate._goto_phase(design_gate.TOKEN, "terms")


def test_an_interview_left_open_by_one_state_does_not_lock_the_next(chromium, tmp_path):
    # `group-interviews-paused` starts an interview on the server; the state
    # rendered next must not inherit it (the listen button would be locked).
    with design_gate.Gate(tmp_path) as gate:
        gate.render(chromium, "group-interviews-paused", "mobile").context.close()
        page = gate.render(chromium, "group-frame-listening", "mobile")
        try:
            page.wait_for_selector('#diskussion[data-laeuft="1"]', timeout=design_gate.SETTLE_MS)
        finally:
            page.context.close()


def _page_of(base: str, token: str) -> str:
    import urllib.request
    with urllib.request.urlopen(f"{base}/g/{token}/", timeout=5) as response:
        return response.read().decode()


def test_every_chat_state_shows_the_group_name_of_normal_use_in_its_title(tmp_path):
    # The title line is the group's id; a chat state is rendered on a group of
    # its own, and it must not show an id made up for the state.
    with design_gate.Gate(tmp_path) as gate:
        plain = _page_of(gate.base, design_gate.TOKEN)
        for phase, step in (("terms", "phase-complete"), ("frame", "after-continue"),
                            ("questions", "after-change-something-first")):
            base, token = gate._chat_at(phase, step)
            html = _page_of(base, token)
            assert "<h1>group-a</h1>" in html and "<h1>group-a</h1>" in plain
            assert f"gate-{phase}" not in html


def test_the_frame_chat_after_continue_shows_the_final_check_with_both_buttons(tmp_path):
    import json
    import urllib.request
    with design_gate.Gate(tmp_path) as gate:
        base, token = gate._chat_at("frame", "after-continue")
        with urllib.request.urlopen(f"{base}/g/{token}/chat/state", timeout=5) as response:
            messages = json.loads(response.read())["nachrichten"]
        assert messages[-1]["text"].startswith("Is this final?")
        assert [d for _, d in messages[-1]["knoepfe"]] == ["confirm:5", "revise:5"]

class _RecordingPage:
    """A page that records the order of evaluate() and screenshot() calls."""

    def __init__(self):
        self.calls = []

    def evaluate(self, script, arg=None):
        self.calls.append(("evaluate", script, arg))

    def screenshot(self, path, **options):
        self.calls.append(("screenshot", path, options))


def test_capture_freezes_animations_at_one_fixed_phase_before_the_screenshot(tmp_path):
    page = _RecordingPage()
    design_gate.capture(page, tmp_path / "x.png")
    assert [c[0] for c in page.calls] == ["evaluate", "screenshot"]
    _, script, arg = page.calls[0]
    assert "getAnimations" in script and "pause" in script and "currentTime" in script
    assert arg == design_gate.FREEZE_AT_MS


def test_capture_takes_the_whole_page_only_when_asked(tmp_path):
    page = _RecordingPage()
    design_gate.capture(page, tmp_path / "x.png")
    design_gate.capture(page, tmp_path / "y.png", full_page=True)
    shots = [c for c in page.calls if c[0] == "screenshot"]
    assert shots[0][2] == {} and shots[1][2] == {"full_page": True}


def test_the_cli_offers_a_full_page_option():
    import inspect
    assert "--full-page" in inspect.getsource(design_gate.main)


def test_every_screenshot_of_the_gate_goes_through_capture():
    import inspect
    assert inspect.getsource(design_gate).count(".screenshot(") == 1  # only inside capture()
