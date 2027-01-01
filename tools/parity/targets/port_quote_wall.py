# tools/parity/targets/port_quote_wall.py
"""The quote wall as a parity target (ADR 0035 rule 4): the real host (`gateway.quote_wall_host`) in
this process, driven over its HTTP and websocket interface by fake participants (a station, a
curator), a scripted speech engine and a fake model. No browser, no socket, no paid model: the
net guard refuses every outgoing connection. The visible state of each view is read from what the
host publishes (the snapshot, the curation list) with the same rules the pages apply
(surfaces/quote_wall/static/station.js, surfaces/room_display/quote-wall.js); that the pages render
those states is level 1's job (the browser tests marked `reaches` in the surface manifest)."""
from __future__ import annotations

import os
import tempfile
import time
from dataclasses import replace
from datetime import date
from pathlib import Path

from tools.parity import extract
from tools.parity.extract_common import map_events
from tools.parity.fakes.quote_wall import CuratorClient, FakeModel, StationClient, finals_after
from tools.parity.netguard import NetGuard
from tools.parity.scenario import quote_speech
from tools.parity.target import RawCapture, StepFailed, SurfaceView, UnsupportedAction
from tools.parity.vocab import UNEXPRESSIBLE, sha8

INSTANCE_ENV = "PARITY_QUOTE_WALL_INSTANCE"   # an instance directory to run with its own content
EXAMPLE = Path(__file__).resolve().parents[3] / "instances" / "example-quote-wall"
PASSWORD = "parity-curation"  # pragma: allowlist secret
BUDGET_S = 100.0                 # the speaking-time budget of a run: 100 s, so a quota step is small
START_S = 1_900_000_000.0
TICKER_MAX = 6
SETTLE_S = 30.0
EVENTS = {"action": "ev.station.action", "audio": "ev.station.audio", "late-chunk": "ev.station.late-chunk",
          "complete": "ev.station.complete", "list": "ev.curation.list", "change": "ev.curation.change"}


def _text(value) -> str:
    return sha8(value) if value else "absent"


class QuoteWallExtractor:
    def facts(self, cap: RawCapture, doc: dict) -> dict:
        f, d = extract.blank(doc, cap.view.surface), cap.dom or {}
        if cap.view.surface == "station":
            f.update({"station.phase": d["phase"], "station.recording": d["recording"],
                      "station.paused": d["paused"], "station.poster": d["poster"], "station.net": d["net"],
                      "station.crew": _text(d["crew"]), "station.question": _text(d["question"]),
                      "station.quote": _text(d["quote"])})
        elif cap.view.surface == "qwall":
            f.update({"qwall.posters": d["posters"], "qwall.ticker": d["ticker"], "qwall.station": d["station"],
                      "qwall.newest": _text(d["newest"])})
        elif cap.view.surface == "curation":
            f.update({"curation.auth": d["auth"], "curation.items": d["items"], "curation.inactive": d["inactive"]})
        return f

    def events(self, cap: RawCapture, doc: dict) -> list:
        return map_events(cap.frames, EVENTS, doc)


class PortQuoteWallTarget:
    name = "port-quote-wall"

    def __init__(self) -> None:
        self.extractor = QuoteWallExtractor()
        self.host = self.http = self.station = self.curator = self.guard = self._tmp = None

    def available(self) -> str | None:
        try:
            from fastapi.testclient import TestClient  # noqa: F401
        except Exception as exc:  # noqa: BLE001
            return f"fastapi test client unavailable: {type(exc).__name__}"
        return None

    # --- lifecycle --------------------------------------------------------
    def start(self, scen, out: Path) -> None:
        self.scen = scen
        self.guard = NetGuard().install()
        self._tmp = tempfile.TemporaryDirectory(prefix="parity-quote-wall-")
        self.data = Path(self._tmp.name) / "data"
        self.now = START_S
        self.model = FakeModel()
        self.sentences = quote_speech()["spoken"]
        self._env_name = self._env = None
        try:
            self._boot()
        except BaseException:
            try:
                self.stop()
            except Exception:  # noqa: BLE001
                pass
            raise

    def _boot(self) -> None:
        from fastapi.testclient import TestClient

        from gateway.quote_wall_config import from_instance
        from gateway.quote_wall_fixture_engine import FixtureEngine
        from gateway.quote_wall_host import create_host_app
        from shared.instance import load
        cfg = from_instance(load(Path(os.environ.get(INSTANCE_ENV) or EXAMPLE)))
        cfg = replace(cfg, late_pace=0.0, quota_hours=BUDGET_S / 3600)
        if self._env_name is None:
            self._env_name, self._env = cfg.curation_password_env, os.environ.get(cfg.curation_password_env)
        os.environ[cfg.curation_password_env] = PASSWORD
        app = create_host_app(cfg, data_dir=self.data, stt_engine=lambda speakers: FixtureEngine(list(self.sentences)),
                              llm_for=lambda block_id: self.model if block_id == "quote-pick" else None,
                              clock=lambda: self.now, today=lambda: date(2030, 6, 29))
        self.cfg, self.host, self.http = cfg, app.state.host, TestClient(app)
        self.station, self.curator = StationClient(self.http), CuratorClient(self.http, PASSWORD)

    def _shutdown_host(self) -> None:
        if self.host is not None:
            self.host.stop()
        if self.http is not None:
            self.http.close()
        self.host = self.http = None

    def stop(self) -> None:
        errors: list[BaseException] = []
        for fn in (self._shutdown_host, lambda: self.guard and self.guard.uninstall(),
                   lambda: self._tmp and self._tmp.cleanup()):
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
        if self._env_name is not None:
            if self._env is None:
                os.environ.pop(self._env_name, None)
            else:
                os.environ[self._env_name] = self._env
        self._tmp = self.guard = None
        if errors:
            raise errors[0]

    # --- steps ------------------------------------------------------------
    def views(self):
        return [SurfaceView(s, "example", "wire") for s in self.scen.surfaces]

    def act(self, step) -> None:
        a, st, cur = step.args, self.station, self.curator
        if step.do == "phase":
            return
        if step.do == "quota":
            self._restart_with_quota(float(a["fraction"]), float(a["margin_s"]))
        elif step.do == "choose":
            st.tap({"kind": "choose", "intent_id": "station:question", "option": a["option"]})
        elif step.do == "crew":
            st.tap({"kind": "edit", "intent_id": "station:crew", "text": a["text"]})
        elif step.do == "speech":
            self.sentences = quote_speech()[a["line"]]
        elif step.do == "model":
            self.model.mode = a["mode"]
        elif step.do == "record":
            st.start() if a["op"] == "start" else st.stop()
        elif step.do == "audio":
            st.speak(int(a["seconds"]))
            self._wait_ticker()
        elif step.do == "net":
            if a["op"] == "drop":
                st.net_up = False
            else:
                st.restore()
        elif step.do == "complete":
            if st.complete() == 202:
                self._wait(self._poster_settled, "the poster")
        elif step.do == "seed":
            self._seed(int(a["posters"]))
        elif step.do == "curate":
            self._curate(a["action"])
        elif step.do == "next":
            st.tap({"kind": "tap", "intent_id": "station:next", "target": "next"})
        elif step.do == "purge":
            self.host.closed = True          # what `before_purge` does; the purge itself is level 2's
            self.host.close_for_good()
        elif step.do == "tick":
            self.now += float(a["seconds"])
            self.host.tick()
        else:
            raise UnsupportedAction(step.do)

    def _wait(self, predicate, what: str) -> None:
        end = time.monotonic() + SETTLE_S
        while time.monotonic() < end:
            if predicate():
                return
            time.sleep(0.02)
        raise StepFailed(f"{what} did not settle")

    def _poster_settled(self) -> bool:
        """The station shows its poster state and, for a quote, the wall already lists it (the
        release block publishes the item after the station learns the pick)."""
        wall = self.http.get("/snapshot").json()["quote_wall"]
        state = (wall["station"] or {}).get("poster_state")
        return state == "no_quote" or (state == "ready"
                                       and any(p["id"] == f"quote-{self.station.cid}" for p in wall["posters"]))

    def _wait_ticker(self) -> None:
        st = self.station
        if st.cid is None or not st.net_up:
            return
        want = min(finals_after(self.sentences, st.live_s), TICKER_MAX)
        self._wait(lambda: len(self.http.get("/snapshot").json()["quote_wall"]["ticker"]) >= want, "the live ticker")

    def _restart_with_quota(self, fraction: float, margin_s: float) -> None:
        self._shutdown_host()
        used = max(0.0, fraction * BUDGET_S - margin_s)
        self.data.mkdir(parents=True, exist_ok=True)
        (self.data / "quota.json").write_text(
            '{"version": 1, "used_s": %s, "warned": %s, "exhausted": %s}' % (
                used, str(used >= 0.8 * BUDGET_S).lower(), str(used >= BUDGET_S).lower()), encoding="utf-8")
        self._boot()

    def _seed(self, n: int) -> None:
        from plugins.release.logic import build_item
        for k in range(1, n + 1):
            self.host.store.publish(build_item(
                item_id=f"quote-seed-{k}", kind="quote", at_ms=int((START_S - 3600 * k) * 1000),
                payload={"quote": f"The harbour clock should keep its old chime, number {k}.", "question_id": "q1",
                         "question": "What should this place keep?", "crew": "Night Owls",
                         "contribution_id": f"seed-{k}", "span": None, "language": "en"}))
        self.host.push()

    def _curate(self, action: str) -> None:
        cur = self.curator
        if action == "wrong-password":
            cur.open("not-the-password")
        elif action == "open":
            cur.open()
        else:
            cur.change(active=(action == "reactivate"))

    # --- capture ----------------------------------------------------------
    def settle(self) -> bool:
        return True

    def capture(self, step_id: str, png_dir: Path):
        wall = self.http.get("/snapshot").json()["quote_wall"]
        self.curator.refresh()
        station = wall["station"] or {}
        doms = {
            "station": {"phase": station.get("phase", UNEXPRESSIBLE), "recording": bool(station.get("recording")),
                        "paused": (station.get("paused_reason") or "none") if station.get("paused") else "none",
                        "poster": station.get("poster_state", "none"),
                        "net": "offline" if self.station.offline else "online", "crew": station.get("crew", ""),
                        "question": next((q["text"] for q in station.get("questions", [])
                                          if q["id"] == station.get("question_id")), ""),
                        "quote": (station.get("poster") or {}).get("quote", "")},
            "qwall": {"posters": len(wall["posters"]), "ticker": len(wall["ticker"]),
                      "station": self._station_key(station), "newest": (wall["posters"] or [{}])[0].get("quote", "")},
            "curation": {"auth": self.curator.auth, "items": len(self.curator.items),
                         "inactive": sum(not i["active"] for i in self.curator.items)},
        }
        frames = {"station": tuple(self.station.frames), "curation": tuple(self.curator.frames), "qwall": ()}
        self.station.frames, self.curator.frames = [], []
        return [RawCapture(SurfaceView(s, "example", "wire"), doms[s], frames[s], None, True) for s in self.scen.surfaces]

    @staticmethod
    def _station_key(station: dict) -> str:
        if not station:
            return "none"
        if station.get("paused"):
            return "closed" if station.get("paused_reason") == "closed" else "paused"
        return "recording" if station.get("recording") else "open"
