# CoThinker — External Display reference images: the render that produced them (issue #82)
"""Render every state of surfaces/external_display/states.toml to the reference PNGs.

    python3 surfaces/external_display/reference/render_references.py

Uses the design gate's renderer on the example instance (wall 10800x1050, floor 3600x2000,
room 1920x1080, meeting graph and timer 1280x800), dark default look. Needs Playwright with
Chromium; run by a reviewer, never by the test suite. Takes about 25 minutes.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from tools.design_gate.render_external_display import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main([str(Path(__file__).resolve().parent), "--no-sheet"]))
