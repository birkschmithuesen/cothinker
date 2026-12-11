# CoThinker — tests for the guest view state pages (issue #272)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Every state page loads the token stylesheet and every local image exists."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
STATES = HERE.parent / "static" / "states"
PAGES = sorted(STATES.glob("*/index.html"))


def _refs(html: str, tag: str, attr: str) -> list[str]:
    return [m for m in re.findall(rf"<{tag}\b[^>]*?\b{attr}=\"([^\"]+)\"", html)]


def test_there_are_eleven_state_pages():
    assert len(PAGES) == 11


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.name)
def test_page_links_tokens_before_guest_view_css(page):
    html = page.read_text(encoding="utf-8")
    links = _refs(html, "link", "href")
    assert "../../../tokens.css" in links
    assert "../../guest_view.css" in links
    assert links.index("../../../tokens.css") < links.index("../../guest_view.css")


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.name)
def test_local_images_exist(page):
    for src in _refs(page.read_text(encoding="utf-8"), "img", "src"):
        if re.match(r"^(https?:|data:|//)", src):
            continue
        assert (page.parent / src).is_file(), f"{page.parent.name}: missing {src}"



@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.name)
def test_linked_assets_exist(page):
    html = page.read_text(encoding="utf-8")
    refs = _refs(html, "link", "href") + _refs(html, "script", "src")
    assert refs
    for ref in refs:
        assert (page.parent / ref).is_file(), f"{page.parent.name}: missing {ref}"
