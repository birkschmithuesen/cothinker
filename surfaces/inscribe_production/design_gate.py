# CoThinker — InScribe production surface: design-gate launcher
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Sets up the declared design states of `states.toml` for rendering.

    python3 -m surfaces.inscribe_production.design_gate STATE [OUT.png] [--viewport mobile|laptop]
    python3 -m surfaces.inscribe_production.design_gate --all OUT_DIR --viewport mobile|laptop

serves two fixture groups and the progress monitor (no real blocks, no
Speechmatics key), brings the page to STATE and writes a screenshot; without
OUT it prints the page URLs and keeps serving. `--all` writes every declared
state to OUT_DIR/<state>__<viewport>.png. A `group-<phase>-<tab>` state moves
the group to the phase and opens the tab; `dashboard-<phase>` shows the
monitor with the groups at that phase and the next; `dashboard-ticker` the
ticker; a `-listening` state also clicks the listen button
a group would click.

The listen buttons need a microphone. Chromium is started with a fake
capture device (`--use-fake-device-for-media-stream`, a generated tone) and
its permission prompt answered (`--use-fake-ui-for-media-stream`); the
server's speech engine is `FixtureEngine`, which accepts the audio the page
posts and recognises nothing. Only while a `-listening` or `-paused` state is
rendered is listening offered in every phase (`listen_offer.everywhere`), so
all seven listening states can be rendered; every other state gets the
production offer (`listen_offer.previous_application`), so its footer shows
what a group sees (issue #358).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import tomllib
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STATES_TOML = Path(__file__).resolve().parent / "states.toml"
TOKEN = "design-gate"
TOKEN_B = "design-gate-b"
OPERATOR_TOKEN = "design-gate-operator"
GROUP_TABS = ("chat", "workbench", "script", "cothinker", "listening")
TAB_BUTTON = {"workbench": "stand", "script": "textbuch", "cothinker": "buehne"}
# --disable-partial-raster: Chromium re-rasterises only the dirty part of a
# layer, and where that tile edge falls decides the anti-aliasing of a ring's
# edge (2 pixels of the record button flipped in ~1 of 4 renders).
CHROMIUM_ARGS = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                 "--disable-partial-raster"]
INTERVIEW_PHASE = "interviews"
#: the group page's chat after the phase-complete offer (ADR 0035, `[chat]` of
#: states.toml); `group-<phase>-chat-<step>` for each phase that offers a next stage
CHAT_STEPS = ("phase-complete", "after-continue", "after-change-something-first",
              "renewed-after-a-change")
CHAT_TABS = tuple(f"chat-{step}" for step in CHAT_STEPS)
#: what a group changes after declining the offer, per phase (fixture data in, out)
CHANGES = {
    "terms": lambda d: {**d, "terms": [*d["terms"], "tide"]},
    "questions": lambda d: {**d, "questions": [*d["questions"], "Who closes the gate?"],
                            "question_terms": None},
    "interviews": lambda d: {**d, "interviews": [*d["interviews"], {
        "id": "iv-3", "name": "Interview 3", "summary": "A third voice talked about the quay at dawn.",
        "findings": [{"topic": "dawn", "short": "dawn", "quote": "the quay wakes before we do"}]}]},
    "frame": lambda d: {**d, "piece": {**d["piece"], "frame": {**d["piece"]["frame"], "place": "a quay, east side"}}},
}
SETTLE_MS = 15000
# The ticker prints clock times and ages ("03:26", "4 min ago") from the wall
# clock and the local timezone; the design gate pins both for the ticker state
# (2026-12-01 03:30 UTC) so two renders are byte-identical.
TICKER_NOW = 1796095800.0
TICKER_TZ = "UTC"
# Phase (ms) every CSS animation is frozen at before a screenshot. The record
# button pulses (`ux-puls`, 0.7 s / 1.1 s, infinite), so a screenshot taken
# at a wall-clock moment differs from render to render; the references were
# captured on such a render. Pausing each animation at one fixed currentTime
# makes the render deterministic without touching a reference. The value was
# chosen by measurement (lowest worst diff ratio against the references over
# all 84 states: 0.0064 at 50 ms, 0.0177 or worse at every other step of a
# 0..1100 ms sweep).
FREEZE_AT_MS = 50
FREEZE_SCRIPT = (
    # An endless animation (the pulse) is paused at one phase; a finite one (a
    # 90 ms colour transition that may or may not still run) is finished, so
    # its end state shows whenever it started. A pause only takes hold once
    # the animation is ready, so the time is set after that, and a frame is
    # waited for so the screenshot sees it.
    "async at => { for (const a of document.getAnimations()) {"
    " if (a.effect.getComputedTiming().endTime === Infinity) {"
    " a.pause(); await a.ready; a.currentTime = at; } else { a.finish(); } }"
    " await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }")


def freeze_animations(page, at_ms: float | None = None) -> None:
    """Pause every animation of `page` at the same phase (default `FREEZE_AT_MS`)."""
    page.evaluate(FREEZE_SCRIPT, FREEZE_AT_MS if at_ms is None else at_ms)


def capture(page, path, full_page: bool = False) -> None:
    """The one way the gate writes a screenshot: animations frozen first.
    `full_page` captures the whole scrollable page instead of the viewport."""
    freeze_animations(page)
    page.screenshot(path=str(path), **({"full_page": True} if full_page else {}))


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


def declared() -> dict:
    return tomllib.loads(STATES_TOML.read_text(encoding="utf-8"))


def parse_state(state: str) -> tuple[str, str | None, str | None]:
    """`group-<phase>-<tab>`, `dashboard-<phase>`, `dashboard-ticker` or
    `script-edit-<language>` (the script view's edit part, issue #87);
    anything undeclared is refused."""
    if state not in declared()["states"]:
        raise ValueError(f"unknown state: {state!r} (not declared in states.toml)")
    if state.startswith("script-edit-"):
        return "script-edit", "script", state.rsplit("-", 1)[1]
    if state == "dashboard-ticker":
        return "ticker", None, None
    if state.startswith("dashboard-"):
        return "dashboard", state.split("-", 1)[1], None
    _, phase, tab = state.split("-", 2)
    return "group", phase, tab


def launch_chromium(playwright, env: dict | None = None):
    """`env` replaces the browser's environment (None: inherit), e.g. to point
    fontconfig at a pinned font set."""
    return playwright.chromium.launch(headless=True, args=CHROMIUM_ARGS, env=env)


class Gate:
    """Running fixture servers: `with Gate(directory) as gate`. Two groups
    on the group page's server (`base`), the monitor on its own
    (`monitor_base`)."""

    def __init__(self, directory: Path | str) -> None:
        self._directory = Path(directory)
        self._servers: list = []
        self.base = ""
        self.monitor_base = ""
        self.groups: dict = {}
        self.data: dict = {}
        self._listening = False
        self.host = None
        self._chats: dict[str, tuple[str, str]] = {}
        self._now: float | None = None

    def _serve(self, data_dir: Path):
        """A session host on `data_dir` and the group page's server on it:
        `(host, base_url)`; the server stops with the gate."""
        from shared import instance as shared_instance
        from surfaces.contract.check import _ServerThread
        from . import app as app_module
        from . import fixture, limits
        from .audio import AudioHub
        from .session_host import SessionHost

        llm = fixture.FixtureLlm()
        host = SessionHost(data_root=data_dir,
                           instance=shared_instance.load(REPO / "instances" / "example"),
                           tool_url="http://127.0.0.1:9", log=lambda m: None,
                           operator_token=OPERATOR_TOKEN,
                           load=fixture.fixture_loader(), llm_for=lambda package: llm)
        hub = AudioHub(host, engine_factory=lambda speakers: FixtureEngine(), log=lambda m: None)
        server = _ServerThread(app_module.create_app(
            host, audio_hub=hub, listen_offer=self._offer,
            # A render run moves a phase per state; no real group does.
            limiter=limits.RateLimiter(limits={bucket: (10_000, window) for bucket, (_, window) in limits.LIMITS.items()})))
        base = server.start()
        self._servers.append(server)
        return host, base

    def __enter__(self) -> "Gate":
        from surfaces.contract.check import _ServerThread
        from . import dashboard, fixture

        host, self.base = self._serve(self._directory / "data")
        self.host = host
        self.groups = {
            "group-a": host.start_group("group-a", TOKEN, language="en"),
            "group-b": host.start_group("group-b", TOKEN_B, language="en"),
        }
        self.data = fixture.load()
        monitor_server = _ServerThread(dashboard.create_app(host, clock=lambda: self._now if self._now is not None else time.time()))
        self.monitor_base = monitor_server.start()
        self._servers.append(monitor_server)
        return self

    def __exit__(self, *exc) -> None:
        for server in self._servers:
            server.stop()
        self._servers.clear()

    def _offer(self, phase_number: int):
        """The listen offer of the state being rendered (see the module doc)."""
        from .listen_offer import everywhere, previous_application
        return everywhere(phase_number) if self._listening else previous_application(phase_number)

    @property
    def group_url(self) -> str:
        return f"{self.base}/g/{TOKEN}/"

    @property
    def monitor_url(self) -> str:
        return f"{self.monitor_base}/dashboard/{OPERATOR_TOKEN}"

    def _post(self, token: str, route: str, body: dict, base: str | None = None) -> None:
        request = urllib.request.Request(
            f"{base or self.base}/g/{token}/{route}", method="POST", data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=5):
            pass

    def _get(self, token: str, route: str, base: str | None = None) -> dict:
        with urllib.request.urlopen(f"{base or self.base}/g/{token}/{route}", timeout=5) as response:
            return json.loads(response.read())

    def _chat_at(self, phase: str, step: str) -> tuple[str, str]:
        """A fresh group brought through `step` of the chat (see CHAT_STEPS);
        the server's base URL and its link token. A fresh group, because the
        offer depends on what the group had when the phase began: the earlier
        phases' material is on the board and the page has been read once
        before the phase's own is added. It lives on a host of its own so that
        it is called "group-a", as the page names a group in normal use (the
        title line shows the group's id), not by a name made up for the state."""
        from . import fixture
        key = f"{phase}-{step}"
        if key in self._chats:                     # the other viewport: the same group, as it ended
            return self._chats[key]
        host, base = self._serve(self._directory / "chats" / key)
        token = TOKEN
        self._chats[key] = (base, token)
        group = host.start_group("group-a", token, language="en")
        ids = [p.id for p in group.runtime.cfg.template.phases]
        data = self.data["group-a"]
        index = ids.index(phase)
        if index:
            fixture.seed(group, ids[index - 1], data)
            self._goto_phase(token, phase, base)
        self._get(token, "chat/state", base)                # the phase begins here
        fixture.seed(group, phase, data)
        if step == "phase-complete":
            return base, token
        offer = next((m for m in self._get(token, "chat/state", base)["nachrichten"]
                      if any(d.startswith("phase:") for _, d in m["knoepfe"])), None)
        if offer is None:
            raise RuntimeError(f"{phase}-{step}: the group has no phase-complete offer")
        kind = "phase" if step == "after-continue" else "stay"
        data_value = next(d for _, d in offer["knoepfe"] if d.startswith(f"{kind}:"))
        self._post(token, "chat/button", {"message_id": offer["id"], "data": data_value}, base)
        if step == "renewed-after-a-change":
            fixture.seed(group, phase, CHANGES[phase](data))
            self._get(token, "chat/state", base)
        return base, token

    def _goto_phase(self, token: str, phase: str, base: str | None = None) -> None:
        # The phase handler closes an interview a previous state left open.
        self._post(token, "chat/phase", {"confirmed": True, "phase": phase}, base)

    def _at(self, group_id: str, token: str, phase: str) -> None:
        from . import fixture
        self._goto_phase(token, phase)
        fixture.seed(self.groups[group_id], phase, self.data[group_id])

    @staticmethod
    def _open_tab(page, state: str, key: str) -> None:
        """Click the tab button and return once the page shows the tab: the
        body's `data-tab` is set (the page switches on `hashchange`), the
        panel is visible and its content, fetched after the switch, has
        loaded. A hidden button is an error, never another view."""
        pending: set = set()
        page.on("request", lambda r: pending.add(r) if r.resource_type in ("fetch", "xhr") else None)
        for done in ("requestfinished", "requestfailed"):
            page.on(done, lambda r: pending.discard(r))
        button = page.locator(f'.tabs button[data-tab="{key}"]')
        if not button.is_visible():
            raise RuntimeError(f"{state}: the tab button {key!r} is hidden in this phase")
        button.click()
        page.wait_for_function(
            "key => document.body.dataset.tab === key", arg=key, timeout=SETTLE_MS)
        panel = f"#tab-{key}"
        page.wait_for_selector(panel, state="visible", timeout=SETTLE_MS)
        page.wait_for_function(
            "sel => document.querySelector(sel).children.length > 0", arg=panel, timeout=SETTLE_MS)
        # a fetch started by the switch may still be on its way
        page.wait_for_timeout(100)
        waited = 0
        while pending and waited < SETTLE_MS:
            page.wait_for_timeout(50)
            waited += 50

    def render(self, browser, state: str, viewport: str):
        """A page of `browser` showing `state` at the declared `viewport`;
        the caller closes it."""
        from . import fixture
        family, phase, tab = parse_state(state)
        self._listening = tab in ("listening", "paused")
        size = declared()["viewports"][viewport]
        context = browser.new_context(viewport={"width": size["width"], "height": size["height"]},
                                      permissions=["microphone"])
        page = context.new_page()
        if family == "ticker":
            for group_id, group in self.groups.items():
                fixture.seed_notes(group, self.data[group_id]["notes"],
                                   ages_min=self.data[group_id].get("note_ages_min", ()), now=TICKER_NOW,
                                   tech=self.data[group_id].get("note_tech", ()))
            self._now, old_tz = TICKER_NOW, os.environ.get("TZ")
            os.environ["TZ"] = TICKER_TZ
            time.tzset()
            try:
                page.goto(f"{self.monitor_url}/ticker")
            finally:
                self._now = None
                if old_tz is None:
                    os.environ.pop("TZ", None)
                else:
                    os.environ["TZ"] = old_tz
                time.tzset()
            return page
        if family == "dashboard":
            ids = [p.id for p in self.groups["group-a"].runtime.cfg.template.phases]
            self._at("group-a", TOKEN, phase)
            self._at("group-b", TOKEN_B, ids[(ids.index(phase) + 1) % len(ids)])
            page.goto(self.monitor_url)
            return page
        if tab in CHAT_TABS:
            base, token = self._chat_at(phase, tab[len("chat-"):])
            page.goto(f"{base}/g/{token}/")
            page.wait_for_selector(".blase", timeout=SETTLE_MS)
            if tab == "chat-after-continue":
                # The chat opens at its end, below the new phase's intro (and the
                # interview guide): bring the greeting of the move into view. In
                # the frame phase "Continue" asks "Is this final?" first and
                # nothing has moved: that question is what the state shows.
                marker = "Is this final?" if phase == "frame" else "We're now at"
                shown = page.evaluate(
                    """marker => {
                        const bubbles = [...document.querySelectorAll('.blase')]
                          .filter(b => b.textContent.includes(marker));
                        if (!bubbles.length) return false;
                        bubbles[bubbles.length - 1].scrollIntoView({block: 'start'});
                        return true;
                    }""", marker)
                if not shown:
                    raise RuntimeError(f"{state}: the chat shows no {marker!r} bubble")
            return page
        self._at("group-a", TOKEN, phase)
        page.goto(self.group_url)
        if family == "script-edit":
            self._open_tab(page, state, TAB_BUTTON["script"])
            page.locator(f"#tb-edit-{tab} summary").click()
            page.wait_for_selector(f"#tb-edit-{tab}[open] textarea", timeout=SETTLE_MS)
            # the opened editor is what the state shows: bring it to the top, just under
            # the sticky tab bar
            page.evaluate(
                """id => {
                    const bar = document.querySelector('.tabs');
                    document.getElementById(id).scrollIntoView({block: 'start'});
                    window.scrollBy(0, -(bar ? bar.getBoundingClientRect().height : 0));
                }""", f"tb-edit-{tab}")
        elif tab in TAB_BUTTON:
            self._open_tab(page, state, TAB_BUTTON[tab])
        elif tab in ("listening", "paused"):
            target = "#interview" if phase == INTERVIEW_PHASE else "#diskussion"
            page.locator(target).wait_for(state="visible", timeout=SETTLE_MS)
            page.locator(target).click()
            page.wait_for_selector(f'{target}[data-laeuft="1"]', timeout=SETTLE_MS)
            if target == "#diskussion":
                # The room check opens right after the tap (no device is
                # calibrated in a fresh context); show its countdown.
                page.wait_for_selector("#kalibrierung", state="visible", timeout=SETTLE_MS)
                page.wait_for_function(
                    "() => document.querySelector('#kalibrierung-text').textContent.trim() !== ''",
                    timeout=SETTLE_MS)
            if tab == "paused":
                page.click("#interview-pause")
                page.wait_for_selector('#interview[data-pausiert="1"]', timeout=SETTLE_MS)
        return page


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("state", nargs="?")
    parser.add_argument("out", nargs="?", type=Path)
    parser.add_argument("--all", type=Path, metavar="OUT_DIR", dest="all_dir")
    parser.add_argument("--viewport", default="mobile", choices=sorted(declared()["viewports"]))
    parser.add_argument("--full-page", action="store_true",
                        help="capture the whole scrollable page, not only the viewport")
    args = parser.parse_args(argv)
    if args.all_dir is not None:
        if args.state is not None or args.out is not None:
            print("--all takes no state", file=sys.stderr)
            return 2
        return _render_all(args.all_dir, args.viewport)
    if args.state is None:
        print("a state or --all is required", file=sys.stderr)
        return 2
    try:
        parse_state(args.state)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as directory, Gate(directory) as gate:
        if args.out is None:
            print(gate.group_url)
            print(gate.monitor_url)
            input("serving; press Enter to stop")
            return 0
        with sync_playwright() as playwright:
            browser = launch_chromium(playwright)
            page = gate.render(browser, args.state, args.viewport)
            capture(page, args.out, full_page=args.full_page)
            browser.close()
    print(f"wrote {args.out}")
    return 0


def _render_all(out_dir: Path, viewport: str) -> int:
    from playwright.sync_api import sync_playwright
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory, Gate(directory) as gate:
        with sync_playwright() as playwright:
            browser = launch_chromium(playwright)
            for state in declared()["states"]:
                page = gate.render(browser, state, viewport)
                path = out_dir / f"{state}__{viewport}.png"
                capture(page, path)
                page.context.close()
                print(f"wrote {path}")
            browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
