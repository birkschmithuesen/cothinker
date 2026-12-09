# CoThinker — the seven `group-<phase>-listening` design states render.
#
# The listen buttons need a microphone; the design-gate launcher
# (`surfaces/inscribe_production/design_gate.py`) gives Chromium a fake
# capture device and the server a fixture speech engine, so a state can be
# set up by the same click a group makes. Skips when playwright is absent.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_listening_states_chromium.py
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

pytest.importorskip("playwright.sync_api")

from surfaces.inscribe_production import design_gate
from surfaces.inscribe_production import page as surface_page

STATES = tomllib.loads((REPO / "surfaces" / "inscribe_production" / "states.toml")
                       .read_text(encoding="utf-8"))
LISTENING = [s for s in STATES["states"] if s.endswith("-listening")]
VIEWPORTS = sorted(STATES["viewports"])


@pytest.fixture
def gate(tmp_path):
    with design_gate.Gate(tmp_path) as gate:
        yield gate


def test_seven_listening_states_are_declared():
    assert len(LISTENING) == 7


@pytest.mark.parametrize("viewport", VIEWPORTS)
@pytest.mark.parametrize("state", LISTENING)
def test_listening_state_renders(chromium, gate, state, viewport):
    page = gate.render(chromium, state, viewport)
    try:
        phase = state.split("-")[1]
        button = "#interview" if phase == "interviews" else "#diskussion"
        assert page.locator(f'{button}[data-laeuft="1"]').is_visible()
        actions = "#interview-aktionen" if phase == "interviews" else "#diskussion-aktionen"
        assert page.locator(actions).is_visible()
        assert page.locator("#fehler").is_hidden(), page.locator("#fehler").inner_text()
    finally:
        page.close()


def test_a_listening_state_differs_from_its_chat_state(chromium, gate):
    chat = gate.render(chromium, "group-terms-chat", "mobile")
    listening = gate.render(chromium, "group-terms-listening", "mobile")
    try:
        assert chat.locator("#diskussion-aktionen").is_hidden()
        assert listening.locator("#diskussion-aktionen").is_visible()
    finally:
        chat.close()
        listening.close()



# The room check starts only once the microphone is granted. This browser
# hands the microphone over late, so a render that does not wait for the
# room-check panel returns before the countdown shows.
_SLOW_MICROPHONE = """
(() => {
  const devices = navigator.mediaDevices;
  const open = devices.getUserMedia.bind(devices);
  devices.getUserMedia = (constraints) =>
    new Promise((resolve) => setTimeout(resolve, 1500)).then(() => open(constraints));
})();
"""


class _SlowMicrophone:
    def __init__(self, browser):
        self._browser = browser

    def new_context(self, **options):
        context = self._browser.new_context(**options)
        context.add_init_script(_SLOW_MICROPHONE)
        return context


# A4: the frame phase's brainstorm listening runs the same room check as the terms phase.
@pytest.mark.parametrize("viewport", VIEWPORTS)
@pytest.mark.parametrize("state", ["group-terms-listening", "group-frame-listening"])
def test_listening_state_shows_the_countdown(chromium, gate, state, viewport):
    countdown = surface_page.page_text("en")["js_chat"]["kal_stille"].split("{s}")[0]
    page = gate.render(_SlowMicrophone(chromium), state, viewport)
    try:
        # no waiting here: the countdown must be on screen when render returns
        assert page.locator("#kalibrierung").is_visible()
        assert page.locator("#kalibrierung-text").inner_text().startswith(countdown)
    finally:
        page.close()
