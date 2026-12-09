import re
from pathlib import Path

import pytest

CSS_PATH = Path(__file__).resolve().parents[1] / "static" / "feedback.css"
CSS = CSS_PATH.read_text(encoding="utf-8")
CODE = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)


def test_every_declared_token_exists():
    tokens = (CSS_PATH.parents[1] / "tokens.css").read_text(encoding="utf-8")
    declared = set(re.findall(r"(--ct-[a-z0-9-]+)\s*:", tokens))
    used = set(re.findall(r"var\((--ct-[a-z0-9-]+)", CODE))
    assert used and used <= declared, used - declared


def test_no_colour_literals():
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", CODE)
    assert not re.search(r"(?<![-\w])(white|black|gray|grey)(?![-\w])", CODE)


def test_no_font_literals():
    for fam in re.findall(r"font-family\s*:\s*([^;]+);", CODE):
        assert "var(--ct-font-" in fam, fam
    assert "sans-serif" not in CODE


def test_no_pixel_or_rem_literals_for_type_and_spacing():
    for prop in ("font-size", "padding", "margin", "gap", "border-radius"):
        for value in re.findall(rf"(?<![-\w]){prop}\s*:\s*([^;]+);", CODE):
            assert not re.search(r"\d(px|rem|em)\b", value), (prop, value)
