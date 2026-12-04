#!/usr/bin/env python3
# CoThinker - agent HTML for a screen, on order
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software under the GNU Affero General Public
# License, version 3. It comes WITHOUT ANY WARRANTY. See LICENSE.
"""The call lane may answer with a fenced block tagged with a screen name
(issue #314), the sibling of the `BILD:` line (`gateway/stage_image.py`):

    ```screen:wall-left
    <!doctype html> ...
    ```

`screen:all` targets every connected screen. The lane extracts the blocks
and hands them to the `screens` block, which stores them in the session
folder; the call lane itself never writes a file. This module only parses:
whether a screen exists, how big the HTML may be and where it is stored are
the block's decisions (`blocks/screens`).
"""
from __future__ import annotations

import re

# One fence of three or more backticks (a longer fence may contain shorter
# ones), info string `screen:<name>`, body up to a closing fence at least as
# long. The name pattern is the same as the block's NAME_RE.
_FENCE = re.compile(
    r"^[ \t]*(?P<fence>`{3,})[ \t]*screen:(?P<name>[a-z0-9][a-z0-9-]{0,31})[ \t]*\n"
    r"(?P<body>.*?)\n?[ \t]*(?P=fence)[ \t]*$",
    re.MULTILINE | re.DOTALL)


def extract_blocks(text: str) -> tuple[str, list[tuple[str, str]]]:
    """`(text without the screen blocks, [(target, html), ...])`.

    A target named twice keeps only its LAST block (one answer, one new
    revision per screen)."""
    found: dict[str, str] = {}
    for m in _FENCE.finditer(text or ""):
        found.pop(m["name"], None)
        found[m["name"]] = m["body"]
    if not found:
        return text, []
    rest = _FENCE.sub("", text)
    rest = re.sub(r"\n{3,}", "\n\n", rest).strip()
    return rest, list(found.items())
