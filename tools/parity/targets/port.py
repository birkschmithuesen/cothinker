# tools/parity/targets/port.py
"""The port as a parity target (design section 5.2, port column)."""
from __future__ import annotations

import json
import tempfile
import time
import urllib.request
from pathlib import Path

from tools.parity import probes
from tools.parity.extract_port import PortExtractor, port_resume_kinds
from tools.parity.fakes.port_seat import PortDesk, PortSeat
from tools.parity.fakes.scripted_stt import ScriptedStt
from tools.parity.netguard import NetGuard
from tools.parity.scenario import speech_lines
from tools.parity.target import RawCapture, StepFailed, SurfaceView, UnsupportedAction
from tools.parity.targets.port_stack import PortStack

REPO = Path(__file__).resolve().parents[3]
SHIM = Path(__file__).resolve().parents[1] / "fakes" / "mic_shim.js"
CHROMIUM_ARGS = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
PHONE_VIEWPORT = {"width": 390, "height": 844}
DESK_VIEWPORT = {"width": 1440, "height": 900}
OVERVIEW_VIEWPORT = {"width": 1920, "height": 1080}
WALL_VIEWPORT = {"width": 1920, "height": 1080}
PORT_CONTROLS = {
    "enroll": ("click", "#enroll-done"),
    "speak": ("click", "#vorstellen-speak"),
    "pick": ("click", "#questions button"),
    "start": ("send", {"type": "speak_request"}),
    "queue": ("send", {"type": "speak_request"}),
    "done": ("send", {"type": "speak_done"}),
}
# controls whose phone messages the port's Room does not handle on main 62af6e05
# (Table.on_text, surfaces/inscribe_workshop/room.py:226-259); #383 removes an entry when it adds the handler
PORT_UNHANDLED_TAPS = frozenset({"start", "done", "queue", "pick", "enroll"})
WAIT_S = {"turn-timeout": 17.0, "dead-seat-skip": 17.0, "mic-amber": 22.0, "settle": 2.0}
POLLS = {"wall": ("/wall/state.json", "/wall/room_mode.json", "/wall/cue.json"),
         "floor": ("/floor/seats.json",)}
POLL_PERIOD_S = 1.2
WALL_MODE_JS = """() => !!document.querySelector('#room-mode-overlay')"""
SETTLE_JS = """() => document.getAnimations().filter(a => a.playState === 'running'
  && isFinite(a.effect.getTiming().iterations)).length === 0"""


class PortTarget:
    name = "port"

    def __init__(self) -> None:
        self.extractor = PortExtractor(port_resume_kinds())
        self._pw = self._browser = None
        self._pages: dict[tuple[str, str], object] = {}
        self._frames: dict[tuple[str, str], list] = {}
        self._last_turn: dict[tuple[str, str], dict] = {}
        self._http: dict[tuple[str, str], str] = {}
        self._seat_reason: dict[tuple[str, str], str] = {}
        self._wire: dict[tuple[str, int], PortSeat] = {}
        self._desks: dict[str, PortDesk] = {}
        self._polls: dict[str, object] = {}
        self._tmp = None
        self.stack = self.stt = None

    def _reset_state(self) -> None:
        """Forget everything one scenario learned; the next one must not see it."""
        for cache in (self._frames, self._last_turn, self._http, self._seat_reason, self._polls):
            cache.clear()
        self.stack = self.stt = None

    def available(self) -> str | None:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                p.chromium.launch(args=CHROMIUM_ARGS).close()
        except Exception as exc:  # noqa: BLE001
            return f"chromium unavailable: {type(exc).__name__}"
        return None

    # --- lifecycle --------------------------------------------------------
    def start(self, scen, out: Path) -> None:
        from playwright.sync_api import sync_playwright
        self._reset_state()
        self.scen = scen
        self.lines = speech_lines()
        self.guard = NetGuard().install()
        try:
            self._start(sync_playwright, scen)
        except BaseException:
            try:  # the runner calls start() outside its try/finally; release what was set up
                self.stop()
            except Exception:  # noqa: BLE001
                pass  # never hide the original start failure
            raise

    def _start(self, sync_playwright, scen) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="parity-port-run-")
        tables = list(dict.fromkeys(list(scen.tables) or ["01"]))
        self.stt = ScriptedStt(tables)
        self.stack = PortStack(tables, Path(self._tmp.name), stt=self.stt)
        self._start_stack_guarded()
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(args=CHROMIUM_ARGS)
        for surface in scen.surfaces:
            if surface == "tdesk":
                self._open(("tdesk", "tisch-" + tables[0]), self.stack.desk_url(tables[0]), DESK_VIEWPORT)
            elif surface.startswith("tdesk:"):
                self._open(("tdesk", "views"), self.stack.desk_url(tables[0]) + "&seats=0",
                           {"width": 390, "height": 844})
            elif surface == "odesk":
                self._open(("odesk", "base"), self.stack.overview_url(), OVERVIEW_VIEWPORT)
            elif surface in ("wall", "floor", "room"):
                self._open((surface, "full"), self.stack.display_url(surface), WALL_VIEWPORT)
            elif surface == "results":
                self._open(("results", "page"), self.stack.results_url(), DESK_VIEWPORT)
            elif surface == "feedback":
                self._open(("feedback", "seat1"), self.stack.feedback_url(tables[0], 1), PHONE_VIEWPORT, phone=True)
        self._desks[tables[0]] = PortDesk(self.stack.ws_url(tables[0]))

    def _start_stack_guarded(self) -> None:
        # The guard must allow the port before uvicorn binds and before any client connects;
        # PortStack picks a free port in start(), so allow it from inside a tiny wrapper.
        from tools.parity.targets import port_stack
        real_free_port = port_stack.free_port

        def allowed_free_port() -> int:
            p = real_free_port()
            self.guard.allow(p)
            return p
        port_stack.free_port = allowed_free_port
        try:
            self.stack.start()
        finally:
            port_stack.free_port = real_free_port

    def stop(self) -> None:
        """Release every resource independently; re-raise the first error after all cleanup."""
        errors: list[BaseException] = []

        def attempt(fn) -> None:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
        for seat in list(self._wire.values()):
            attempt(seat.close)
        for desk in list(self._desks.values()):
            attempt(desk.close)
        if self._browser is not None:
            attempt(self._browser.close)
        if self._pw is not None:
            attempt(self._pw.stop)
        if self.stack is not None:
            attempt(self.stack.stop)
        guard = getattr(self, "guard", None)
        if guard is not None:
            attempt(guard.uninstall)
        if self._tmp is not None:
            attempt(self._tmp.cleanup)
        self._browser = self._pw = self._tmp = None
        self._pages.clear()
        self._wire.clear()
        self._desks.clear()
        self._reset_state()
        if errors:
            raise errors[0]

    # --- pages ------------------------------------------------------------
    def _open(self, key, url, viewport, phone=False):
        ctx = self._browser.new_context(viewport=viewport, device_scale_factor=2 if phone else 1)
        if phone:
            ctx.add_init_script(path=str(SHIM))
        page = ctx.new_page()
        self._frames[key] = []

        def on_ws(ws, key=key):
            def got(payload, d):
                try:
                    j = json.loads(payload) if isinstance(payload, str) else None
                except ValueError:
                    j = None
                if j is not None:
                    self._frames[key].append({"dir": d, "json": j})
                    if d == "s2c" and j.get("type") == "turn":
                        self._last_turn[key] = j
                    if d == "s2c" and j.get("type") == "view_state" and j.get("view") == "seat_taken":
                        self._seat_reason[key] = str(j.get("reason") or "")
            ws.on("framereceived", lambda p: got(p, "s2c"))
            ws.on("framesent", lambda p: got(p, "c2s"))
        page.on("websocket", on_ws)
        resp = page.goto(url)
        self._http[key] = str(resp.status) if resp is not None else ""
        self._pages[key] = page
        return page

    def views(self):
        return [SurfaceView(k[0], k[1], "dom") for k in self._pages]

    # --- actions ----------------------------------------------------------
    def act(self, step) -> None:
        a = step.args
        handler = getattr(self, "_do_" + step.do, None)
        if handler is None:
            raise UnsupportedAction(step.do)
        handler(a)

    def _browser_seat(self, nn: str, seat: int) -> bool:
        return seat in self.scen.browser_seats.get(nn, ())

    def _do_checkpoint(self, a) -> None:
        return None

    def _do_cue(self, a) -> None:
        nn = self.scen.tables[0] if self.scen.tables else "01"
        for _ in range(16):
            if self.stack.room.current_phase() == a["cue"]:
                return
            if self._desks[nn].control("cue_advance") is None:
                break
        if self.stack.room.current_phase() != a["cue"]:
            raise StepFailed("cue_not_reached")

    def _do_join(self, a) -> None:
        nn, seat = str(a["table"]), int(a["seat"])
        if self._browser_seat(nn, seat):
            page = self._open(("phone", f"seat{seat}"), self.stack.seat_url(nn, seat), PHONE_VIEWPORT, phone=True)
            page.evaluate("m => window.__parityMic(m)", a["mic"])
            if page.locator("#login-mic-allow").is_visible():
                page.click("#login-mic-allow")
        else:
            s = PortSeat(self.stack.ws_url(nn), seat, f"parity-{nn}-{seat}")
            s.start(mic_allowed=a["mic"] == "allowed")
            self._wire[(nn, seat)] = s

    def _do_leave(self, a) -> None:
        nn, seat = str(a["table"]), int(a["seat"])
        key = ("phone", f"seat{seat}")
        if key in self._pages:
            self._pages.pop(key).context.close()
        elif (nn, seat) in self._wire:
            self._wire.pop((nn, seat)).close()

    def _do_reconnect(self, a) -> None:
        nn, seat = str(a["table"]), int(a["seat"])
        key = ("phone", f"seat{seat}")
        if key in self._pages:
            page = self._pages[key]
            time.sleep(float(a.get("after_s", 1)))
            page.reload()
        elif (nn, seat) in self._wire:
            old = self._wire.pop((nn, seat))
            old.close()
            time.sleep(float(a.get("after_s", 1)))
            s = PortSeat(self.stack.ws_url(nn), seat, old.device)
            s.start(mic_allowed=True)
            self._wire[(nn, seat)] = s
        else:
            raise StepFailed("seat_not_joined")

    def _do_mic(self, a) -> None:
        nn, seat = str(a["table"]), int(a["seat"])
        key = ("phone", f"seat{seat}")
        if key in self._pages:
            self._pages[key].evaluate("m => window.__parityMic(m)", a["state"])
            if a["state"] == "resume" and self._pages[key].locator("#mic-resume").is_visible():
                self._pages[key].click("#mic-resume")
        elif (nn, seat) in self._wire:
            self._wire[(nn, seat)].set_mic(a["state"] in ("allowed", "resume"))
        else:
            raise StepFailed("seat_not_joined")

    def _do_say(self, a) -> None:
        speaker = "unknown" if a.get("speaker") == "unknown" else None
        self.stt.say(str(a["table"]), self.lines[a["line"]], speaker=speaker)
        words = len(self.lines[a["line"]].split())
        time.sleep(2.0 + 0.22 * words)

    def _do_tap(self, a) -> None:
        if a["control"] in PORT_UNHANDLED_TAPS:
            raise UnsupportedAction("tap_" + a["control"])
        how, what = PORT_CONTROLS[a["control"]]
        key = ("phone", f"seat{int(a['seat'])}")
        if key not in self._pages:
            raise UnsupportedAction("tap_on_wire_seat")
        page = self._pages[key]
        if how == "click":
            page.locator(what).first.click(timeout=5000)
        else:
            page.evaluate("m => window.__sendControl(m)", what)

    def _do_desk(self, a) -> None:
        nn = self.scen.tables[0] if self.scen.tables else "01"
        result = self._desks[nn].control(a["action"])
        if result is None:
            raise StepFailed("desk_no_reply")
        if result.get("ok") is False or result.get("error"):
            raise UnsupportedAction("desk_" + a["action"])

    def _do_stt(self, a) -> None:
        sess = self.stt.by_table[str(a["table"])]
        sess.drop() if a["event"] == "drop" else sess.restore()

    def _do_wait(self, a) -> None:
        time.sleep(float(a.get("seconds") or WAIT_S[a["until"]]))

    def _do_macro(self, a) -> None:
        name = a["name"]
        if name == "release-accept":
            from shared.surface import UserAction
            fixture = REPO / "plugins" / "release" / "tests" / "fixtures" / "accept-payload.json"
            payload = json.loads(fixture.read_text(encoding="utf-8"))["payload"]
            nn = self.scen.tables[0] if self.scen.tables else "01"
            self.stack.room.act_table(nn, UserAction("release:control", "accept", "parity",
                                                     dict(payload, table=nn), time.time()))
        elif name == "feedback-record":
            page = self._pages.get(("feedback", "seat1"))
            if page is None:
                raise UnsupportedAction("macro_feedback-record_no_view")
            page.click("#speak")
            time.sleep(2.0)
            if page.locator("#done").is_visible():
                page.click("#done")
            time.sleep(1.0)
        else:
            raise UnsupportedAction("macro_" + name)

    # --- observation ------------------------------------------------------
    def _wall_in_step(self) -> bool:
        """True once every open wall shows the room mode the server announces (the wall polls it
        once a second, so right after a cue it can still show the previous mode)."""
        page = next((p for (surface, _), p in self._pages.items() if surface == "wall"), None)
        if page is None:
            return True
        try:
            with urllib.request.urlopen(f"{self.stack.base}/wall/room_mode.json?t=parity-token", timeout=5) as r:
                server_on = json.loads(r.read().decode("utf-8")).get("mode") == "transition"
            return page.evaluate(WALL_MODE_JS) == server_on
        except Exception:  # noqa: BLE001
            return True  # the poll failing is recorded behaviour, not a reason to wait

    def settle(self) -> bool:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if self._wall_in_step() and all(p.evaluate(SETTLE_JS) for p in self._pages.values()):
                time.sleep(POLL_PERIOD_S)  # the displays poll the server once a second
                return True
            time.sleep(0.2)
        return False

    def _poll(self, surface: str) -> list:
        out = []
        for path in POLLS.get(surface, ()):
            url = f"{self.stack.base}{path}?t=parity-token"
            try:
                with urllib.request.urlopen(url, timeout=5) as r:
                    data = json.loads(r.read().decode("utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if self._polls.get(path) != data:
                self._polls[path] = data
                kind = {"/wall/state.json": "wall_state", "/wall/room_mode.json": "room_mode",
                        "/wall/cue.json": "cue_index", "/floor/seats.json": "floor_seats"}[path]
                out.append({"dir": "poll", "json": {"type": kind}})
        return out

    def capture(self, step_id: str, png_dir: Path):
        png_dir.mkdir(parents=True, exist_ok=True)
        caps = []
        js = {"phone": probes.PHONE_JS, "tdesk": probes.TDESK_JS, "odesk": probes.ODESK_JS,
              "wall": probes.WALL_JS, "floor": probes.FLOOR_JS, "room": probes.ROOM_JS,
              "results": probes.RESULTS_JS, "feedback": probes.FEEDBACK_JS}
        for key, page in list(self._pages.items()):
            surface, variant = key
            if surface == "results":
                resp = page.reload()
                self._http[key] = str(resp.status) if resp is not None else ""
            try:
                dom = page.evaluate(js[surface], self._last_turn.get(key)) if surface == "phone" \
                    else page.evaluate(js[surface])
                ok = True
            except Exception:  # noqa: BLE001
                dom, ok = None, False
            if dom is not None and surface in ("results", "feedback"):
                dom["http"] = self._http.get(key, "")
            if dom is not None and surface == "phone":
                dom["seatTakenReason"] = self._seat_reason.get(key, "") if dom.get("panel") == "seat-taken" else ""
            png = png_dir / f"{surface}__{variant}.png"
            page.screenshot(path=str(png), full_page=surface == "phone")
            frames, self._frames[key] = self._frames[key], []
            caps.append(RawCapture(SurfaceView(surface, variant, "dom"), dom,
                                   tuple(frames) + tuple(self._poll(surface)), png, ok))
        for (nn, seat), s in self._wire.items():
            caps.append(RawCapture(SurfaceView("phone", f"wire-{nn}-{seat}", "wire"), None,
                                   tuple(s.frames()), None, True))
        return caps
