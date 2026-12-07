# CoThinker — InScribe production surface: design-gate launcher
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Sets up the declared design states of `states.toml` for rendering.

    python3 -m surfaces.inscribe_production.design_gate STATE [OUT.png] [--viewport mobile|laptop]

serves a fixture group (no real blocks, no Speechmatics key), brings the
page to STATE and writes a screenshot; without OUT it prints the page URL
and keeps serving. A `group-<phase>-<tab>` state moves the group to the
phase and opens the tab; a `-listening` state also clicks the listen button
a group would click.

The listen buttons need a microphone. Chromium is started with a fake
capture device (`--use-fake-device-for-media-stream`, a generated tone) and
its permission prompt answered (`--use-fake-ui-for-media-stream`); the
server's speech engine is `FixtureEngine`, which accepts the audio the page
posts and recognises nothing. Listening is offered in every phase
(`listen_offer.everywhere`) so all seven listening states can be rendered.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import tomllib
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STATES_TOML = Path(__file__).resolve().parent / "states.toml"
TOKEN = "design-gate"
CHROMIUM_ARGS = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
INTERVIEW_PHASE = "interviews"
SETTLE_MS = 15000


class FixtureEngine:
    """A speech engine that takes every chunk and recognises nothing: the
    page gets a working audio route, the group's transcript stays empty."""

    def __init__(self) -> None:
        import asyncio
        self._closed = asyncio.Event()

    async def start(self) -> None:
        pass

    async def send_pcm(self, chunk) -> None:
        pass

    async def events(self):
        await self._closed.wait()
        return
        yield  # pragma: no cover -- makes this an async generator

    async def close(self) -> None:
        self._closed.set()


class _NoBlock:
    """A block that does nothing -- except `interview-round`, which answers
    the interview tool the listen button calls, so the click succeeds."""
    api_version = 1

    def __init__(self, block_id) -> None:
        self.id = block_id

    def tools(self):
        if self.id != "interview-round":
            return ()
        from shared.modules import ToolSpec
        return (ToolSpec(
            name="interview_round", description="fixture: start or end an interview",
            parameters={"type": "object", "properties": {"action": {"type": "string"}},
                        "required": ["action"]},
            fn=lambda action: {"ok": True, "data": {"action": action}}),)

    def start(self, ctx, config) -> None:
        pass

    def on_event(self, ev):
        return ()

    def stop(self) -> None:
        pass


def declared() -> dict:
    return tomllib.loads(STATES_TOML.read_text(encoding="utf-8"))


def parse_state(state: str) -> tuple[str, str]:
    """`group-<phase>-<tab>` -> (phase id, tab); anything else is refused."""
    if state not in declared()["states"] or not state.startswith("group-"):
        raise ValueError(f"not a declared group-page state: {state!r}")
    _, phase, tab = state.split("-", 2)
    return phase, tab


def launch_chromium(playwright):
    return playwright.chromium.launch(headless=True, args=CHROMIUM_ARGS)


class Gate:
    """A running fixture surface: `with Gate(directory) as gate`."""

    def __init__(self, directory: Path | str) -> None:
        self._directory = Path(directory)
        self._server = None
        self.base = ""

    def __enter__(self) -> "Gate":
        from shared import instance as shared_instance
        from surfaces.contract.check import _ServerThread
        from . import app as app_module
        from .audio import AudioHub
        from .listen_offer import everywhere
        from .session_host import SessionHost

        host = SessionHost(data_root=self._directory / "data",
                           instance=shared_instance.load(REPO / "instances" / "example"),
                           tool_url="http://127.0.0.1:9", log=lambda m: None, load=_NoBlock)
        host.start_group("design-gate-group", TOKEN, language="en")
        hub = AudioHub(host, engine_factory=lambda speakers: FixtureEngine(), log=lambda m: None)
        app = app_module.create_app(host, audio_hub=hub, listen_offer=everywhere)
        self._server = _ServerThread(app)
        self.base = self._server.start()
        return self

    def __exit__(self, *exc) -> None:
        self._server.stop()

    @property
    def group_url(self) -> str:
        return f"{self.base}/g/{TOKEN}/"

    def _goto_phase(self, phase: str) -> None:
        request = urllib.request.Request(
            f"{self.group_url}chat/phase", method="POST",
            data=json.dumps({"confirmed": True, "phase": phase}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=5):
            pass

    def render(self, browser, state: str, viewport: str):
        """A page of `browser` showing `state` at the declared `viewport`;
        the caller closes it."""
        phase, tab = parse_state(state)
        size = declared()["viewports"][viewport]
        self._goto_phase(phase)
        context = browser.new_context(viewport={"width": size["width"], "height": size["height"]},
                                      permissions=["microphone"])
        page = context.new_page()
        page.goto(self.group_url)
        if tab == "cothinker":
            # In the interview and script phases the page hides the CoThinker
            # tab; the state then shows the tab-less phase view.
            tab_button = page.locator('.tabs button[data-tab="buehne"], .tabs button:nth-child(2)').first
            if tab_button.is_visible():
                tab_button.click()
        elif tab == "listening":
            button = "#interview" if phase == INTERVIEW_PHASE else "#diskussion"
            page.locator(button).wait_for(state="visible", timeout=SETTLE_MS)
            page.locator(button).click()
            page.wait_for_selector(f'{button}[data-laeuft="1"]', timeout=SETTLE_MS)
        return page


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("state")
    parser.add_argument("out", nargs="?", type=Path)
    parser.add_argument("--viewport", default="mobile", choices=sorted(declared()["viewports"]))
    args = parser.parse_args(argv)
    try:
        parse_state(args.state)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as directory, Gate(directory) as gate:
        if args.out is None:
            print(gate.group_url)
            input("serving; press Enter to stop")
            return 0
        with sync_playwright() as playwright:
            browser = launch_chromium(playwright)
            page = gate.render(browser, args.state, args.viewport)
            page.screenshot(path=str(args.out))
            browser.close()
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
