"""Issue #329 / ADR 0023: the default look's Fira Sans / Fira Mono files are shipped.

    python3 -m pytest -q surfaces/design/tests/test_fonts.py

The font files live in ONE place, `surfaces/design/fonts/`. Every surface that
serves its own folder reaches them through a `fonts` symlink next to its
generated `tokens.css`; the External Display serves them through its own
`/wall|floor|room/static/fonts/` routes from the same directory.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from surfaces.design.build import REPO_ROOT, render_css, resolve_tokens
from surfaces.design.tests.test_no_hardcoded_colors import GENERATED_SURFACE_COPIES

FONT_DIR = REPO_ROOT / "surfaces" / "design" / "fonts"
URL = re.compile(r'url\("([^"]+\.woff2)"\)')
FACE = re.compile(r"@font-face\s*\{([^}]*)\}")


def _faces(css: str) -> list[dict]:
    faces = []
    for body in FACE.findall(css):
        faces.append({
            "family": re.search(r'font-family:\s*"([^"]+)"', body).group(1),
            "weight": int(re.search(r"font-weight:\s*(\d+)", body).group(1)),
            "url": URL.search(body).group(1),
            "range": (re.search(r"unicode-range:\s*([^;]+);", body) or [None, None])[1],
        })
    return faces


def _fresh_css() -> str:
    return render_css(resolve_tokens(repo_root=REPO_ROOT, instance=None))


def test_faces_cover_the_required_weights():
    seen = {(f["family"], f["weight"]) for f in _faces(_fresh_css())}
    assert seen == {("Archivo", 400), ("Archivo", 500), ("Archivo", 600),
                    ("Unbounded", 800),
                    ("Fira Sans", 400), ("Fira Sans", 500), ("Fira Sans", 600), ("Fira Sans", 700),
                    ("Fira Mono", 400)}


def test_archivo_faces_are_split_into_latin_and_latin_ext_by_unicode_range():
    archivo = [f for f in _faces(_fresh_css()) if f["family"] == "Archivo"]
    assert len(archivo) == 6
    assert all(f["range"] for f in archivo)
    assert {Path(f["url"]).name.split("-", 2)[2] for f in archivo} == {"latin.woff2", "latin-ext.woff2"}


def test_header_no_longer_claims_the_fonts_are_missing():
    css = _fresh_css().lower()
    assert "not shipped" not in css


def test_every_font_a_face_names_exists_next_to_each_tokens_css_copy():
    for name in GENERATED_SURFACE_COPIES:
        surface = REPO_ROOT / "surfaces" / name
        for face in _faces((surface / "tokens.css").read_text(encoding="utf-8")):
            if name == "external_display/static":
                # served by app.py's own /<surface>/static/fonts/ routes
                served = FONT_DIR / Path(face["url"]).name
            else:
                served = surface / face["url"]
            assert served.is_file(), f"{name}: {face['url']}"
    for face in _faces((REPO_ROOT / "surfaces/design/tokens.css").read_text(encoding="utf-8")):
        assert (REPO_ROOT / "surfaces/design" / face["url"]).is_file(), face["url"]


def test_external_display_serves_fonts_from_the_shared_directory():
    from surfaces.external_display import app
    assert app.FONT_DIR == FONT_DIR


def test_licence_text_is_shipped_with_the_fonts():
    text = (FONT_DIR / "LICENSE").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in text


def test_provenance_checksums_match_the_files():
    prov = json.loads((FONT_DIR / "PROVENANCE.json").read_text(encoding="utf-8"))
    assert prov["licence"] == "SIL OFL 1.1"
    names = {f["file"] for f in prov["files"]}
    assert names == {"fira-sans-400.woff2", "fira-sans-500.woff2", "fira-sans-600.woff2",
                     "fira-sans-700.woff2", "fira-mono-400.woff2"}
    for entry in prov["files"]:
        assert entry["source_url"].startswith("https://raw.githubusercontent.com/mozilla/Fira/4.202/")
        assert hashlib.sha256((FONT_DIR / entry["file"]).read_bytes()).hexdigest() == entry["sha256"]
    assert hashlib.sha256((FONT_DIR / "LICENSE").read_bytes()).hexdigest() == prov["licence_sha256"]


def test_archivo_is_shipped_with_licence_and_provenance():
    prov = json.loads((FONT_DIR / "PROVENANCE.json").read_text(encoding="utf-8"))
    archivo = prov["archivo"]
    assert archivo["licence"] == "SIL OFL 1.1"
    names = {f["file"] for f in archivo["files"]}
    assert names == {f"archivo-{w}-{s}.woff2" for w in (400, 500, 600) for s in ("latin", "latin-ext")}
    for entry in archivo["files"]:
        assert hashlib.sha256((FONT_DIR / entry["file"]).read_bytes()).hexdigest() == entry["sha256"]
    licence = FONT_DIR / archivo["licence_file"]
    assert "SIL Open Font License" in licence.read_text(encoding="utf-8")
    assert hashlib.sha256(licence.read_bytes()).hexdigest() == archivo["licence_sha256"]


def test_adr_0023_is_accepted():
    adr = (REPO_ROOT / "docs/adr/0023-design-tokens.md").read_text(encoding="utf-8")
    assert "- **Status:** accepted" in adr  # "accepted, amended by ADR 0033" still starts so
    readme = (REPO_ROOT / "docs/adr/README.md").read_text(encoding="utf-8")
    row = next(line for line in readme.splitlines() if "0023-design-tokens.md" in line)
    assert "| accepted" in row
