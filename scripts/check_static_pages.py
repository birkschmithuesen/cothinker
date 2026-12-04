#!/usr/bin/env python3
# CoThinker — fail when a built page loads a resource from a foreign host
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Usage: scripts/check_static_pages.py <dir>

Scans every *.html under <dir> for resources the browser loads on its own
(`src=` on any tag, `href=` on <link>) that point at an absolute http(s)
URL. Plain navigation links (<a href>) and XML namespaces are not loads and
are ignored. Also scans every *.js for `src: "https://…"` assignments (an
image or script URL a bundle loads at run time). Prints each hit and exits 1
if there is one.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urlparse

SRC = re.compile(r"""\bsrc\s*=\s*["']?(https?://[^"'\s>]+)""", re.I)
LINK = re.compile(r"""<link\b[^>]*?\bhref\s*=\s*["']?(https?://[^"'\s>]+)""", re.I)


# In a script, `src:"https://…"` / `src="https://…"` / `.src="https://…"` is a
# resource the code hands to an <img>/<script>. `href` is left out: in the
# bundles it is a navigation link, not a load.
JS_SRC = re.compile(r"""\bsrc["']?\s*[:=]\s*["'](https?://[^"'\s]+)""", re.I)


def foreign_references(root: Path) -> list[tuple[Path, str, str]]:
    found = []
    scans = (("*.html", (SRC, LINK)), ("*.js", (JS_SRC,)))
    for glob, patterns in scans:
        for page in sorted(Path(root).rglob(glob)):
            text = page.read_text(encoding="utf-8", errors="replace")
            for pattern in patterns:
                for match in pattern.finditer(text):
                    url = match.group(1)
                    found.append((page, url, urlparse(url).hostname or ""))
    return found


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    found = foreign_references(Path(argv[1]))
    for page, url, _host in found:
        print(f"{page}: loads {url}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
