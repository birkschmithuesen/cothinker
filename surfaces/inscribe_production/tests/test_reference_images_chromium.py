# CoThinker — every InScribe production reference image matches the design gate.
#
# The manifest binds one PNG to each declared state and viewport. This test
# renders each entry with the gate exactly as `design_gate --all` does and
# compares it with the pixel-diff engine of the reference gate (same limits as
# the gate), so a change to the page that moves any reference fails here, not
# only in a hand-run of the gate.
#
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_reference_images_chromium.py
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

pytest.importorskip("playwright.sync_api")

from surfaces.inscribe_production import design_gate  # noqa: E402
from tools.design_gate import reference_diff  # noqa: E402

FONTS = REPO / "surfaces" / "inscribe_production" / "reference" / "render_fonts"
MANIFEST = REPO / "surfaces" / "inscribe_production" / "reference" / "manifest.toml"
ENTRIES = reference_diff.load_manifest(MANIFEST)


def pinned_font_env(scratch: Path) -> dict:
    """The browser's environment with fontconfig pinned to the font files in
    `reference/render_fonts/`. The references were made with those exact
    Liberation faces; the CI runner ships other versions of them (and other
    hinting defaults), which moved most renders over the limit."""
    conf = scratch / "fonts.conf"
    conf.write_text((FONTS / "fonts.conf.in").read_text(encoding="utf-8")
                    .replace("@DIR@", str(FONTS)).replace("@CACHE@", str(scratch / "fc-cache")),
                    encoding="utf-8")
    return {**os.environ, "FONTCONFIG_FILE": str(conf)}


@pytest.fixture(scope="module")
def rendering(tmp_path_factory):
    from playwright.sync_api import sync_playwright
    out = tmp_path_factory.mktemp("references")
    try:
        with design_gate.Gate(tmp_path_factory.mktemp("gate")) as gate, sync_playwright() as playwright:
            browser = design_gate.launch_chromium(
                playwright, env=pinned_font_env(tmp_path_factory.mktemp("fontconfig")))
            try:
                yield gate, browser, out
            finally:
                browser.close()
    except Exception as exc:  # no browser binary in this environment
        if "Executable doesn't exist" in str(exc):
            pytest.skip(f"chromium is not installed: {exc}")
        raise


def test_manifest_covers_every_declared_state_and_viewport():
    declared = design_gate.declared()
    have = {(e.state, e.device) for e in ENTRIES}
    want = {(s, v) for s in declared["states"] for v in declared["viewports"]}
    assert not want - have, f"declared states without a reference: {sorted(want - have)}"


@pytest.mark.parametrize("entry", ENTRIES, ids=[e.id for e in ENTRIES])
def test_reference_matches_the_gate_render(rendering, entry):
    gate, browser, out = rendering
    page = gate.render(browser, entry.state, entry.device)
    live = out / f"{entry.state}__{entry.device}.png"
    try:
        design_gate.capture(page, live, full_page=entry.state.startswith("script-edit-"))
    finally:
        page.context.close()
    result = reference_diff.diff_images(entry.reference, live, masks=entry.masks,
                                        diff_image_path=out / f"diff-{live.name}")
    assert result.passed, (f"{entry.id}: {result.ratio:.4f} of the pixels differ "
                           f"(limit {reference_diff.DEFAULT_MAX_DIFF_PIXEL_RATIO}); "
                           f"re-render the reference with a Design-Signoff trailer if the change is intended")
