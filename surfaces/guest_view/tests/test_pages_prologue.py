"""Prologue page /results/tisch/NN/ and its text file (issue #381)."""
from __future__ import annotations

from surfaces.guest_view.pages import render_results_prologue_page, render_text, wrap_verbatim
from surfaces.guest_view.strings import Strings

S = Strings(None).for_language("en")
E = {"table": "01", "version": 2, "language": "en", "narration": "At dawn.",
     "lines": [{"role": "KEEPER", "text": "Someone will come.", "verbatim": [[0, 7]]},
               {"role": "WEAVER", "text": "We wait.", "verbatim": []}],
     "ending": "…",
     "poster": {"title": "Harbour", "titled": True, "version": 2, "served": "tisch-01-v2-titled.png",
                "width": 768, "height": 1088},
     "graph": {"terms": [], "themes": [], "persons": []}}


def page(entry=E):
    return render_results_prologue_page(entry, S, "en")


def test_every_line_has_its_role_prefix():
    html = page()
    assert '<p class="app-line"><span class="app-role">KEEPER:</span> ' in html
    assert '<span class="app-role">WEAVER:</span> We wait.</p>' in html


def test_narration_and_ending():
    assert '<p class="app-narration">At dawn.</p>' in page()
    assert '<p class="app-ending">…</p>' in page()


def test_verbatim_range_is_wrapped_and_overlaps_are_skipped():
    assert wrap_verbatim("Someone will", [[0, 7]]) == '<span class="app-verbatim">Someone</span> will'
    assert wrap_verbatim("abcdef", [[0, 4], [2, 6]]) == '<span class="app-verbatim">abcd</span>ef'


def test_top_nav_back_to_posters_and_to_the_thought_map():
    html = page()
    assert '<a class="rg-back" href="../../#t-01">← All posters</a>' in html
    assert '<a class="rg-back rg-graph-link" href="graph/">Thought map →</a>' in html


def test_bottom_nav_and_footer():
    html = page()
    assert html.count('href="../../#t-01"') == 2
    assert '<footer class="rg-footer">' in html


def test_heading_is_the_poster_title_and_kicker_names_table_and_story():
    html = page()
    assert '<h1 class="rg-ptitle">Harbour</h1>' in html
    assert '<p class="rg-kicker">Table 01 · Prologue</p>' in html


def test_titled_poster_marks_the_body():
    assert '<body class="rg-prologue rg-titled">' in page()
    assert '<body class="rg-prologue">' in page({**E, "poster": None})


def test_poster_pending_placeholder():
    assert 'class="app-poster-placeholder" role="img" aria-label="Poster still coming"' in page({**E, "poster": None})


def test_save_link_points_to_the_text_file():
    assert '<p class="app-actions"><a href="../01.txt" download>Save as text</a></p>' in page()


def test_text_file_has_heading_narration_role_lines_ending_title_footer():
    txt = render_text(E, S)
    assert txt.splitlines()[:3] == ["Table 01 – prologue", "", "At dawn."]
    assert "KEEPER: Someone will come." in txt and txt.rstrip().endswith(S["txt_footer"])
    assert "Poster title: Harbour" in txt
