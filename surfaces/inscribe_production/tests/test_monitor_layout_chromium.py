# CoThinker — InScribe production monitor: the group cards use the full width
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Issue #359: at 1280 px the cards of the monitor span at least 90 % of
the content width of the grid's container (the original build's cards use
the full width).

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_layout_chromium.py
"""
from __future__ import annotations

from surfaces.inscribe_production import design_gate

SPAN_JS = """() => {
  const grid = document.querySelector('.monitor-groups');
  const box = grid.parentElement;
  const s = getComputedStyle(box);
  const content = box.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
  const cards = [...grid.querySelectorAll(':scope > .monitor-card')].map(c => c.getBoundingClientRect());
  const left = Math.min(...cards.map(r => r.left));
  const right = Math.max(...cards.map(r => r.right));
  return {cards: cards.length, union: right - left, content: content};
}"""


def test_cards_span_the_content_width_at_1280(chromium, tmp_path):
    with design_gate.Gate(tmp_path) as gate:
        page = gate.render(chromium, "dashboard-interviews", "laptop")
        try:
            page.wait_for_selector(".monitor-card", timeout=design_gate.SETTLE_MS)
            got = page.evaluate(SPAN_JS)
        finally:
            page.context.close()
    assert got["cards"] == 2, got
    assert got["union"] >= 0.9 * got["content"], got
