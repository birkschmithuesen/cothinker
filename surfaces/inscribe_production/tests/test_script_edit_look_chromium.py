# CoThinker — the `script-edit-<language>` design-gate states in a real browser (issue #405):
# the opened editor is in view, the type faces come from the tokens, the heading is readable.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_script_edit_look_chromium.py
from __future__ import annotations

import pytest

from surfaces.inscribe_production import design_gate
from surfaces.inscribe_production.tests.test_dark_look_chromium import _contrast

STATES = ("script-edit-de", "script-edit-en")
VIEWPORTS = ("mobile", "laptop")


@pytest.fixture(scope="module")
def gate(tmp_path_factory):
    with design_gate.Gate(tmp_path_factory.mktemp("gate")) as g:
        yield g


def _rendered(gate, chromium, state, viewport):
    return gate.render(chromium, state, viewport)


@pytest.mark.parametrize("viewport", VIEWPORTS)
@pytest.mark.parametrize("state", STATES)
def test_the_state_shows_the_opened_editor_in_the_first_screen(gate, chromium, state, viewport):
    page = _rendered(gate, chromium, state, viewport)
    try:
        height = page.viewport_size["height"]
        first = page.locator(f"#tb-edit-{state[-2:]}[open] textarea").first
        save = page.locator(f"#tb-edit-{state[-2:]}[open] button[type=submit]").first
        finalise = page.locator(f"#tb-edit-{state[-2:]}[open] button[data-action=finalize]").first
        for control in (first, save, finalise):
            box = control.bounding_box()
            assert box is not None, "the control is not rendered"
            assert 0 <= box["y"] and box["y"] + box["height"] <= height, (box, height)
    finally:
        page.context.close()


@pytest.mark.parametrize("state", STATES)
def test_the_first_textarea_is_prefilled_with_the_current_text(gate, chromium, state):
    page = _rendered(gate, chromium, state, "mobile")
    try:
        values = page.eval_on_selector_all(
            f"#tb-edit-{state[-2:]} textarea", "els => els.map(e => e.value)")
    finally:
        page.context.close()
    assert values and all(v.strip() for v in values), values


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_tab_labels_use_the_page_reading_face(gate, chromium, viewport):
    page = _rendered(gate, chromium, "script-edit-de", viewport)
    try:
        faces = page.evaluate(
            "() => ({tabs: [...document.querySelectorAll('.tabs button')]"
            ".map(b => getComputedStyle(b).fontFamily), body: getComputedStyle(document.body).fontFamily})")
    finally:
        page.context.close()
    assert faces["tabs"] and all("serif" not in f.replace("sans-serif", "") for f in faces["tabs"]), faces
    assert set(faces["tabs"]) == {faces["body"]}, faces


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_edit_view_headings_use_the_display_face(gate, chromium, viewport):
    page = _rendered(gate, chromium, "script-edit-de", viewport)
    try:
        faces = page.evaluate(
            "() => ({display: getComputedStyle(document.documentElement).getPropertyValue('--ct-font-display').trim(),"
            " heads: [...document.querySelectorAll('.tb h2, .tb h3')].map(h => getComputedStyle(h).fontFamily)})")
    finally:
        page.context.close()
    def plain(face: str) -> str:
        return face.replace('"', "")
    assert faces["heads"] and all(plain(h) == plain(faces["display"]) for h in faces["heads"]), faces


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_the_title_of_the_script_view_is_readable(gate, chromium, viewport):
    page = _rendered(gate, chromium, "script-edit-de", viewport)
    try:
        colours = page.evaluate(
            "() => { const h = document.querySelector('.tb-title');"
            " return {color: getComputedStyle(h).color, sibling: getComputedStyle(document.querySelector('.tb h3')).color,"
            " bg: getComputedStyle(document.body).backgroundColor}; }")
    finally:
        page.context.close()
    assert _contrast(colours["bg"], colours["color"]) >= 4.5, colours
    # the title is as strong as the other headings of the view, not the muted tone of the base look
    assert colours["color"] == colours["sibling"], colours


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_the_print_hint_is_readable(gate, chromium, viewport):
    page = _rendered(gate, chromium, "script-edit-de", viewport)
    try:
        look = page.evaluate(
            "() => { const h = document.querySelector('.tb .hinweis-druck');"
            " return {color: getComputedStyle(h).color, opacity: getComputedStyle(h).opacity,"
            " bg: getComputedStyle(document.body).backgroundColor}; }")
    finally:
        page.context.close()
    assert look["opacity"] == "1", look
    assert _contrast(look["bg"], look["color"]) >= 4.5, look


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_the_button_row_keeps_a_gap_to_the_next_scene_label(gate, chromium, viewport):
    page = _rendered(gate, chromium, "script-edit-de", viewport)
    try:
        gap = page.evaluate(
            "() => { const f = document.querySelectorAll('#tb-edit-de form.tb-edit-form');"
            " const a = f[0].querySelector('button[data-action=finalize]').getBoundingClientRect();"
            " const b = f[1].querySelector('label').getBoundingClientRect();"
            " return b.top - a.bottom; }")
    finally:
        page.context.close()
    assert gap >= 16, gap
