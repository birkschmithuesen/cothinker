# CoThinker — guest view reference images: the render that produced them (issue #84)
"""Render every state of surfaces/guest_view/states.toml to the reference PNGs.

    python3 surfaces/guest_view/reference/render_references.py

Phone: 390x844 at device scale 2. Desktop: 1440x900 at scale 1. Full page.
Needs Playwright with Chromium; run by a reviewer, never by the test suite.
"""
from __future__ import annotations

import tomllib
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
DEVICES = {
    "phone": dict(viewport={"width": 390, "height": 844}, device_scale_factor=2),
    "desktop": dict(viewport={"width": 1440, "height": 900}, device_scale_factor=1),
}


def main() -> None:
    states = tomllib.loads((REPO / "surfaces/guest_view/states.toml").read_text())["states"]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for state in states:
            for device, kw in DEVICES.items():
                page = browser.new_page(**kw)
                page.goto(f"file://{REPO}/surfaces/guest_view/static/states/{state}/index.html")
                page.wait_for_timeout(300)
                page.screenshot(path=str(OUT / f"{state}__{device}.png"), full_page=True)
                page.close()
                print(state, device)
        browser.close()


if __name__ == "__main__":
    main()
