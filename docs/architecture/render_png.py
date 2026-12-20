#!/usr/bin/env python3
# CoThinker — render the architecture diagram PNG from its HTML source
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Render `arch-en-v3.html` to `arch-en-v3.png` with headless Chromium and
record both file hashes in `arch-en-v3.render.json`, which
`tests/test_architecture_diagram.py` checks. Needs `playwright` and its
Chromium (`playwright install chromium`); the test suite itself does not.

    python3 docs/architecture/render_png.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "arch-en-v3"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    from playwright.sync_api import sync_playwright  # lazy: maintainer-only dependency

    html, png = HERE / f"{NAME}.html", HERE / f"{NAME}.png"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1500, "height": 900})
        page.goto(html.as_uri())
        page.screenshot(path=str(png), full_page=True)
        inv = HERE / "blocks-inventory.html"  # no hash record: a test pins its text, not its pixels
        page.goto(inv.as_uri())
        page.screenshot(path=str(inv.with_suffix(".png")), full_page=True)
        browser.close()
    record = {"html_sha256": "sha256:" + sha256(html), "png_sha256": "sha256:" + sha256(png)}  # prefix: bare hex trips detect-secrets
    (HERE / f"{NAME}.render.json").write_text(json.dumps(record, indent=2) + "\n")
    print(f"wrote {png.name} and {NAME}.render.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
