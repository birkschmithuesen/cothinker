# surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py
# CoThinker — the terms phase's CoThinker tab shows the term board's rows (issue #358).
#
# The term-board extension animates new rows in from opacity 0; the state is
# only right when every fixture term is a row at full opacity. Skips when
# playwright is absent.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_cothinker_overview_chromium.py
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

from surfaces.inscribe_production import design_gate, fixture  # noqa: E402

STATES = tomllib.loads((REPO / "surfaces" / "inscribe_production" / "states.toml")
                       .read_text(encoding="utf-8"))
VIEWPORTS = sorted(STATES["viewports"])
ROWS = "#tab-buehne .term-board-list li"


@pytest.fixture(scope="module")
def gate():
    with tempfile.TemporaryDirectory() as directory, design_gate.Gate(directory) as gate:
        yield gate


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_term_board_shows_the_terms(chromium, gate, viewport):
    terms = fixture.load()["group-a"]["terms"]
    page = gate.render(chromium, "group-terms-cothinker", viewport)
    try:
        page.wait_for_function(
            "([sel, n]) => { const rows = [...document.querySelectorAll(sel)];"
            " return rows.length === n && rows.every(r => getComputedStyle(r).opacity === '1'); }",
            arg=[ROWS, len(terms)], timeout=5000)
        shown = [row.get_attribute("data-term") for row in page.locator(ROWS).all()]
        assert sorted(shown) == sorted(terms)
    finally:
        page.context.close()
