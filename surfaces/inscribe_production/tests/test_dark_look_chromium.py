# CoThinker — the production surface in the dark default look (ADR 0033), in a
# real browser: no control may fall back to the browser's own light styling.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_dark_look_chromium.py
from __future__ import annotations

import re

import pytest

VIEWPORTS = {"mobile": (390, 844), "laptop": (1280, 800)}
PHASES = ("terms", "questions", "interviews", "frame", "selection", "cards", "script")

# What Chromium paints a control with when no author rule reaches it.
UA_BACKGROUNDS = {"rgb(255, 255, 255)", "rgb(239, 239, 239)", "rgb(233, 233, 237)"}

CONTROLS_JS = """() => [...document.querySelectorAll(
    'button, textarea, select, input:not([type=hidden])')].map(el => {
  const s = getComputedStyle(el);
  return {name: el.id || el.className || el.tagName.toLowerCase(),
          tag: el.tagName.toLowerCase(), bg: s.backgroundColor, color: s.color,
          border: s.borderTopStyle, hidden: el.closest('[hidden]') !== null};
})"""


def _rgb(value: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", value)[:3])


def _luminance(rgb) -> float:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(_rgb(a)), _luminance(_rgb(b))), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("viewport", sorted(VIEWPORTS))
def test_chat_input_is_not_the_browser_default(chromium, group_server, viewport):
    page = chromium.new_page(viewport={"width": VIEWPORTS[viewport][0],
                                       "height": VIEWPORTS[viewport][1]})
    try:
        page.goto(group_server.group_url)
        field = page.evaluate(
            "() => { const s = getComputedStyle(document.getElementById('eingabe'));"
            " return {bg: s.backgroundColor, color: s.color}; }")
    finally:
        page.close()
    assert field["bg"] not in UA_BACKGROUNDS, field
    assert _contrast(field["bg"], field["color"]) >= 4.5, field


@pytest.mark.parametrize("viewport", sorted(VIEWPORTS))
@pytest.mark.parametrize("phase", PHASES)
def test_no_control_keeps_the_browser_default_look(chromium, group_server, viewport, phase):
    group_server.goto_phase(phase)
    page = chromium.new_page(viewport={"width": VIEWPORTS[viewport][0],
                                       "height": VIEWPORTS[viewport][1]})
    try:
        page.goto(group_server.group_url)
        controls = page.evaluate(CONTROLS_JS)
    finally:
        page.close()
    assert controls, "the page has no controls at all"
    defaults = [c["name"] for c in controls if c["bg"] in UA_BACKGROUNDS]
    assert not defaults, f"controls painted by the browser default: {defaults}"
    unreadable = [(c["name"], c["bg"], c["color"]) for c in controls
                  if c["bg"].startswith("rgb(") and _contrast(c["bg"], c["color"]) < 3]
    assert not unreadable, unreadable


# -- the co-thinker tab: workbench bars ------------------------------------------

def _put_workbench(group_server) -> None:
    from shared.surface import ViewIntent
    group_server.group.runtime.intents.put(ViewIntent(
        id="piece:workbench", block="demo", kind="artefact", audience="room", payload={
            "piece_summary": {"scenes": [
                {"order": 1, "phase": "p1", "title": "Opening", "has_gap": False},
                {"order": 2, "phase": "p1", "title": "Middle", "has_gap": True}]},
            "stale": {"scenes": [2]}, "pending_count": 2}))


@pytest.mark.parametrize("viewport", sorted(VIEWPORTS))
def test_workbench_bars_are_readable_on_the_dark_page(chromium, group_server, viewport):
    _put_workbench(group_server)
    page = chromium.new_page(viewport={"width": VIEWPORTS[viewport][0],
                                       "height": VIEWPORTS[viewport][1]})
    try:
        page.goto(group_server.group_url)
        page.wait_for_selector(".workbench-scenes li", state="attached")
        bars = page.evaluate(
            "() => [...document.querySelectorAll('.workbench-scenes li')].map(el => {"
            " const s = getComputedStyle(el); return {text: el.textContent,"
            " bg: s.backgroundColor, color: s.color}; })")
    finally:
        page.close()
    assert len(bars) == 2
    for bar in bars:
        assert bar["bg"].startswith("rgb("), bar
        assert _contrast(bar["bg"], bar["color"]) >= 4.5, bar


@pytest.mark.parametrize("viewport", sorted(VIEWPORTS))
def test_cothinker_tab_controls_keep_no_browser_default(chromium, group_server, viewport):
    from shared.surface import ViewIntent
    puts = group_server.group.runtime.intents.put
    puts(ViewIntent(id="list:q", block="demo", kind="choice_list", audience="room",
                    payload={"view": "cothinker", "title": "Questions",
                             "options": [{"value": "a", "label": "Why?", "state": ""},
                                         {"value": "b", "label": "How?", "state": "ja"}]}))
    _put_workbench(group_server)
    page = chromium.new_page(viewport={"width": VIEWPORTS[viewport][0],
                                       "height": VIEWPORTS[viewport][1]})
    try:
        page.goto(group_server.group_url)
        page.wait_for_selector(".auswahl-knopf", state="attached")
        controls = page.evaluate(CONTROLS_JS)
    finally:
        page.close()
    names = {c["name"] for c in controls}
    assert "auswahl-knopf" in names and "auswahl-fertig" in names
    defaults = [c["name"] for c in controls if c["bg"] in UA_BACKGROUNDS]
    assert not defaults, defaults
