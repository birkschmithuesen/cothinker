# tools/parity/extract_port.py
"""Port extractor: the port's DOM probes and wire frames -> matrix vocabulary."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping

from tools.parity import extract_common
from tools.parity.extract import blank
from tools.parity.vocab import UNEXPRESSIBLE, sha8

STRINGS = Path(__file__).resolve().parents[2] / "surfaces" / "inscribe_workshop" / "static" / "strings.en.js"
PORT_EVENTS = {
    "hello": "ev.seat.hello", "seats": "ev.seat.assigned", "seat_status": "ev.seat.assigned",
    "view_state": "ev.view.assign",
    "step": "ev.step.changed", "turn": "ev.turn.state", "picked": "ev.turn.picked",
    "speak_queue": "ev.speak.queue", "speak_request": "ev.speak.request", "speak_done": "ev.speak.done",
    "mic_permission": "ev.mic.permission", "mic_off": "ev.mic.off", "vorstellen": "ev.intro.state",
    "questions": "ev.questions", "release": "ev.release", "goodbye": "ev.goodbye",
    "room_mode": "ev.room.mode", "desk_state": "ev.desk.state", "desk_control": "ev.desk.control",
    "desk_control_result": "ev.desk.result",
    "wall_state": "ev.wall.state", "cue_index": "ev.cue.index",
    "floor_seats": "ev.floor.seats",
}


def port_resume_kinds(path: Path = STRINGS) -> dict[str, str]:
    text = Path(path).read_text(encoding="utf-8")
    out = {}
    for key, kind in (("micBusy", "busy"), ("micBlocked", "blocked"), ("micResumeTap", "tap")):
        m = re.search(key + r'\s*:\s*"([^"]*)"', text)
        if m:
            out[sha8(m.group(1))] = kind
    return out


class PortExtractor:
    def __init__(self, resume_kinds: Mapping[str, str]) -> None:
        self.resume_kinds = dict(resume_kinds)

    def facts(self, cap, doc: dict) -> dict:
        s, dom = cap.view.surface, cap.dom or {}
        if s == "phone":
            return extract_common.phone_facts(dom, doc, self.resume_kinds)
        f = blank(doc, s)
        if s == "wall" and dom:
            f["wall.room_mode"] = "transition" if dom.get("roomMode") else "work"
            if dom.get("empty") is not None:
                f["wall.empty"] = bool(dom.get("empty"))
            if dom.get("emptyGroups") is not None:
                f["wall.empty_groups"] = int(dom.get("emptyGroups"))
            if dom.get("groups") is not None:
                f["wall.groups"] = int(dom.get("groups"))
            f["wall.posters"] = int(dom.get("posters", 0))
            if dom.get("goodbye") is not None:
                f["wall.goodbye"] = bool(dom.get("goodbye"))
            f["wall.steps_band"] = bool(dom.get("step"))
        elif s == "floor" and dom:
            f["floor.seat_qr"] = int(dom.get("qr", 0))
            f["floor.seat_marker"] = int(dom.get("marker", 0))
            for key, fact in (("gateOpen", "floor.qr_gate"), ("blackout", "floor.blackout"),
                              ("testgrid", "floor.testgrid"), ("feedbackCircle", "floor.feedback_circle")):
                if fact in doc["facts"] and dom.get(key) is not None:
                    f[fact] = bool(dom[key])
        elif s == "room" and dom:
            f["room.mode"] = "projection" if dom.get("projection") else "fit"
            f["room.frames"] = int(dom.get("frames", 0))
        elif s == "odesk" and dom:
            f["odesk.ring_mic_ok"] = int(dom.get("micOk", 0))
            f["odesk.ring_mic_missing"] = int(dom.get("micMissing", 0))
            f["odesk.offline"] = bool(dom.get("offline"))
            f["odesk.go_due"] = bool(dom.get("goDue"))
            f["odesk.force_start"] = bool(dom.get("forceStart"))
            gate = dom.get("micGate", "")
            f["odesk.mic_gate_line"] = gate if gate in ("dash", "ok", "blocked", "override") else UNEXPRESSIBLE
        elif s == "tdesk" and dom:
            f["tdesk.layout"] = "seats" if dom.get("seats", 0) else "views"
            f["tdesk.size"] = "big" if dom.get("wide") else "phone"
            f["tdesk.phase_bar"] = (dom.get("phaseMode") or UNEXPRESSIBLE) if dom.get("phaseBar") else "hidden"
            if f["tdesk.phase_bar"] not in ("hidden", "manual", "auto"):
                f["tdesk.phase_bar"] = UNEXPRESSIBLE
            f["tdesk.timer_over"] = bool(dom.get("over"))
            f["tdesk.pending"] = bool(dom.get("pending"))
            f["tdesk.demo"] = bool(dom.get("demo"))
            f["tdesk.solo"] = bool(dom.get("solo"))
            f["tdesk.stt"] = dom.get("stt") if dom.get("stt") in ("live", "fallback", "disabled") else UNEXPRESSIBLE
        elif s == "results" and dom:
            path, http = dom.get("path", ""), dom.get("http", "")
            page = ("landing" if path == "/" else "index" if path == "/results/" else
                    "graph" if path.endswith("/graph/") else "table" if "/results/tisch/" in path else UNEXPRESSIBLE)
            f["results.page"] = "not-found" if http == "404" else page
            f["results.http"] = http if http in ("200", "302", "404", "410") else UNEXPRESSIBLE
            f["results.entries"] = int(dom.get("entries", 0))
            f["results.poster"] = bool(dom.get("poster"))
        elif s == "feedback" and dom:
            st = dom.get("state", "")
            f["feedback.state"] = st if st in doc["facts"]["feedback.state"]["values"] else UNEXPRESSIBLE
            http = dom.get("http", "")
            f["feedback.http"] = http if http in ("200", "400", "404") else UNEXPRESSIBLE
        elif s == "group" and dom:
            ph = dom.get("phase", "")
            f["group.phase"] = ph if ph in doc["facts"]["group.phase"]["values"] else UNEXPRESSIBLE
            tab = dom.get("tab", "")
            f["group.tab"] = tab if tab in ("chat", "stand", "textbuch", "buehne") else UNEXPRESSIBLE
            f["group.tab_cothinker"] = bool(dom.get("cothinker"))
            f["group.chat"] = bool(dom.get("chat"))
            f["group.interview_mode"] = bool(dom.get("interview"))
            f["group.stepper"] = int(dom.get("stepper", 0))
        elif s == "monitor" and dom:
            f["monitor.groups"] = int(dom.get("cards", 0))
            f["monitor.interview_badge"] = int(dom.get("interviewBadges", 0))
            f["monitor.attention"] = int(dom.get("attention", 0))
        elif s == "ticker" and dom:
            f["ticker.entries"] = int(dom.get("entries", 0))
            f["ticker.newest"] = bool(dom.get("newest"))
            f["ticker.aged"] = int(dom.get("aged", 0))
        return f

    def events(self, cap, doc: dict) -> list:
        return extract_common.map_events(cap.frames, PORT_EVENTS, doc)
