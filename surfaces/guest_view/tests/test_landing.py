"""Landing page from instance content (issue #381)."""
from __future__ import annotations

import json
from pathlib import Path

from surfaces.guest_view import landing

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"


def test_example_instance_landing_renders_its_content():
    data = landing.load_landing(EXAMPLE)
    html = landing.render_landing(data)
    assert f'<p class="kicker">{data["kicker"]}</p>' in html
    assert f"<h1>{data['title']}</h1>" in html
    assert '<p class="sub">' + "<br>".join(data["sub"]) + "</p>" in html
    assert html.count("<main class=\"text\">") == 1
    assert all(f"<p>{p}</p>" in html for p in data["paragraphs"])
    assert "".join(f"<span>{x}</span>" for x in data["footer"]) in html
    assert '<body class="lp">' in html


def test_no_word_of_the_page_lives_in_the_module():
    src = (REPO / "surfaces" / "guest_view" / "landing.py").read_text(encoding="utf-8")
    data = landing.load_landing(EXAMPLE)
    for word in (data["title"], data["kicker"], data["footer"][0]):
        assert word not in src


def _instance(tmp_path, **extra):
    d = tmp_path / "content" / "guest-view"
    d.mkdir(parents=True)
    base = json.loads((EXAMPLE / "content" / "guest-view" / "landing.json").read_text(encoding="utf-8"))
    (d / "landing.json").write_text(json.dumps({**base, **extra}), encoding="utf-8")
    return d


def test_photo_with_alt_and_size(tmp_path):
    d = _instance(tmp_path, photo={"file": "room.jpg", "width": 1600, "height": 889, "alt": "The room"})
    (d / "room.jpg").write_bytes(b"jpg")
    html = landing.render_landing(landing.load_landing(tmp_path))
    assert '<figure><img src="room.jpg" width="1600" height="889" alt="The room"></figure>' in html
    assert landing.landing_photo(tmp_path, "room.jpg") == d / "room.jpg"
    assert landing.landing_photo(tmp_path, "../room.jpg") is None
    assert landing.landing_photo(tmp_path, "other.jpg") is None


def test_photo_name_with_slash_is_never_served(tmp_path):
    d = _instance(tmp_path, photo={"file": "sub/room.jpg", "width": 1, "height": 1, "alt": "x"})
    (d / "sub").mkdir()
    (d / "sub" / "room.jpg").write_bytes(b"jpg")
    assert landing.landing_photo(tmp_path, "sub/room.jpg") is None


def test_nowrap_sub_line(tmp_path):
    _instance(tmp_path, sub=["One", ["Two words", "nowrap"], "Three"])
    html = landing.render_landing(landing.load_landing(tmp_path))
    assert '<p class="sub">One<br><span class="nw">Two words</span><br>Three</p>' in html


def test_no_landing_content_is_none(tmp_path):
    assert landing.load_landing(tmp_path) is None
    assert landing.load_landing(None) is None


def test_landing_links_token_css_before_page_css():
    html = landing.render_landing(landing.load_landing(EXAMPLE))
    assert html.index('href="/results/tokens.css"') < html.index('href="/results/guest_view.css"')
    assert "<style" not in html


def test_robots_meta_forbids_index_follow_and_archive():
    html = landing.render_landing(landing.load_landing(EXAMPLE))
    assert '<meta name="robots" content="noindex, nofollow, noarchive">' in html
