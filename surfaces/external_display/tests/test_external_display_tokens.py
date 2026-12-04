"""Issue #299: the External Display reads every colour from the design tokens.

    python3 -m pytest -q surfaces/external_display/tests/test_external_display_tokens.py
"""
from __future__ import annotations

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "static"
HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
GENERATED = {"tokens.css", "tokens.json"}
PAGES = ("wall.html", "floor.html", "room.html", "projection.html")


def _own_files():
    return [p for p in sorted(STATIC.iterdir())
            if p.suffix in {".css", ".js", ".html"} and p.name not in GENERATED
            and p.name != "cytoscape.min.js"]


def test_no_hex_colour_outside_the_generated_token_files():
    hits = {p.name: HEX.findall(p.read_text(encoding="utf-8")) for p in _own_files()}
    assert {k: v for k, v in hits.items() if v} == {}


def test_every_page_uses_the_display_theme_and_loads_tokens_first():
    for name in PAGES:
        html = (STATIC / name).read_text(encoding="utf-8")
        assert 'data-theme="display"' in html, name
        assert '/static/tokens.css' in html, name
        if "wall-theme.css" in html:
            assert html.index("/static/tokens.css") < html.index("wall-theme.css"), name


def test_ct_tokens_used_by_the_surface_are_all_defined():
    defined = set(re.findall(r"(--ct-[a-z0-9-]+)\s*:", (STATIC / "tokens.css").read_text(encoding="utf-8")))
    used = set()
    for p in _own_files():
        used |= set(re.findall(r"--ct-[a-z0-9-]+", p.read_text(encoding="utf-8")))
    assert used - defined == set()
