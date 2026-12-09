# CoThinker — design gate: sign-off render of the External Display states (issue #308)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Render the declared External Display states (`surfaces/external_display/states.toml`) to
PNGs and a contact sheet, for a Design-Signoff. Run by the reviewer, never by the test suite
(headless Chromium is not a test dependency).

The states are rendered against the example instance by default: its layout gives every table
a fixed spot with a clean seat ring, which the built-in default room did not. Each page gets a
viewport of its own canvas size (`viewport.page_viewport`).

    python3 -m tools.design_gate.render_external_display [OUT_DIR] [--instance DIR]
        [--state NAME ...] [--wait-ms N] [--no-sheet]
"""
from __future__ import annotations

import argparse
import socket
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_INSTANCE = REPO / "instances" / "example-workshop"
# Longer than the longest page motion (motion-values.js: cluster transition 12 s, room fade
# 8 s), so a cold load is never caught mid-fade (measurements §D, grid at cues 5 and 9).
SETTLE_MS = 13000


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def _chromium():
    from playwright.sync_api import sync_playwright   # lazy: reviewer-only dependency
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            yield browser
        finally:
            browser.close()


def render_states(out_dir: Path, instance_dir: Path | None, states: list[str] | None = None,
                  wait_ms: int = SETTLE_MS, extra_query: str = "", browser_factory=_chromium) -> list[Path]:
    """`browser_factory` is a context manager yielding an object with `new_page(viewport=...)`;
    tests pass a fake that records the viewports."""
    import uvicorn

    from shared import instance as instance_mod
    from surfaces.external_display import __main__ as launcher
    from surfaces.external_display.app import create_app
    from surfaces.external_display.layout import load_layout
    from tools.design_gate.viewport import page_viewport

    instance = instance_mod.load(instance_dir) if instance_dir else None
    layout = load_layout(instance)
    order = launcher._read_states()["states"]
    wanted = [s for s in order if s in launcher.servable_states() and (not states or s in states)]
    out_dir.mkdir(parents=True, exist_ok=True)
    icons = instance.root / "content" / "external-display" / "icons" if instance else None
    written = []
    with browser_factory() as browser:
        for state in wanted:
            row = launcher._read_states()["setup"][state]
            with tempfile.TemporaryDirectory(prefix="design-gate-") as session_dir:
                runtime, shown = launcher.build(state, instance, Path(session_dir))
                port = _free_port()
                app = create_app(shown, token=launcher.TOKEN, instance=instance, icons_dir=icons)
                server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                                       log_level="warning"))
                thread = threading.Thread(target=server.run, daemon=True)
                thread.start()
                while not server.started:
                    time.sleep(0.05)
                try:
                    view = row.get("view")
                    query = f"?t={launcher.TOKEN}" + (f"&view={view}" if view else "") + extra_query
                    width, height = page_viewport(row["page"], layout, view)
                    page = browser.new_page(viewport={"width": width, "height": height})
                    page.goto(f"http://127.0.0.1:{port}/{row['page']}{query}")
                    page.wait_for_timeout(wait_ms)
                    path = out_dir / f"{state}.png"
                    page.screenshot(path=str(path))
                    page.close()
                    written.append(path)
                    print(f"wrote {path} ({width}x{height})", flush=True)
                finally:
                    server.should_exit = True
                    thread.join(timeout=10)
                    runtime.stop()
    return written


def contact_sheet(pngs: list[Path], out: Path, *, columns: int = 4, tile_w: int = 640) -> Path:
    """All PNGs scaled to `tile_w` wide on a grid with their names underneath."""
    from PIL import Image, ImageDraw

    tiles = []
    for path in pngs:
        im = Image.open(path).convert("RGB")
        tiles.append((path.stem, im.resize((tile_w, max(1, round(im.height * tile_w / im.width))))))
    row_h = [max(t.height for _, t in tiles[i:i + columns]) + 22 for i in range(0, len(tiles), columns)]
    sheet = Image.new("RGB", (columns * (tile_w + 8) + 8, sum(row_h) + 8 * (len(row_h) + 1)), "#444")
    draw = ImageDraw.Draw(sheet)
    y = 8
    for r, i in enumerate(range(0, len(tiles), columns)):
        for c, (name, im) in enumerate(tiles[i:i + columns]):
            x = 8 + c * (tile_w + 8)
            sheet.paste(im, (x, y + 18))
            draw.text((x, y + 2), name, fill="white")
        y += row_h[r] + 8
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, nargs="?", default=Path(tempfile.gettempdir()) / "design-gate" / "external-display",
                    help="directory for the per-state PNGs and the sheet (default: under the system temp dir, outside the repo)")
    ap.add_argument("--instance", type=Path, default=DEFAULT_INSTANCE,
                    help="instance directory (default: instances/example-workshop)")
    ap.add_argument("--state", action="append", help="render only this state (repeatable)")
    ap.add_argument("--wait-ms", type=int, default=SETTLE_MS)
    ap.add_argument("--no-sheet", action="store_true")
    args = ap.parse_args(argv)
    pngs = render_states(args.out, args.instance, args.state, args.wait_ms)
    if pngs and not args.no_sheet:
        print(f"wrote {contact_sheet(pngs, args.out / 'contact-sheet.png')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
