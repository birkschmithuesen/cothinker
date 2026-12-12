# CoThinker — the design gate reaches the chat states after the phase-complete offer.
#
# `group-<phase>-chat-<step>` brings a fresh group through the offer and what
# follows (states.toml, design_gate.CHAT_STEPS); the chat shows what the step
# means for the group.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_design_gate_chat_chromium.py
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

pytest.importorskip("playwright.sync_api")

from surfaces.inscribe_production import design_gate  # noqa: E402


@pytest.fixture(scope="module")
def gate(tmp_path_factory):
    with design_gate.Gate(tmp_path_factory.mktemp("gate")) as gate:
        yield gate


def _chat(chromium, gate, state):
    page = gate.render(chromium, state, "mobile")
    try:
        return page.locator("#nachrichten, .verlauf, body").first.inner_text(), \
            page.locator("button[data-message]").count()
    finally:
        page.context.close()


def test_phase_complete_shows_the_summary_and_both_shortcuts(chromium, gate):
    text, buttons = _chat(chromium, gate, "group-terms-chat-phase-complete")
    assert "Phase 1 · Terms complete" in text and buttons == 2


def test_after_continue_greets_the_next_phase_and_has_no_shortcut(chromium, gate):
    text, buttons = _chat(chromium, gate, "group-questions-chat-after-continue")
    assert "We're now at 3 · Interviews" in text and buttons == 0


def test_after_change_something_first_stays_and_has_no_shortcut(chromium, gate):
    text, buttons = _chat(chromium, gate, "group-interviews-chat-after-change-something-first")
    assert "Good, we'll stay here." in text and buttons == 0


def test_renewed_offer_has_the_changed_material_and_its_shortcuts(chromium, gate):
    text, buttons = _chat(chromium, gate, "group-frame-chat-renewed-after-a-change")
    assert "a quay, east side" in text and buttons == 2


def test_frame_after_continue_shows_the_final_check_and_its_two_buttons(chromium, gate):
    text, buttons = _chat(chromium, gate, "group-frame-chat-after-continue")
    assert "Is this final?" in text and "We're now at" not in text and buttons == 2
