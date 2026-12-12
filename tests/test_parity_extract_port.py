# tests/test_parity_extract_port.py
from tools.parity import extract, extract_common, matrix
from tools.parity.extract_port import PORT_EVENTS, PortExtractor, port_resume_kinds
from tools.parity.target import RawCapture, SurfaceView
from tools.parity.vocab import UNEXPRESSIBLE, sha8

DOC = matrix.load()
KINDS = port_resume_kinds()


def phone_cap(**dom):
    base = {"panel": "board", "step": "interview", "mic": "granted", "micOff": "", "feedbackMode": "",
            "roomMode": "", "goodbye": "", "audio": "on", "sceneState": "", "micResumeVisible": False,
            "micResumeText": "", "loginMic": "allowed", "seatTakenReason": "", "controlLocked": False,
            "turnState": "ready", "micButton": "start", "micStatus": "not_yet"}
    base.update(dom)
    return RawCapture(SurfaceView("phone", "seat1", "dom"), base, (), None, True)


def test_resume_kinds_cover_three_texts():
    assert sorted(KINDS.values()) == ["blocked", "busy", "tap"]


def test_phone_facts_pass_the_contract():
    ex = PortExtractor(KINDS)
    facts = ex.facts(phone_cap(), DOC)
    assert extract.check_extracted("phone", facts, [], DOC) == set()
    assert facts["phone.panel"] == "board" and facts["phone.login_mic"] == "allowed"


def test_mic_resume_kind_from_its_text_hash():
    ex = PortExtractor(KINDS)
    busy = next(h for h, k in KINDS.items() if k == "busy")
    facts = extract_common.phone_facts({"micResumeVisible": True, "micResumeTextSha": busy}, DOC, KINDS)
    assert facts["phone.mic_resume"] == "busy"
    assert ex.facts(phone_cap(micResumeVisible=True, micResumeTextSha="sha8:00000000"), DOC)[
        "phone.mic_resume"] == UNEXPRESSIBLE


def test_unknown_panel_is_unexpressible_not_an_error():
    facts = PortExtractor(KINDS).facts(phone_cap(panel="something-new"), DOC)
    assert facts["phone.panel"] == UNEXPRESSIBLE


def test_unmapped_frame_type_is_reported():
    frames = ({"dir": "s2c", "json": {"type": "brand_new"}}, {"dir": "s2c", "json": {"type": "turn"}},
              {"dir": "s2c", "json": {"type": "turn"}})
    cap = RawCapture(SurfaceView("phone", "seat1", "dom"), {}, frames, None, True)
    events = PortExtractor(KINDS).events(cap, DOC)
    assert {"name": "ev.unmapped", "dir": "s2c", "n": 1, "raw_type": "brand_new"} in events
    assert {"name": "ev.turn.state", "dir": "s2c", "n": 2} in events
    assert extract.check_extracted("phone", extract.blank(DOC, "phone"), events, DOC) == set()


def test_phone_telemetry_is_not_recorded():
    frames = ({"dir": "c2s", "json": {"type": "vad"}}, {"dir": "c2s", "json": {"type": "shown"}},
              {"dir": "c2s", "json": {"type": "client_log"}}, {"dir": "c2s", "json": {"type": "gain_cal"}},
              {"dir": "s2c", "json": {"type": "vad"}})
    cap = RawCapture(SurfaceView("phone", "seat1", "dom"), {}, frames, None, True)
    # only the server-to-client frame of an unknown type is still reported
    assert PortExtractor(KINDS).events(cap, DOC) == [
        {"name": "ev.unmapped", "dir": "s2c", "n": 1, "raw_type": "vad"}]


def test_every_mapped_event_is_declared():
    assert set(PORT_EVENTS.values()) - set(DOC["events"]) == set()


def test_results_and_feedback_facts_pass_the_contract():
    ex = PortExtractor(KINDS)
    res = ex.facts(RawCapture(SurfaceView("results", "page", "dom"),
                              {"path": "/results/", "http": "200", "entries": 2, "poster": True}, (), None, True), DOC)
    assert res["results.page"] == "index" and res["results.entries"] == 2
    assert extract.check_extracted("results", res, [], DOC) == set()
    fb = ex.facts(RawCapture(SurfaceView("feedback", "seat1", "dom"), {"state": "saved", "http": "200"}, (), None, True), DOC)
    assert fb["feedback.state"] == "saved"
    assert extract.check_extracted("feedback", fb, [], DOC) == set()


def test_control_lock_is_unexpressible_without_a_hook():
    assert PortExtractor(KINDS).facts(phone_cap(controlLocked=None), DOC)["phone.control"] == UNEXPRESSIBLE


def test_resume_kind_hash_matches_probe_normalisation():
    assert sha8("  Tap to   turn the mic back on ") in KINDS
