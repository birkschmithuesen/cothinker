# CoThinker — the design gate returns a tab state only once the tab is shown (issue #357).
#
# `Gate.render` used to click the tab button and return at once; the page
# switches on `hashchange` and then fetches the panel content, so the
# screenshot often still showed the Chat view.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_design_gate_tabs_chromium.py
from __future__ import annotations

import hashlib
import sys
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
TAB_KEY = {"workbench": "stand", "script": "textbuch", "cothinker": "buehne"}
# The page hides the CoThinker tab in these phases (page.py COTHINKER_PHASES).
NO_COTHINKER = {"interviews", "script"}
TAB_STATES = [s for s in STATES["states"]
              if s.split("-")[0] == "group" and s.split("-")[2] in TAB_KEY
              and not (s.split("-")[2] == "cothinker" and s.split("-")[1] in NO_COTHINKER)]
PHASES = sorted({s.split("-")[1] for s in STATES["states"] if s.startswith("group-")})


@pytest.fixture(scope="module")
def gate(tmp_path_factory):
    with design_gate.Gate(tmp_path_factory.mktemp("gate")) as gate:
        yield gate


@pytest.mark.parametrize("state", TAB_STATES)
def test_render_returns_with_the_tab_shown(chromium, gate, state):
    tab = state.split("-")[2]
    page = gate.render(chromium, state, "laptop")
    try:
        # no waiting here: the state must be complete at the moment render returns
        shown = page.evaluate("document.body.dataset.tab")
        panel = page.locator(f"#tab-{TAB_KEY[tab]}")
        assert shown == TAB_KEY[tab], f"{state}: body data-tab is {shown!r}"
        assert panel.is_visible(), state
        assert panel.inner_text().strip() or panel.locator("*").count(), f"{state}: empty panel"
    finally:
        page.context.close()


@pytest.mark.parametrize("state", ["group-interviews-cothinker", "group-script-cothinker"])
def test_the_impossible_cothinker_states_are_unknown(chromium, gate, state):
    with pytest.raises(ValueError, match="unknown state"):
        gate.render(chromium, state, "mobile")


def test_a_tab_whose_button_is_hidden_fails_loudly(chromium, gate, monkeypatch):
    # the state is declared, but the page hides its tab button
    monkeypatch.setattr(design_gate, "declared", lambda: {
        "states": ["group-interviews-cothinker"],
        "viewports": STATES["viewports"]})
    with pytest.raises(RuntimeError, match="hidden"):
        gate.render(chromium, "group-interviews-cothinker", "mobile")


@pytest.mark.parametrize("viewport", VIEWPORTS)
@pytest.mark.parametrize("phase", PHASES)
def test_no_two_tab_renders_of_a_phase_are_identical(chromium, gate, phase, viewport):
    digests: dict[str, str] = {}
    for tab in ("chat", "workbench", "script", "cothinker"):
        state = f"group-{phase}-{tab}"
        if state not in STATES["states"]:
            continue
        page = gate.render(chromium, state, viewport)
        try:
            digests[tab] = hashlib.md5(page.screenshot()).hexdigest()
        finally:
            page.context.close()
    assert len(set(digests.values())) == len(digests), f"{phase} {viewport}: {digests}"
