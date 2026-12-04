#!/usr/bin/env python3
# CoThinker — floor projection: the text-free demo build for the venue technicians
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Build a static, self-contained copy of the floor projection page that the
venue technicians can project 1:1 to confirm their mapping, with no CoThinker server
running and no network call after the page loads.

The floor page carries no server-side state in this build: it is a straight copy of the
surface's static files (`surfaces/external_display/static/`) with the `/floor/static/` ->
`./` path rewrite, plus one stub the page needs at load: `wall/layout.json`, the room the
pages lay themselves out in, written from the generic default layout (a server answers it
from the instance's layout instead). Nothing is fetched afterwards.

The bundle also carries `tokens.css` (the design tokens, ADR 0023) and, when present in
`stage/static/workshop/`, the fonts it names under `fonts/`. Font binaries are not in the
repository, so a missing font is skipped silently.

The demo defaults to `?look=ring` (table ring, chair ring and group number) unless the URL
sets `look`. That default is baked into the generated `index.html` as a small inline script,
run before `floor.js` loads, that fills in `look` ONLY when the URL does not already set it,
so `?calibrate=1` on the demo URL still shows the ring look. A static file server answers the
SAME `index.html` for any query string on this path, so the plain URL is still a 200 before
this script's own, second load (triggered by `location.search = ...`) applies the default.

    env -u PYTHONPATH python3 scripts/build-floor-demo.py [--out var/floor-demo]

The result is a plain directory of static files, served by ANY static file
server (not a CoThinker process) -- e.g. `python3 -m http.server --directory
var/floor-demo 8000`. Chromium refuses to load an ES module (floor.js's own
`type="module"`) from a bare `file://` URL, so opening index.html directly
will NOT work; it must be served over http(s).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from surfaces.external_display.layout import default_layout  # noqa: E402

STATIC = REPO / "surfaces" / "external_display" / "static"

FONTS = REPO / "stage" / "static" / "workshop"

DEFAULT_OUT = REPO / "var" / "floor-demo"

# Fills in the demo's own default (look=ring) when the URL does not set one -- an
# explicit ?calibrate=1 (or anything else) is left untouched and simply carried along.
DEFAULT_PARAMS_SCRIPT = """<script>
(function () {
  var sp = new URLSearchParams(location.search);
  if (!sp.has("look")) { sp.set("look", "ring"); location.search = sp.toString(); }
})();
</script>
"""


def module_graph(entry: str) -> set[str]:
    """`entry` and every `./x.js` it imports, so a file missing from the bundle can not 404
    the page's whole module graph."""
    seen, todo = set(), [entry]
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            text = (STATIC / name).read_text(encoding="utf-8")
            todo += re.findall(r"""(?:from\s+|import\s*\(?\s*)["']\./([A-Za-z0-9_.\-]+\.js)["']""", text)
    return seen


def write_demo(out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    for name in sorted(module_graph("floor.js") | {"tokens.css", "wall-theme.css", "motion-tokens.css"}):
        shutil.copy(STATIC / name, out / name)
    # The fonts tokens.css names (`fonts/<name>.woff2`) are copied only when they exist in
    # FONTS; font binaries are not in the repository (ADR 0023), so otherwise skip silently
    # and the page falls back to its generic font stack.
    for font in re.findall(r"""url\(["']?fonts/([a-z0-9-]+\.woff2)["']?\)""",
                           (STATIC / "tokens.css").read_text(encoding="utf-8")):
        if (FONTS / font).is_file():
            (out / "fonts").mkdir(exist_ok=True)
            shutil.copy(FONTS / font, out / "fonts" / font)
    (out / "wall").mkdir()
    (out / "wall" / "layout.json").write_text(
        json.dumps(default_layout().page_geometry()), encoding="utf-8")

    html = (STATIC / "floor.html").read_text(encoding="utf-8")
    # A plain static bundle, no /floor/static/ server root,
    # no token -- strip both.
    html = html.replace("/floor/static/", "./")
    html = html.replace("<title>Floor</title>", "<title>Floor demo</title>")
    html = html.replace(
        '<script type="module" src="./floor.js"></script>',
        DEFAULT_PARAMS_SCRIPT
        # floor.js polls several /wall/*.json endpoints (login line, room look, control,
        # room mode) that do not exist in this static bundle; this flag stops those polls.
        + '<script>window.FLOOR_DEMO_STATIC = true;</script>\n'
        + '<script type="module" src="./floor.js"></script>',
    )
    (out / "index.html").write_text(html, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)

    write_demo(args.out)

    print(f"floor demo built: {args.out}")
    print(f"serve it with: python3 -m http.server --directory {args.out} 8000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
