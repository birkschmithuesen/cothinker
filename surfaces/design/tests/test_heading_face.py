"""Issue #409 / ADR 0036: headings on every surface use the display face
(`--ct-font-display`, Unbounded 800); body text stays on `--ct-font-sans`, and
no surface names a font literal.

    python3 -m pytest -q surfaces/design/tests/test_heading_face.py
"""
from __future__ import annotations

import re

import pytest

from surfaces.design.build import REPO_ROOT

S = "surfaces/"

#: surface stylesheet -> the selectors that are headings there (theme names on
#: the wall and the transition word count as headings).
HEADINGS = {
    S + "guest_view/static/guest_view.css": [
        ".rg-title", ".rg-ptitle", ".rg-ph-table", ".rg-cap-title",
        ".rg-prologue .app-story-heading", ".rg-prologue .app-ending",
        ".app-story-heading", ".app-card-title", ".tg-theme text", "body.lp h1",
        "body.lp .sub"],
    S + "external_display/static/wall-theme.css": [
        ".wall-hint", ".wall-phase-timer-digits", ".wall-wifi-heading"],
    S + "meet_dev/style.css": ["h1", "h2"],
    S + "meeting_chat/style.css": ["h1"],
    S + "operator_console/style.css": ["h1", "h2"],
    S + "quote_wall/static/curation.css": ["h1"],
    S + "quote_wall/static/station.css": ["h1"],
    S + "room_display/style.css": ["#headline", "h2", "h3"],
    S + "inscribe_production/monitor.css": ["h1", ".monitor-card h2", ".monitor-card h3", ".ticker-content h3"],
    S + "inscribe_production/look-dark.css": [
        "h1", "h2", "h3", ".sheet-inhalt h3", "#ux-ansage b", ".phasenav-aktuell"],
}

DISPLAY = "var(--ct-font-display)"
#: wall-theme.css names the face once, in a custom property.
ALIASES = {"var(--heading-font)", "var(--display-font)"}

#: Byte-pinned extractions of the previous application: not authored here,
#: the display face is applied by the authored look files that load after them.
PINNED = ("surfaces/inscribe_production/static/",)


def _rules(path: str):
    text = re.sub(r"/\*.*?\*/", "", (REPO_ROOT / path).read_text(encoding="utf-8"), flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", text):
        yield [s.strip() for s in m.group(1).split(",")], m.group(2)


def _decl(body: str, prop: str):
    found = re.findall(rf"(?:^|[;\s]){prop}\s*:\s*([^;]+)", body)
    return found[-1].strip() if found else None


def _resolve(path: str, value: str) -> str:
    if value in ALIASES:
        name = value[4:-1]
        for sels, body in _rules(path):
            if ":root" in sels and _decl(body, name):
                return _decl(body, name)
    return value


@pytest.mark.parametrize("path,selector", [(p, s) for p, sels in HEADINGS.items() for s in sels])
def test_heading_selector_resolves_to_the_display_face(path, selector):
    faces, weights = [], []
    for sels, body in _rules(path):
        if selector in sels:
            if _decl(body, "font-family"):
                faces.append(_resolve(path, _decl(body, "font-family")))
            if _decl(body, "font-weight"):
                weights.append(_decl(body, "font-weight"))
    assert faces, f"{path}: {selector} sets no font-family"
    assert faces[-1] == DISPLAY, f"{path}: {selector} -> {faces[-1]}"
    # Unbounded ships in 800 only: any other weight would be synthesised.
    assert set(weights) <= {"800"}, f"{path}: {selector} weights {weights}"


def test_no_surface_stylesheet_names_a_font_literal():
    offenders = []
    for path in sorted((REPO_ROOT / "surfaces").rglob("*.css")):
        rel = path.relative_to(REPO_ROOT).as_posix()
        if path.name == "tokens.css" or rel.startswith(PINNED):
            continue
        for sels, body in _rules(rel):
            for prop in ("font-family",):
                v = _decl(body, prop)
                if v and not re.fullmatch(r"var\(--[a-z-]+\)|inherit", v):
                    offenders.append(f"{rel}: {sels[0]} {prop}: {v}")
    assert not offenders, offenders


def test_body_text_and_chat_stay_on_the_sans_face():
    # the base rule of each surface keeps the sans token, never the display one
    for path in ("surfaces/guest_view/static/guest_view.css", "surfaces/meeting_chat/style.css",
                 "surfaces/operator_console/style.css", "surfaces/room_display/style.css"):
        text = (REPO_ROOT / path).read_text(encoding="utf-8")
        assert "font-family: var(--ct-font-sans)" in text, path
        body = [b for sels, b in _rules(path) if "body" in sels]
        assert body and all(DISPLAY not in b for b in body), path


def test_wall_heading_and_theme_label_fonts_are_the_display_face_and_labels_stay_sans():
    path = S + "external_display/static/wall-theme.css"
    root = {}
    for sels, body in _rules(path):
        if ":root" in sels:
            for k, v in re.findall(r"(--[a-z-]+)\s*:\s*([^;]+)", body):
                root[k] = v.strip()
    assert root["--heading-font"] == DISPLAY
    assert root["--theme-label-font"] == "var(--heading-font)"
    assert root["--theme-label-font-weight"] == "800"
    assert root["--label-font"] == "var(--ct-font-sans)"
