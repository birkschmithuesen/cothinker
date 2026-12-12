# tools/parity/targets/port_production.py
"""The InScribe Production port as a parity target: the design gate's fixture servers
(surfaces/inscribe_production/design_gate.py:98-141) driven phase by phase."""
from __future__ import annotations

import tempfile
import time
from pathlib import Path

from tools.parity import probes
from tools.parity.extract_port import PortExtractor, port_resume_kinds
from tools.parity.netguard import NetGuard
from tools.parity.scenario import speech_lines
from tools.parity.target import RawCapture, SurfaceView, UnsupportedAction

PHASE_NUMBER = {"terms": "1", "questions": "2", "interviews": "3", "frame": "4", "selection": "5",
                "cards": "6", "script": "7"}
LAPTOP = {"width": 1280, "height": 800}


class PortProductionTarget:
    name = "port-production"

    def __init__(self) -> None:
        self.extractor = PortExtractor(port_resume_kinds())
        self._pages: dict = {}
        self._pw = self._browser = self._tmp = self.gate = self.guard = None

    def available(self) -> str | None:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                p.chromium.launch().close()
        except Exception as exc:  # noqa: BLE001
            return f"chromium unavailable: {type(exc).__name__}"
        return None

    def start(self, scen, out: Path) -> None:
        from playwright.sync_api import sync_playwright

        from surfaces.contract import check
        from surfaces.inscribe_production.design_gate import Gate
        self.scen, self.lines = scen, speech_lines()
        self.guard = NetGuard().install()
        try:
            self._start(sync_playwright, check, Gate, scen)
        except BaseException:
            try:  # the runner calls start() outside its try/finally; release what was set up
                self.stop()
            except Exception:  # noqa: BLE001
                pass  # never hide the original start failure
            raise

    def _start(self, sync_playwright, check, Gate, scen) -> None:
        real_start = check._ServerThread.start
        guard = self.guard

        def start_and_allow(server_self):
            base = real_start(server_self)
            guard.allow(int(base.rsplit(":", 1)[1].split("/")[0]))
            return base
        check._ServerThread.start = start_and_allow
        self._tmp = tempfile.TemporaryDirectory(prefix="parity-production-")
        try:
            self.gate = Gate(self._tmp.name).__enter__()
        finally:
            check._ServerThread.start = real_start
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch()
        urls = {"group": self.gate.group_url, "monitor": self.gate.monitor_url,
                "ticker": self.gate.monitor_url + "/ticker"}
        for surface in scen.surfaces:
            page = self._browser.new_context(viewport=LAPTOP).new_page()
            page.goto(urls[surface])
            self._pages[(surface, "laptop")] = page

    def stop(self) -> None:
        """Release every resource independently; re-raise the first error after all cleanup."""
        errors: list[BaseException] = []

        def attempt(fn) -> None:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
        if self._browser is not None:
            attempt(self._browser.close)
        if self._pw is not None:
            attempt(self._pw.stop)
        if self.gate is not None:
            attempt(lambda: self.gate.__exit__(None, None, None))
        if self.guard is not None:
            attempt(self.guard.uninstall)
        if self._tmp is not None:
            attempt(self._tmp.cleanup)
        self._browser = self._pw = self._tmp = self.gate = None
        self._pages.clear()
        if errors:
            raise errors[0]

    def views(self):
        return [SurfaceView(s, v, "dom") for s, v in self._pages]

    def act(self, step) -> None:
        from surfaces.inscribe_production.design_gate import TOKEN
        a = step.args
        if step.do == "phase":
            if a["phase"] in PHASE_NUMBER:
                self.gate._at("group-a", TOKEN, a["phase"])
            else:
                raise UnsupportedAction("phase_" + a["phase"])
        elif step.do == "chat":
            self.gate._post(TOKEN, "chat/send", {"text": self.lines[a["line"]]})
        elif step.do == "wait":
            time.sleep(float(a.get("seconds") or 2))
        elif step.do != "checkpoint":
            raise UnsupportedAction(step.do)
        for page in self._pages.values():
            page.reload()

    def settle(self) -> bool:
        time.sleep(1.0)
        return True

    def capture(self, step_id: str, png_dir: Path):
        png_dir.mkdir(parents=True, exist_ok=True)
        js = {"group": probes.GROUP_JS, "monitor": probes.MONITOR_JS, "ticker": probes.TICKER_JS}
        caps = []
        for (surface, variant), page in self._pages.items():
            dom = page.evaluate(js[surface])
            png = png_dir / f"{surface}__{variant}.png"
            page.screenshot(path=str(png))
            caps.append(RawCapture(SurfaceView(surface, variant, "dom"), dom, (), png, True))
        return caps
