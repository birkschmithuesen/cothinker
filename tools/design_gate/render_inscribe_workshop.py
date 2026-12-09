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
CHROMIUM_ARGS = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]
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


def _render_one(browser, state: str, setup, *, instance, template, tables: list[str], viewport: dict,
                dsf: int, path: Path, wait_ms: int, serve: bool) -> Path:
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
            page.close()
            print(f"wrote {path}", flush=True)
            return path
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
                serve=browser_factory is _chromium))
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
                _render_one(browser, state, s, instance=instance, template=template, tables=tables,
                            viewport=viewport, dsf=dsf, path=path, wait_ms=wait_ms,
                            serve=open_browser is _chromium)
                shots.append(Shot(state, REFERENCE_SURFACE[page], checkpoint_of(state, s), variant, path))
    return shots


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, nargs="?", default=Path(tempfile.gettempdir()) / "design-gate" / "inscribe-workshop",
                    help="directory for the PNGs and the sheet (default: under the system temp dir, outside the repo)")
    ap.add_argument("--instance", type=Path, default=DEFAULT_INSTANCE)
    ap.add_argument("--state", action="append")
    ap.add_argument("--wait-ms", type=int, default=3000)
    ap.add_argument("--no-sheet", action="store_true")
    a = ap.parse_args(argv)
    pngs = render_states(a.out, a.instance, a.state, a.wait_ms)
    if pngs and not a.no_sheet:
        print(f"wrote {contact_sheet(pngs, a.out / 'contact-sheet.png')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
