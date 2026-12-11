"""Issue #382 (G14) / ADR 0023: the transition headings use Unbounded 800 as a
design token (`--ct-font-display`), never as a literal in the surface.

    python3 -m pytest -q surfaces/design/tests/test_display_font.py
"""
from __future__ import annotations

import hashlib
import json
import re

from surfaces.design.build import REPO_ROOT, render_css, resolve_tokens
from surfaces.design.tests.test_fonts import FONT_DIR, _faces
from surfaces.design.tests.test_no_hardcoded_colors import GENERATED_SURFACE_COPIES

STATIC = REPO_ROOT / "surfaces" / "external_display" / "static"


def _css() -> str:
    return render_css(resolve_tokens(repo_root=REPO_ROOT, instance=None))


def test_display_token_and_unbounded_800_faces_are_generated():
    css = _css()
    assert re.search(r'--ct-font-display:\s*"Unbounded",\s*[^;]+;', css)
    faces = [f for f in _faces(css) if f["family"] == "Unbounded"]
    assert {f["weight"] for f in faces} == {800}
    assert {f["url"].rsplit("/", 1)[1] for f in faces} == {
        "unbounded-800-latin.woff2", "unbounded-800-latin-ext.woff2"}
    assert all(f["range"] for f in faces)


def test_every_tokens_css_copy_carries_the_display_token():
    for name in GENERATED_SURFACE_COPIES:
        text = (REPO_ROOT / "surfaces" / name / "tokens.css").read_text(encoding="utf-8")
        assert "--ct-font-display:" in text, name
    assert "--ct-font-display:" in (REPO_ROOT / "surfaces/design/tokens.css").read_text(encoding="utf-8")


def test_unbounded_is_shipped_with_licence_and_provenance():
    prov = json.loads((FONT_DIR / "PROVENANCE.json").read_text(encoding="utf-8"))["unbounded"]
    assert prov["licence"] == "SIL OFL 1.1"
    assert "googlefonts/unbounded" in prov["upstream"]
    assert {f["file"] for f in prov["files"]} == {"unbounded-800-latin.woff2", "unbounded-800-latin-ext.woff2"}
    for entry in prov["files"]:
        assert hashlib.sha256((FONT_DIR / entry["file"]).read_bytes()).hexdigest() == entry["sha256"]
    licence = FONT_DIR / prov["licence_file"]
    assert "SIL OPEN FONT LICENSE" in licence.read_text(encoding="utf-8").upper()
    assert hashlib.sha256(licence.read_bytes()).hexdigest() == prov["licence_sha256"]


def test_third_party_lists_the_unbounded_licence_file():
    text = (REPO_ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8")
    assert "surfaces/design/fonts/LICENSE-OFL-Unbounded.txt" in text


def test_transition_word_uses_the_display_token_variable():
    theme = (STATIC / "wall-theme.css").read_text(encoding="utf-8")
    assert re.search(r"--display-font:\s*var\(--ct-font-display\)", theme)
    js = (STATIC / "wall.js").read_text(encoding="utf-8")
    word = js[js.index("roomModeWordEl = document.createElement"):]
    word = word[:word.index("roomModeSentenceEl = document.createElement")]
    assert 'fontFamily: "var(--display-font)"' in word
    assert 'fontSize: "min(16vw, 20vh)"' in word
    assert 'fontWeight: "800"' in word
    assert re.search(r"fonts\.load\([^)]*--display-font", js)


def test_no_literal_unbounded_in_the_surface_code():
    for path in list(STATIC.glob("*.js")) + list(STATIC.glob("*.html")) + [STATIC / "wall-theme.css"]:
        assert "unbounded" not in path.read_text(encoding="utf-8").lower(), path.name
