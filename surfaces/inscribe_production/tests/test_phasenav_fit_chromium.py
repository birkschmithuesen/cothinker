# CoThinker — the phase navigation keeps its labels whole in the display face
# (ADR 0036): the centre label and both side links must not be cut off by an
# ellipsis at the narrow phone widths, in either language, in any phase.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_phasenav_fit_chromium.py
from __future__ import annotations

import json
import urllib.request

import pytest

WIDTHS = (360, 390)
PHASES = ("terms", "questions", "interviews", "frame", "selection", "cards", "script")
LANGUAGES = ("en", "de")

LABELS_JS = """async () => {
  await document.fonts.ready;
  return [...document.querySelectorAll(
      '.phasenav-zurueck, .phasenav-aktuell, .phasenav-vor')].map(el => ({
    name: el.className, text: el.textContent.trim(),
    scroll: el.scrollWidth, client: el.clientWidth,
    shown: el.getClientRects().length > 0}));
}"""


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("phase", PHASES)
def test_phase_nav_labels_are_not_truncated(chromium, group_server, phase, language, width):
    token = f"fit-{language}"
    if token not in {g.link_token for g in group_server.host.groups()}:
        group_server.host.start_group(f"group-{language}", token, language=language)
    base = f"{group_server.base}/g/{token}/"
    request = urllib.request.Request(
        f"{base}chat/phase", method="POST",
        data=json.dumps({"confirmed": True, "phase": phase}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5):
        pass
    page = chromium.new_page(viewport={"width": width, "height": 844})
    try:
        page.goto(base)
        labels = page.evaluate(LABELS_JS)
    finally:
        page.close()
    shown = [label for label in labels if label["shown"]]
    assert any(label["name"] == "phasenav-aktuell" for label in shown), labels
    cut = [label for label in shown if label["scroll"] > label["client"]]
    assert not cut, f"{phase}/{language}/{width}px truncated: {cut}"
