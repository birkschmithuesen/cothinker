# CoThinker — surfaces/feedback_recorder/build_states.py: the design gate state page (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Writes `static/states/feedback.html`: the page for table 01, seat 1, with its assets
beside it so it opens from `file://`: `python3 -m surfaces.feedback_recorder.build_states`."""
from __future__ import annotations

from pathlib import Path

from .app import render_page

HERE = Path(__file__).resolve().parent
OUT = HERE / "static" / "states" / "feedback.html"


def render_state() -> str:
    page = render_page("01", "1")
    return (page.replace('href="/feedback/tokens.css"', 'href="../../tokens.css"')
            .replace('href="/feedback/feedback.css"', 'href="../feedback.css"')
            .replace('src="/feedback/feedback.js"', 'src="../feedback.js"'))


def main() -> None:
    OUT.write_text(render_state(), encoding="utf-8")
    print("wrote static/states/feedback.html")


if __name__ == "__main__":
    main()
