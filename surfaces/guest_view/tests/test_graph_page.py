"""Thought map page /results/tisch/NN/graph/ (issue #381)."""
from __future__ import annotations

import re

from surfaces.guest_view.graph_svg import render_svg
from surfaces.guest_view.pages import render_results_graph_page
from surfaces.guest_view.strings import Strings

S = Strings(None).for_language("en")
T = [{"id": "t:a", "label": "Lantern", "weight": 3, "persons": ["P1"]},
     {"id": "t:b", "label": "Bell", "weight": 1, "persons": ["P2"]},
     {"id": "t:c", "label": "Rope", "weight": 1, "persons": []}]
G = {"terms": T, "themes": [{"id": "th0", "name": "Light", "term_ids": ["t:a", "t:b"]}], "persons": ["P1", "P2"]}
E = {"table": "01", "version": 2, "language": "en", "narration": "", "lines": [], "ending": "",
     "poster": {"title": "Harbour", "titled": True, "version": 2, "served": "x", "width": 1, "height": 1},
     "graph": G}
NO_ICON = lambda seat: None


def page(entry=E):
    return render_results_graph_page(entry, S, "en", NO_ICON)


def test_themes_terms_and_edges_are_drawn():
    svg = render_svg(G, "map", NO_ICON)
    assert '<g class="tg-node tg-theme tg-c0" data-id="th0"' in svg and ">Light</text>" in svg
    assert len(re.findall(r'class="tg-edge tg-c0" data-a="t:[ab]" data-b="th0"', svg)) == 2
    assert 'data-a="t:c" data-b="hub"' in svg


def test_without_themes_terms_and_seats_still_draw_and_no_hub():
    svg = render_svg({**G, "themes": []}, "map", NO_ICON)
    assert ">Rope</text>" in svg and "tg-theme" not in svg and "tg-hub" not in svg
    assert 'class="tg-node tg-person" data-id="pe1"' in svg


def test_seat_symbols_carry_classes_not_colours():
    svg = render_svg(G, "map", NO_ICON)
    assert 'class="tg-seat tg-seat-1"' in svg and 'class="tg-edge tg-edge-person tg-seat-2"' in svg
    assert not re.search(r'(fill|stroke)="#', svg)


def test_icon_text_is_inlined_with_current_color():
    svg = render_svg(G, "map", lambda seat: '<path stroke="#000" d="M0 0"/>')
    assert 'stroke="currentColor"' in svg and "#000" not in svg


def test_layout_is_deterministic():
    assert render_svg(G, "map", NO_ICON) == render_svg(G, "map", NO_ICON)


def test_page_nav_kicker_heading_intro_hint_footer():
    html = page()
    assert '<a class="rg-back" href="../">← Prologue</a>' in html
    assert '<a class="rg-back" href="../../../#t-01">All posters</a>' in html
    assert '<p class="rg-kicker">Table 01 · Harbour</p>' in html
    assert '<h1 class="rg-ptitle">Thought map</h1>' in html
    assert S["results_graph_intro"] in html and S["results_graph_hint"] in html
    assert '<footer class="rg-footer">' in html and 'src="../../../results-graph.js"' in html


def test_page_without_terms_shows_the_empty_text():
    html = page({**E, "graph": {"terms": [], "themes": [], "persons": []}})
    assert '<p class="rg-empty tg-empty">' + S["results_graph_empty"] in html
    assert "tg-svg" not in html


def test_kicker_is_only_the_table_without_a_poster_title():
    assert '<p class="rg-kicker">Table 01</p>' in page({**E, "poster": None})


def _with(term_id="t:a", persons=("P1", "P2"), icon=NO_ICON):
    g = {"terms": [{"id": term_id, "label": "Lantern", "weight": 1, "persons": list(persons)}],
         "themes": [{"id": term_id + "th", "name": "Light", "term_ids": [term_id]}],
         "persons": list(persons)}
    return render_svg(g, "map", icon)


def test_hostile_term_id_appears_only_escaped():
    svg = _with(term_id='x"><script>alert(1)</script>')
    assert "<script>" not in svg and '"><script' not in svg
    assert "&quot;&gt;&lt;script&gt;" in svg


def test_malformed_seats_are_dropped_without_error():
    svg = _with(persons=('P9"', "X1", "P1"))
    assert 'P9"' not in svg and "X1" not in svg
    assert svg.count('class="tg-seat tg-seat-1"') == 1


SVG_ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"%s><path d="M0 0"/>%s</svg>'


def test_icon_with_event_handler_is_not_inlined():
    svg = _with(icon=lambda seat: SVG_ICON % (' onload="alert(1)"', ""))
    assert "onload" not in svg and 'class="tg-seat tg-seat-1"' in svg and "tg-seat-icon" not in svg


def test_icon_with_script_is_not_inlined():
    svg = _with(icon=lambda seat: SVG_ICON % ("", "<script>alert(1)</script>"))
    assert "<script" not in svg and 'class="tg-seat tg-seat-1"' in svg and "tg-seat-icon" not in svg


def test_safe_svg_icon_is_inlined():
    assert "tg-seat-icon" in _with(icon=lambda seat: SVG_ICON % ("", ""))
