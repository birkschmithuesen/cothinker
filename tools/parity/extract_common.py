# tools/parity/extract_common.py
"""Probe -> fact mapping for DOM both builds share (the phone), and frame -> event mapping."""
from __future__ import annotations

from collections import Counter
from typing import Mapping, Sequence

from tools.parity.extract import blank
from tools.parity.vocab import IDENT, UNEXPRESSIBLE


def _enum(doc: dict, name: str, value):
    return value if value in doc["facts"][name].get("values", []) else UNEXPRESSIBLE


def phone_facts(dom: Mapping, doc: dict, resume_kinds: Mapping[str, str]) -> dict:
    f = blank(doc, "phone")
    if not dom:
        return f
    f["phone.panel"] = _enum(doc, "phone.panel", dom.get("panel"))
    f["phone.step"] = _enum(doc, "phone.step", dom.get("step"))
    f["phone.turn_state"] = _enum(doc, "phone.turn_state", dom.get("turnState") or "none")
    f["phone.mic_button"] = _enum(doc, "phone.mic_button", dom.get("micButton"))
    f["phone.mic_status"] = _enum(doc, "phone.mic_status", dom.get("micStatus"))
    f["phone.control"] = {True: "locked", False: "unlocked"}.get(dom.get("controlLocked"), UNEXPRESSIBLE)
    f["phone.mic"] = {"granted": "granted", "refused": "refused", "none": "pending", "": "pending"}.get(
        dom.get("mic", ""), UNEXPRESSIBLE)
    f["phone.login_mic"] = _enum(doc, "phone.login_mic", dom.get("loginMic"))
    if not dom.get("micResumeVisible"):
        f["phone.mic_resume"] = "hidden"
    else:
        f["phone.mic_resume"] = resume_kinds.get(dom.get("micResumeTextSha", ""), UNEXPRESSIBLE)
    f["phone.seat_taken"] = _enum(doc, "phone.seat_taken", dom.get("seatTakenReason") or "none") \
        if dom.get("panel") == "seat-taken" else "none"
    f["phone.room_mode"] = dom.get("roomMode") == "transition"
    f["phone.goodbye"] = dom.get("goodbye") == "1"
    f["phone.feedback_mode"] = _enum(doc, "phone.feedback_mode", dom.get("feedbackMode") or "off")
    f["phone.audio"] = _enum(doc, "phone.audio", dom.get("audio") or "off")
    f["phone.mic_off"] = dom.get("micOff") == "1"
    f["phone.scene"] = _enum(doc, "phone.scene", dom.get("sceneState") or "none")
    return f


# Phone telemetry the client sends on its own clock (voice-level samples, "shown" acknowledgements,
# rate-limited client log lines): how many arrive in a step, and whether one lands before or after a
# step boundary, is timing, not behaviour. They are not recorded, so two runs of one build diff clean.
TELEMETRY_TYPES = frozenset({"vad", "shown", "client_log", "gain_cal"})


def map_events(frames: Sequence[Mapping], table: Mapping[str, str], doc: dict) -> list[dict]:
    counts: Counter = Counter()
    for fr in frames:
        j = fr.get("json")
        raw = j.get("type") if isinstance(j, dict) else None
        if not raw or (raw in TELEMETRY_TYPES and fr.get("dir") == "c2s"):
            continue
        name = table.get(raw)
        if name is None:
            raw_id = raw if IDENT.match(str(raw)) else "unparseable"
            counts[("ev.unmapped", fr.get("dir", "s2c"), raw_id)] += 1
        else:
            counts[(name, fr.get("dir", doc["events"][name]["dir"]), None)] += 1
    out = []
    for (name, d, raw), n in sorted(counts.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] or "")):
        ev = {"name": name, "dir": d, "n": n}
        if raw is not None:
            ev["raw_type"] = raw
        out.append(ev)
    return out
