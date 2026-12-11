# CoThinker — design gate: renders of the workshop phone states (issue #344)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Render the phone and table-desk states of `surfaces/inscribe_workshop/states.toml` (the overview
desk states `god-*` have signed-off references and are not drawn here) to
PNGs and a contact sheet, against the example instance and its fixture scenario. Run by the
reviewer, never by the test suite (headless Chromium is not a test dependency).

    python3 -m tools.design_gate.render_inscribe_workshop [OUT_DIR] [--instance DIR]
        [--state NAME ...] [--wait-ms N] [--no-sheet]
"""
from __future__ import annotations

import argparse
import json
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
import threading
import time
import tomllib
from pathlib import Path

from tools.design_gate.render_external_display import _free_port, contact_sheet

REPO = Path(__file__).resolve().parents[2]
DEFAULT_INSTANCE = REPO / "instances" / "example-workshop"
STATES = REPO / "surfaces" / "inscribe_workshop" / "states.toml"
VIEWPORT = {"width": 390, "height": 844}
DESK_VIEWPORT = {"width": 1280, "height": 800}
TOKEN = "example-phone-token"
TABLES = ["01", "02", "03"]


# a phone page asks for the microphone at login; the fake device answers it without a prompt
CHROMIUM_ARGS = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                 "--font-render-hinting=none"]   # headless hinting spaces glyphs unevenly at dpr 2
ALLOW_MIC = """() => {
  const b = document.getElementById("login-mic-allow");
  if (b && !b.hidden) b.click();
}"""
REFERENCE_DPR = 3          # the phones the reference states are drawn for
POSTER_PROBE = """() => {
  const img = document.getElementById("prologue-poster");
  if (!img || !img.naturalWidth || !img.clientWidth) return null;
  const dpr = window.devicePixelRatio || 1;
  return {naturalWidth: img.naturalWidth, naturalHeight: img.naturalHeight,
          clientWidth: img.clientWidth, clientHeight: img.clientHeight, dpr: dpr};
}"""


def poster_resolution_line(m: dict | None) -> str | None:
    """The resolution rule for a shown poster: `naturalWidth >= clientWidth * dpr`."""
    if not m:
        return None
    def rule(dpr: float) -> str:
        need = m["clientWidth"] * dpr
        verdict = "ok" if m["naturalWidth"] >= need else "BELOW the rule"
        return (f"naturalWidth {m['naturalWidth']} vs clientWidth*dpr "
                f"{m['clientWidth']}*{dpr:g}={need:g} -> {verdict}")
    return (f"poster: {rule(m['dpr'])} (rendered dpr); {rule(REFERENCE_DPR)} (phone dpr); "
            f"image ratio {m['naturalWidth'] / m['naturalHeight']:.3f}, "
            f"slot ratio {m['clientWidth'] / m['clientHeight']:.3f}")


@contextmanager
def _chromium():
    from playwright.sync_api import sync_playwright   # lazy: reviewer-only dependency
    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROMIUM_ARGS)
        try:
            yield browser
        finally:
            browser.close()


SCROLL_PROBE = """() => {
  const el = document.getElementById("page-scroll");
  return el ? {scrollHeight: el.scrollHeight, clientHeight: el.clientHeight} : null;
}"""
SCROLL_TO = """(y) => { const el = document.getElementById("page-scroll"); if (el) el.scrollTop = y; }"""
# Pinned (position: fixed) elements -- the frame header on top, the action zone at the bottom --
# are viewport-anchored, so in full-viewport tiles they would repeat in every tile and cover the
# content under them. `keep` names the zones ("top", "bottom") left visible in this tile.
PINNED_SHOW = """(keep) => {
  for (const el of document.querySelectorAll("body *")) {
    if (getComputedStyle(el).position !== "fixed") continue;
    const r = el.getBoundingClientRect();
    const zone = r.top + r.height / 2 < innerHeight / 2 ? "top" : "bottom";
    el.style.visibility = keep.includes(zone) ? "" : "hidden";
  }
}"""
PROLOGUE_TEXT = """() => {
  const el = document.getElementById("prologue-lines");
  return el && el.offsetParent !== null ? el.innerText : null;
}"""


def scroll_offsets(scroll_height: int, client_height: int) -> list[int]:
    if client_height <= 0 or scroll_height <= client_height:
        return [0]
    offsets = list(range(0, scroll_height - client_height, client_height))
    offsets.append(scroll_height - client_height)
    return offsets


def stitch(tiles: list[Path], *, client_height_px: int, last_visible_px: int, out: Path) -> Path:
    # Decision (acceptance run): tiles are full-viewport screenshots and `#page-scroll` fills the
    # viewport, so the scroll step (`clientHeight`) equals the tile height: whole tiles stack with
    # no overlap and no gap, and only the last one is cropped to its new rows.
    # `client_height_px` therefore needs no arithmetic here; the fixed header and action zone are
    # hidden per tile by `PINNED_SHOW` instead (they used to repeat in every tile).
    from PIL import Image
    ims = [Image.open(t).convert("RGB") for t in tiles]
    width = ims[0].width
    parts = ims[:-1] + [ims[-1].crop((0, ims[-1].height - last_visible_px, width, ims[-1].height))]
    sheet = Image.new("RGB", (width, sum(p.height for p in parts)))
    y = 0
    for p in parts:
        sheet.paste(p, (0, y))
        y += p.height
    sheet.save(out)
    return out


def _capture_scroll(page, dsf: int, path: Path) -> tuple[Path | None, str | None]:
    """The phone's whole `#page-scroll`, tile by tile at the unchanged viewport, stitched next
    to `path` as `<stem>__scroll.png`; plus the prologue's text. (None, None) on a page
    without the container (or a test's fake page)."""
    probe = page.evaluate(SCROLL_PROBE)
    if not probe:
        return None, None
    offsets = scroll_offsets(int(probe["scrollHeight"]), int(probe["clientHeight"]))
    client_px = int(probe["clientHeight"]) * dsf
    with tempfile.TemporaryDirectory(prefix="design-gate-scroll-") as tmp:
        tiles = []
        for i, y in enumerate(offsets):
            # tile height == the container's clientHeight, so consecutive tiles neither overlap
            # nor leave a gap; the pinned header shows in the first tile only, the action zone
            # in the last (a single tile shows both)
            page.evaluate(PINNED_SHOW, (["top"] if i == 0 else []) + (["bottom"] if i == len(offsets) - 1 else []))
            page.evaluate(SCROLL_TO, y)
            page.wait_for_timeout(300)
            tile = Path(tmp) / f"{i}.png"
            page.screenshot(path=str(tile))
            tiles.append(tile)
        last = (offsets[-1] - offsets[-2]) * dsf if len(offsets) > 1 else client_px
        out = stitch(tiles, client_height_px=client_px, last_visible_px=last,
                     out=path.with_name(f"{path.stem}__scroll.png"))
    page.evaluate(PINNED_SHOW, ["top", "bottom"])
    text = page.evaluate(PROLOGUE_TEXT)
    page.evaluate(SCROLL_TO, 0)
    return out, text


def _render_one(browser, state: str, setup, *, instance, template, tables: list[str], viewport: dict,
                dsf: int, path: Path, wait_ms: int, serve: bool,
                scroll: bool = False) -> tuple[Path, Path | None, str | None]:
    """One state in a fresh room and server: the page opened (before the cue moves when the
    table is seated), the state set up, the Allow tap, the poster line, the screenshot.
    `serve` is false for a test's fake browser (no server is started)."""
    import uvicorn

    from surfaces.inscribe_workshop.__main__ import setup_state
    from surfaces.inscribe_workshop.app import create_app
    from surfaces.inscribe_workshop.room import Room

    with tempfile.TemporaryDirectory(prefix="design-gate-phone-") as run:
        port = _free_port()
        base = f"http://127.0.0.1:{port}"
        room = Room(template=template, run_dir=Path(run), tables=tables, instance=instance,
                    token=TOKEN, base_url=base, log=lambda line: None)
        room.start()
        server = None
        try:
            server = uvicorn.Server(uvicorn.Config(create_app(room), host="127.0.0.1",
                                                   port=port, log_level="warning"))
            if serve:
                threading.Thread(target=server.run, daemon=True).start()
                while not server.started:
                    time.sleep(0.05)
            page = browser.new_page(viewport=dict(viewport), device_scale_factor=dsf)
            opened: list[str] = []

            def attach(url: str) -> None:
                # the interview turn is sent only to phones connected when it starts
                page.goto(url)
                page.wait_for_timeout(1000)
                opened.append(url)

            url = setup_state(room, template, setup, tables, base, attach=attach)
            if not opened:
                page.goto(url)
            page.wait_for_timeout(wait_ms)
            if setup.get("mic") == "allow":
                page.evaluate(ALLOW_MIC)
                page.wait_for_timeout(wait_ms)
            line = poster_resolution_line(page.evaluate(POSTER_PROBE))
            if line:
                print(f"{state}: {line}", flush=True)
            page.screenshot(path=str(path))
            scroll_path, text = _capture_scroll(page, dsf, path) if scroll else (None, None)
            page.close()
            print(f"wrote {path}", flush=True)
            return path, scroll_path, text
        finally:
            if server is not None:
                server.should_exit = True
            room.stop()


def render_states(out_dir: Path, instance_dir: Path | None, states: list[str] | None = None,
                  wait_ms: int = 3000, browser_factory=_chromium) -> list[Path]:
    from shared import instance as instance_mod
    from shared.templates import load_template
    from surfaces.inscribe_workshop.__main__ import TEMPLATE_FORMAT, TEMPLATE_NAME

    data = tomllib.loads(STATES.read_text(encoding="utf-8"))
    wanted = [s for s in data["states"] if s.startswith(("phone-", "desk-")) and (not states or s in states)]
    instance = instance_mod.load(instance_dir) if instance_dir else None
    template = load_template(REPO / "templates" / TEMPLATE_NAME / "template.toml", TEMPLATE_FORMAT)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    with browser_factory() as browser:
        for state in wanted:
            written.append(_render_one(
                browser, state, data["setup"][state], instance=instance, template=template,
                tables=TABLES, viewport=DESK_VIEWPORT if state.startswith("desk-") else VIEWPORT,
                dsf=1, path=out_dir / f"{state}.png", wait_ms=wait_ms,
                serve=browser_factory is _chromium)[0])
    return written


COMPARE_VIEWPORTS = {"phone": ({"width": 390, "height": 844}, 2),
                     "desk": ({"width": 1440, "height": 900}, 1),
                     "god": ({"width": 1920, "height": 1080}, 1)}
REFERENCE_SURFACE = {"phone": "phone", "desk": "desk", "god": "gp-desk"}
COMPARE_WAIT_MS = 13000      # longer than the longest page motion, so no shot is caught mid-fade


@dataclass(frozen=True)
class Shot:
    state: str
    surface: str
    checkpoint: str
    variant: str
    path: Path
    scroll: Path | None = None
    text: str | None = None


def checkpoint_of(state: str, setup) -> str:
    return setup.get("checkpoint") or state.partition("-")[2]


def compare_setup(data, state: str) -> dict:
    return {**data["setup"][state], **(data.get("compare", {}).get(state) or {})}


def render_compare(out_dir: Path, instance_dir: Path, *, tables: list[str], states: list[str] | None = None,
                   seats=(1, 2, 3, 4, 5), wait_ms: int = COMPARE_WAIT_MS,
                   open_browser=_chromium) -> list[Shot]:
    """Every state (or `states`) under the reference capture conditions: the reference
    viewports, every phone state once per seat, the overview desk included."""
    from shared import instance as instance_mod
    from shared.templates import load_template
    from surfaces.inscribe_workshop.__main__ import TEMPLATE_FORMAT, TEMPLATE_NAME
    data = tomllib.loads(STATES.read_text(encoding="utf-8"))
    wanted = [s for s in data["states"] if not states or s in states]
    instance = instance_mod.load(instance_dir)
    template = load_template(REPO / "templates" / TEMPLATE_NAME / "template.toml", TEMPLATE_FORMAT)
    out_dir.mkdir(parents=True, exist_ok=True)
    shots: list[Shot] = []
    with open_browser() as browser:
        for state in wanted:
            page = state.partition("-")[0]
            viewport, dsf = COMPARE_VIEWPORTS[page]
            setup = compare_setup(data, state)
            variants = ([(f"seat{k}", {**setup, "seat": k}) for k in seats] if page == "phone"
                        else [("tisch-01" if page == "desk" else "base", setup)])
            for variant, s in variants:
                path = out_dir / "new" / f"{state}__{variant}.png"
                path.parent.mkdir(parents=True, exist_ok=True)
                _, scroll, text = _render_one(
                    browser, state, s, instance=instance, template=template, tables=tables,
                    viewport=viewport, dsf=dsf, path=path, wait_ms=wait_ms,
                    serve=open_browser is _chromium, scroll=page == "phone")
                shots.append(Shot(state, REFERENCE_SURFACE[page], checkpoint_of(state, s), variant, path,
                                  scroll, text))
    return shots


COMPARED = ("phone", "desk", "gp-desk")
NO_COUNTERPART = {"feedback": "no counterpart surface (gate list G-19)"}
OTHER_ISSUE = {"wall": "#382", "floor": "#382", "room": "#382", "results": "#381"}
HEADER_H = 28


def pair(manifest: dict, shots: list[Shot]):
    by_key = {(s.surface, s.checkpoint, s.variant): s for s in shots}
    pairs, unpaired = [], []
    for row in manifest["states"]:
        key = (row["surface"], row["state"], row["variant"])
        item = {"surface": key[0], "checkpoint": key[1], "variant": key[2], "original": row["png"]}
        if key[0] in OTHER_ISSUE:
            unpaired.append({**item, "reason": f"out of scope, compared in {OTHER_ISSUE[key[0]]}"})
        elif key[0] in NO_COUNTERPART:
            unpaired.append({**item, "reason": NO_COUNTERPART[key[0]]})
        elif key in by_key:
            s = by_key[key]
            pairs.append({**item, "state": s.state, "new": str(s.path),
                          "new_scroll": str(s.scroll) if getattr(s, "scroll", None) else None,
                          "new_text": getattr(s, "text", None)})
        else:
            unpaired.append({**item, "reason": "no new render for this checkpoint"})
    return pairs, unpaired


def side_by_side(original: Path, new: Path, header: str, out: Path, scroll: Path | None = None) -> Path:
    from PIL import Image, ImageDraw
    left = Image.open(original).convert("RGB")
    h = left.height
    cols = [left] + [Image.open(p).convert("RGB") for p in ([new] + ([scroll] if scroll else []))]
    cols = [cols[0]] + [c.resize((max(1, round(c.width * h / c.height)), h)) if c is not cols[-1] or not scroll
                        else c.resize((max(1, round(c.width * (h * 3) / c.height)), h * 3)) for c in cols[1:]]
    height = max(c.height for c in cols) + HEADER_H
    sheet = Image.new("RGB", (sum(c.width for c in cols) + 8 * (len(cols) - 1), height), "#444")
    ImageDraw.Draw(sheet).text((6, 8), header, fill="white")
    x = 0
    for c in cols:
        sheet.paste(c, (x, HEADER_H))
        x += c.width + 8
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def write_sheets(old_dir: Path, shots: list[Shot], out_dir: Path) -> int:
    try:
        manifest = json.loads((old_dir / "manifest.json").read_text(encoding="utf-8"))
        rows = manifest["states"]
        if not all("png" in r and "viewport" in r for r in rows):
            raise KeyError("png/viewport")
    except (OSError, ValueError, KeyError) as e:
        print(f"reference manifest unusable: {e}", flush=True)
        return 2
    pairs, unpaired = pair(manifest, shots)
    for p in [p for p in pairs if not (old_dir / p["original"]).is_file()]:
        pairs.remove(p)
        unpaired.append({k: p[k] for k in ("surface", "checkpoint", "variant", "original")}
                        | {"reason": "original PNG missing on disk"})
    for p in pairs:
        vp = next(r["viewport"] for r in rows if r["png"] == p["original"])
        header = (f"{p['surface']} · {p['checkpoint']} · {p['variant']} · original | new ({p['state']}) · "
                  f"{vp['width']}x{vp['height']} dsf {vp.get('device_scale_factor', 1)}")
        side_by_side(old_dir / p["original"], Path(p["new"]), header,
                     out_dir / f"{p['surface']}__{p['checkpoint']}__{p['variant']}.png",
                     scroll=Path(p["new_scroll"]) if p["new_scroll"] else None)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "pairs.json").write_text(json.dumps({"pairs": pairs, "unpaired": unpaired}, indent=1),
                                        encoding="utf-8")
    missing = [u for u in unpaired if u["surface"] in COMPARED]
    for u in missing:
        print(f"UNPAIRED {u['surface']} {u['checkpoint']} {u['variant']}: {u['reason']}", flush=True)
    return 1 if missing else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, nargs="?", default=Path(tempfile.gettempdir()) / "design-gate" / "inscribe-workshop",
                    help="directory for the PNGs and the sheet (default: under the system temp dir, outside the repo)")
    ap.add_argument("--instance", type=Path, default=DEFAULT_INSTANCE)
    ap.add_argument("--state", action="append")
    ap.add_argument("--wait-ms", type=int, default=3000)
    ap.add_argument("--no-sheet", action="store_true")
    ap.add_argument("--compare", action="store_true", help="render every state under the reference conditions")
    ap.add_argument("--old", type=Path, help="reference render directory with its manifest.json (needs --compare)")
    ap.add_argument("--tables", default="01-03", help="table range for --compare, e.g. 01-08")
    ap.add_argument("--seats", default="1-5")
    a = ap.parse_args(argv)
    if a.compare:
        from surfaces.inscribe_workshop.links import parse_tables
        lo, _, hi = a.seats.partition("-")
        shots = render_compare(a.out, a.instance, tables=list(parse_tables(a.tables)), states=a.state,
                               seats=range(int(lo), int(hi or lo) + 1))
        if a.old:
            return write_sheets(a.old, shots, a.out / "sheets")
        if shots and not a.no_sheet:
            print(f"wrote {contact_sheet([s.path for s in shots], a.out / 'contact-sheet.png')}")
        return 0
    pngs = render_states(a.out, a.instance, a.state, a.wait_ms)
    if pngs and not a.no_sheet:
        print(f"wrote {contact_sheet(pngs, a.out / 'contact-sheet.png')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
