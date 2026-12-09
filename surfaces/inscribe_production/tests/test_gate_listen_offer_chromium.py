# surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py
# CoThinker — the design gate renders chat states with the production listen offer (issue #358).
#
# The gate used to offer listening in every state, so a chat state of a phase
# without listening showed "Start listening" and hid the mic. Only the
# -listening and -paused states need the offer. Skips when playwright is absent.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_gate_listen_offer_chromium.py
from __future__ import annotations

import sys
import tempfile
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

pytest.importorskip("playwright.sync_api")

from surfaces.inscribe_production import design_gate  # noqa: E402

STATES = tomllib.loads((REPO / "surfaces" / "inscribe_production" / "states.toml")
                       .read_text(encoding="utf-8"))
VIEWPORTS = sorted(STATES["viewports"])


@pytest.fixture(scope="module")
def gate():
    with tempfile.TemporaryDirectory() as directory, design_gate.Gate(directory) as gate:
        yield gate


def _after_a_poll(page) -> None:
    """The page decides which buttons to show from its chat-state poll."""
    page.wait_for_event("response", predicate=lambda r: "chat/zustand" in r.url,
                        timeout=design_gate.SETTLE_MS)
    page.wait_for_timeout(200)


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_chat_state_of_the_script_phase_shows_the_mic(chromium, gate, viewport):
    page = gate.render(chromium, "group-script-chat", viewport)
    try:
        _after_a_poll(page)
        assert page.locator("#ptt").is_visible()
        assert page.locator("#diskussion").is_hidden()
    finally:
        page.context.close()


def test_listening_state_of_the_script_phase_still_listens(chromium, gate):
    page = gate.render(chromium, "group-script-listening", "laptop")
    try:
        assert page.locator('#diskussion[data-laeuft="1"]').is_visible()
    finally:
        page.context.close()
