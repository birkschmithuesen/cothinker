# CoThinker — the architecture PNG is rendered from the committed HTML
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`docs/architecture/arch-en-v3.png` is generated from
`docs/architecture/arch-en-v3.html` by `docs/architecture/render_png.py`,
which records both file hashes in `arch-en-v3.render.json`. This test fails
when either file changed without a re-render, and when the README does not
embed the diagram.

python3 -m pytest -q tests/test_architecture_diagram.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ARCH = REPO / "docs" / "architecture"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_png_was_rendered_from_the_committed_html():
    record = json.loads((ARCH / "arch-en-v3.render.json").read_text())
    assert record["html_sha256"] == "sha256:" + sha256(ARCH / "arch-en-v3.html"), (
        "the HTML changed after the last render: run "
        "`python3 docs/architecture/render_png.py`"
    )
    assert record["png_sha256"] == "sha256:" + sha256(ARCH / "arch-en-v3.png"), (
        "the PNG changed without a render: run `python3 docs/architecture/render_png.py`"
    )


def test_readme_embeds_the_diagram_near_the_top():
    text = (REPO / "README.md").read_text()
    pos = text.find("](docs/architecture/arch-en-v3.png)")
    assert 0 <= pos < 4000, "README.md must embed arch-en-v3.png near the top"


def test_diagram_marks_target_parts_visibly():
    html = (ARCH / "arch-en-v3.html").read_text()
    assert "not built" in html.lower() or "target" in html.lower()
    assert 'class="legend"' in html


def test_diagram_uses_the_plugin_and_kernel_wording():
    import re
    html = (ARCH / "arch-en-v3.html").read_text()
    body = re.sub(r"<style>.*?</style>", "", html, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", body).lower()
    assert not re.search(r"\bblocks?\b", text), "the diagram still says 'block' (ADR 0038)"
    assert "event bus" not in text
    assert "plugin" in text and "kernel" in text
