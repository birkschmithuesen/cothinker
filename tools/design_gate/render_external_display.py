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
        [--state NAME ...] [--variants a,b] [--wait-ms N] [--no-sheet]
    [--replay behaviour.jsonl [--checkpoint NAME ...] [--old RUN_DIR]]
"""
from __future__ import annotations

import argparse
import socket
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from tools.design_gate.viewport import variant_viewport, wall_variants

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
                  wait_ms: int = SETTLE_MS, extra_query: str = "", browser_factory=_chromium,
                  variants: list[str] | None = None) -> list[Path]:
    """`browser_factory` is a context manager yielding an object with `new_page(viewport=...)`;
    tests pass a fake that records the viewports. With `variants`, a wall state is rendered
    once per variant as `<surface>/<checkpoint>__<variant>.png` (a floor or room state once as
    `__full`), the layout the sheets read; without, `<state>.png` at the page's own viewport."""
    import uvicorn

    from shared import instance as instance_mod
    from surfaces.external_display import __main__ as launcher
    from surfaces.external_display.app import create_app
    from surfaces.external_display.layout import load_layout
    from tools.design_gate.viewport import page_viewport, variant_viewport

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
                    base = f"?t={launcher.TOKEN}" + (f"&view={view}" if view else "") + extra_query
                    if variants and row.get("checkpoint"):
                        shots = [(v, *variant_viewport("wall", v, layout)) for v in variants] \
                            if row["page"] == "wall" else \
                            [("full", *variant_viewport(row["page"], "full", layout))]
                        paths = [out_dir / row["page"] / f"{row['checkpoint']}__{v}.png" for v, *_ in shots]
                    elif row["page"] == "wall" or view:
                        width, height = page_viewport(row["page"], layout, view)
                        shots, paths = [("", width, height, False, "")], [out_dir / f"{state}.png"]
                    else:
                        width, height, full, extra = variant_viewport(row["page"], "full", layout)
                        shots, paths = [("", width, height, full, extra)], [out_dir / f"{state}.png"]
                    for (_, width, height, full, extra), path in zip(shots, paths):
                        page = browser.new_page(viewport={"width": width, "height": height})
                        page.goto(f"http://127.0.0.1:{port}/{row['page']}{base}{extra}")
                        page.wait_for_timeout(wait_ms)
                        path.parent.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=str(path), full_page=full)
                        page.close()
                        written.append(path)
                        print(f"wrote {path} ({width}x{height})", flush=True)
                finally:
                    server.should_exit = True
                    thread.join(timeout=10)
                    runtime.stop()
    return written


@contextmanager
def _serve(app):
    import uvicorn
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def _shoot(browser, base: str, surface: str, variant: str, layout, path: Path, *,
           token: str, wait_ms: int, clock_ms=None) -> Path:
    width, height, full_page, query = variant_viewport(surface, variant, layout)
    page = browser.new_page(viewport={"width": width, "height": height})
    if clock_ms is not None:
        # before navigation: timers read the recorded time. Playwright takes SECONDS here;
        # milliseconds put Date.now() 1000 times too far out and every timer read 0:00.
        page.clock.set_fixed_time(clock_ms / 1000)
    page.goto(f"{base}/{surface}?t={token}{query}")
    page.wait_for_timeout(wait_ms)
    path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(path), full_page=full_page)
    page.close()
    print(f"wrote {path} ({width}x{height})", flush=True)
    return path


PLACEHOLDER_POSTER = REPO / "surfaces" / "guest_view" / "static" / "states" / "poster-01.png"
COMPARED = ("wall", "floor", "room")


def render_replay(out_dir: Path, instance_dir: Path | None, recording_path: Path,
                  checkpoints: list[str] | None = None, variants: list[str] | None = None,
                  wait_ms: int = SETTLE_MS, open_browser=_chromium) -> list[Path]:
    """Every checkpoint of a recorded reference run, drawn by the new pages: the wall in every
    view, the floor and the room, as `<surface>/<checkpoint>__<view>.png`."""
    from shared import instance as instance_mod
    from surfaces.external_display import __main__ as launcher
    from surfaces.external_display.app import create_app
    from surfaces.external_display.layout import load_layout
    from surfaces.external_display.replay import RecordedDisplay, ReplayError, WALL_SOURCE
    from tools.design_gate import recording

    instance = instance_mod.load(instance_dir) if instance_dir else None
    layout = load_layout(instance)
    rec = recording.load_recording(recording_path)
    wanted = checkpoints or recording.recorded_checkpoints(rec)
    for cp in wanted:
        if cp not in rec:
            raise ReplayError(f"checkpoint {cp!r} is not in {recording_path}")
    icons = instance.root / "content" / "external-display" / "icons" if instance else None
    shots = [("wall", v) for v in (variants or wall_variants(layout))] + [("floor", "full"), ("room", "full")]
    poster = PLACEHOLDER_POSTER.read_bytes()
    written = []
    with open_browser() as browser:
        for cp in wanted:
            shown = RecordedDisplay(rec[cp], layout, poster_png=poster, checkpoint=cp)
            clock = recording.checkpoint_clock_ms(rec[cp][WALL_SOURCE])
            app = create_app(shown, token=launcher.TOKEN, instance=instance, icons_dir=icons)
            with _serve(app) as base:
                for surface, variant in shots:
                    written.append(_shoot(browser, base, surface, variant, layout,
                                          out_dir / surface / f"{cp}__{variant}.png",
                                          token=launcher.TOKEN, wait_ms=wait_ms, clock_ms=clock))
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
    ap.add_argument("--replay", type=Path, help="a reference run's behaviour.jsonl: draw its recorded payloads")
    ap.add_argument("--checkpoint", action="append", help="replay only this checkpoint (repeatable)")
    ap.add_argument("--variants", help="comma-separated wall views (default: full, every segment, panorama)")
    ap.add_argument("--old", type=Path, help="the reference run directory (manifest.json): write old|new sheets")
    args = ap.parse_args(argv)
    if args.replay:
        from surfaces.external_display.replay import ReplayError
        from tools.design_gate import sheets
        checkpoints = args.checkpoint
        if not checkpoints and args.old:
            checkpoints = sheets.manifest_checkpoints(args.old)     # the reference's own 28, in order
        try:
            render_replay(args.out, args.instance, args.replay, checkpoints,
                          args.variants.split(",") if args.variants else None, args.wait_ms)
        except ReplayError as e:
            print(f"replay: {e}", file=sys.stderr)
            return 2
        if args.old:
            views = [v for v in sheets.views_from_manifest(args.old, COMPARED)
                     if not checkpoints or v[1] in checkpoints]
            result = sheets.pair_renders(args.old, args.out, args.out / "sheets", views)
            print(f"wrote {len(result['pairs'])} sheets, {len(result['missing'])} without partner")
            return sheets.sheet_exit_code(result, COMPARED)
        return 0
    pngs = render_states(args.out, args.instance, args.state, args.wait_ms,
                         variants=args.variants.split(",") if args.variants else None)
    if pngs and not args.no_sheet:
        print(f"wrote {contact_sheet(pngs, args.out / 'contact-sheet.png')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
