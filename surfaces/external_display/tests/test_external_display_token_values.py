# CoThinker — surfaces/external_display: token values resolved in a real page
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_token_values.py

Loads the surface's real ES modules in Chromium with `tokens.css` applied under
`data-theme="display"` and checks the colours the canvas code actually resolves:
`token()` against tokens.css, the seat role colours, the QR plate against its modules and
the mic badge against its icon (issue #299)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from surfaces.external_display.layout import default_layout

STATIC = Path(__file__).resolve().parents[1] / "static"
ORIGIN = "http://harness.test"
PAGE = ('<!doctype html><html data-theme="display"><head>'
        '<link rel="stylesheet" href="/static/tokens.css"></head><body></body></html>')
CTYPE = {".js": "text/javascript", ".css": "text/css"}

PROBE = """
async () => {
  const tc = await import("/static/token-colors.js");
  const ll = await import("/static/login-line.js");
  const fm = await import("/static/floor-markers.js");
  const cfg = await import("/static/floor-config.js");
  const names = ["ink", "surface", "signal", "muted", "accent", "ok", "warn"];
  const tokens = Object.fromEntries(names.map((n) => [n, tc.token(n)]));

  const log = [];
  let radius = 0;
  const ctx = new Proxy({}, {
    get(target, prop) {
      if (prop in target) return target[prop];
      if (prop === "arc") return (x, y, r) => { radius = r; };
      if (prop === "fill") return () => log.push({ op: "fill", style: target.fillStyle, radius });
      if (prop === "fillRect") return () => log.push({ op: "rect", style: target.fillStyle });
      return () => {};
    },
    set(target, prop, value) { target[prop] = value; return true; },
  });
  const icons = [];
  const getIcon = (id, color) => { icons.push({ id, color }); return { complete: true, naturalWidth: 1 }; };
  const seats = { connected: [1], mic: ["allowed", null, null, null, null] };
  fm.drawMarkers(ctx, [{ table: 1, x: 500, y: 500 }], 0, { "01": seats }, getIcon, 60, null);
  const markerRadius = cfg.MARKER_DIAMETER_PX / 2;
  const badgeFill = log.filter((e) => e.op === "fill" && e.radius !== markerRadius).map((e) => e.style);
  const micIcon = icons.filter((i) => i.id === "mic").map((i) => i.color);

  log.length = 0;
  fm.drawSeatQr(ctx, { size: 1, modules: [[true]] }, 0, 0, 0, 200, tokens.signal, 1);
  const rects = log.filter((e) => e.op === "rect").map((e) => e.style);
  return { tokens, roleColors: ll.ROLE_COLORS, badgeFill, micIcon, rects };
}
"""


def _blocks(css: str) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        out[selector.strip()] = {k: v.strip().lower()
                                 for k, v in re.findall(r"--ct-([a-z0-9-]+)\s*:\s*([^;]+);", body)}
    return out


def _display_tokens() -> dict[str, str]:
    blocks = _blocks((STATIC / "tokens.css").read_text(encoding="utf-8"))
    return {**blocks[":root"], **blocks['[data-theme="display"]']}


def _luminance(colour: str) -> float:
    assert re.fullmatch(r"#[0-9a-f]{6}", colour), colour
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.fixture(scope="module")
def resolved():
    def serve(route):
        path = route.request.url[len(ORIGIN):].split("?")[0]
        if path == "/":
            return route.fulfill(status=200, content_type="text/html", body=PAGE)
        if path == "/wall/layout.json":                  # the room the pages lay themselves out in
            return route.fulfill(status=200, content_type="application/json",
                                 body=json.dumps(default_layout().page_geometry()))
        file = STATIC / path.removeprefix("/static/")
        if path.startswith("/static/") and file.is_file():
            return route.fulfill(status=200, content_type=CTYPE.get(file.suffix, "application/octet-stream"),
                                 body=file.read_bytes())
        return route.fulfill(status=404, body="")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_context().new_page()
        page.route(f"{ORIGIN}/**", serve)
        page.goto(ORIGIN + "/")
        data = page.evaluate(PROBE)
        browser.close()
    return data


def test_token_resolves_the_values_tokens_css_defines(resolved):
    expected = _display_tokens()
    for name, value in resolved["tokens"].items():
        assert value.lower() == expected[name], name
    assert resolved["tokens"]["ink"].lower() != resolved["tokens"]["surface"].lower()


def test_role_colors_are_the_five_role_tokens_in_order(resolved):
    expected = _display_tokens()
    assert [c.lower() for c in resolved["roleColors"]] == [
        expected[n] for n in ("signal", "muted", "accent", "ok", "warn")]


def test_qr_plate_and_modules_are_distinct_and_readable(resolved):
    expected = _display_tokens()
    plate, module = [c.lower() for c in resolved["rects"][:2]]
    assert plate == expected["ink"]
    assert module == expected["surface"]
    assert plate != module
    assert _contrast(plate, module) >= 4.5


def test_mic_badge_fill_and_icon_are_readable(resolved):
    expected = _display_tokens()
    assert len(resolved["badgeFill"]) == 1 and len(resolved["micIcon"]) == 1
    fill, icon = resolved["badgeFill"][0].lower(), resolved["micIcon"][0].lower()
    assert icon == expected["ok"]
    assert fill == expected["surface"]
    assert _contrast(fill, icon) >= 4.5
