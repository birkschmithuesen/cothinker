# CoThinker — surfaces/screens: the sandbox rules for agent HTML (issue #314)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Agent HTML is untrusted. Two walls, both required:

1. The page loads it into an iframe whose `sandbox` is exactly
   `IFRAME_SANDBOX` -- scripts may run, but never with the page's origin
   (`allow-same-origin` is absent), so the content cannot read cookies or
   call the API as the page.
2. The content route answers with `CONTENT_HEADERS`: a CSP without any
   network access (`default-src 'none'`, `connect-src 'none'`, no frames,
   no forms, no `<base>`) and its own `sandbox allow-scripts`, so opening the
   content URL directly is just as locked.

`tests/` pins both; adding `allow-same-origin` to either turns a named test
red.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

# Pinned equal to `blocks.screens.NAME_RE` by a test (a surface does not
# import a block package).
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")

IFRAME_SANDBOX = "allow-scripts"

CSP = "; ".join((
    "default-src 'none'",
    "script-src 'unsafe-inline'",
    "style-src 'unsafe-inline'",
    "img-src data: blob:",
    "font-src data:",
    "media-src data: blob:",
    "connect-src 'none'",
    "frame-src 'none'",
    "form-action 'none'",
    "base-uri 'none'",
    "sandbox allow-scripts",
))

CONTENT_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def read_content(session_dir: Optional[Path], name: str) -> Optional[str]:
    """The stored HTML of screen `name`, or None (no session, a name that is
    not a plain screen name, nothing stored)."""
    if session_dir is None or not NAME_RE.match(name or ""):
        return None
    try:
        return (Path(session_dir) / "screens" / name / "index.html").read_text(
            encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
