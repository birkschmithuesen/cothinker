"""Overview page /results/ (port of the previous results server's gallery, issue #381)."""
from __future__ import annotations

import re

from surfaces.guest_view.pages import render_results_page
from surfaces.guest_view.strings import Strings

S = Strings(None).for_language("en")


def e(nn, poster=True):
    return {"table": nn, "version": 2, "language": "en", "narration": "n", "lines": [], "ending": "",
            "poster": {"title": "T", "titled": True, "version": 2, "served": f"tisch-{nn}-v2-titled.png",
                       "width": 768, "height": 1088} if poster else None,
            "graph": {"terms": [], "themes": [], "persons": []}}


def page(*es):
    return render_results_page(list(es), S, "en")


def test_header_kicker_title_intro_and_footer():
    html = page()
    for cls, key in (("rg-kicker", "results_kicker"), ("rg-title", "results_title"),
                     ("rg-intro", "results_intro")):
        assert f'class="{cls}">' in html, cls
    assert '<footer class="rg-footer"><p>' in html
    assert S["results_title"] in html and S["results_intro"] in html


def test_empty_text_shown_only_without_entries():
    assert '<p class="rg-empty">' + S["results_empty"] in page()
    assert '<p class="rg-empty" hidden>' in page(e("01"))


def test_one_slide_per_entry_linking_to_its_prologue():
    html = page(e("01"), e("03"))
    assert re.findall(r'<li class="rg-slide" id="t-(\d\d)"', html) == ["01", "03"]
    assert '<a class="rg-link" href="tisch/01/"' in html


def test_cta_on_every_slide():
    assert page(e("01"), e("02")).count('<span class="rg-cap-cta">' + S["results_open"]) == 2


def test_nav_arrows_and_one_dot_per_entry_only_with_more_than_one():
    many = page(e("01"), e("02"), e("03"))
    assert 'class="rg-arrow rg-prev"' in many and 'class="rg-arrow rg-next"' in many
    assert len(re.findall(r'<a class="rg-dot" href="#t-\d\d" data-i="\d"', many)) == 3
    assert "rg-nav" not in page(e("01"))


def test_titled_poster_caption_does_not_repeat_the_title():
    assert "rg-cap-title" not in page(e("01"))


def test_poster_image_is_the_served_file():
    assert 'src="plakat/tisch-01-v2-titled.png"' in page(e("01"))


def test_placeholder_slide_without_poster_shows_table_and_story_heading():
    html = page(e("01", poster=False))
    assert '<span class="rg-ph-table">Table 01</span>' in html
    assert f'<span class="rg-ph-title">{S["story_heading"]}</span>' in html


def test_page_loads_tokens_before_its_css_and_the_carousel_script():
    html = page()
    assert html.index('href="tokens.css"') < html.index('href="guest_view.css"')
    assert '<script src="results.js"></script>' in html
