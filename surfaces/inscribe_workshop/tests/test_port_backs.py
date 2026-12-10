"""One test per port-back of issue #383 (measurements L-n). Each names the mutant it kills."""
from __future__ import annotations

import json
from pathlib import Path

from shared import instance as instance_mod
from shared.surface import UserAction, ViewIntent
from shared.templates import load_template
from surfaces.inscribe_workshop.room import Connection, Room

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"


def room_at(tmp_path, phase: str, tables=("01",)) -> Room:
    tpl = load_template(REPO / "templates" / "inscribe" / "template.toml", "workshop")
    room = Room(template=tpl, run_dir=tmp_path, tables=list(tables),
                instance=instance_mod.load(EXAMPLE), token="t", base_url="http://x",
                log=lambda line: None, clock=lambda: 1700000000.0)
    room.start()
    ids = [p.id for p in tpl.phases]
    for step in ids[1:ids.index(phase) + 1]:
        room.advance(step, "test")
    return room


def seat_socket(room: Room, seat: int, nn: str = "01") -> list[dict]:
    sent: list[dict] = []
    conn = Connection(lambda data: sent.append(json.loads(data)) or True)
    room.table(nn).connect(conn)
    room.table(nn).on_text(conn, json.dumps({"type": "hello", "seat": seat, "device": f"d{seat}"}))
    return sent


def of(sent: list[dict], typ: str) -> list[dict]:
    return [m for m in sent if m["type"] == typ]


def test_l3_a_final_reaches_every_phone_as_the_live_transcript(tmp_path):
    # kills the mutant "feed_final only dispatches to blocks" (today's code)
    room = room_at(tmp_path, "3")
    try:
        sent = seat_socket(room, 1)
        room.feed_final("01", {"speaker": "01:P2", "text": "the bridge is gone", "turn_id": "t9"})
        words = of(sent, "words")
        assert words and {k: words[-1][k] for k in ("person", "text", "final", "filtered", "utt_id")} == {
            "person": "P2", "text": "the bridge is gone", "final": True, "filtered": False, "utt_id": "t9"}
        assert of(sent, "words_confirmed")[-1]["text"] == "the bridge is gone"
        room.feed_final("01", {"speaker": "P2", "text": "   "})
        assert len(of(sent, "words")) == 1                      # a blank final sends nothing
    finally:
        room.stop()


from surfaces.inscribe_workshop.wire import TableWire


def test_l5_confirmed_words_reach_the_phone_as_terms():
    # kills the mutant "no rule for words-confirmed" (today's code)
    tpl = load_template(REPO / "templates" / "inscribe" / "template.toml", "workshop")
    wire = TableWire("01", [p.id for p in tpl.phases], start_from_desk=True)
    intent = ViewIntent(id="words-confirmed", block="capture-terms", kind="artefact", audience="room",
                        payload={"confirmed": [{"word": "bridge", "mentions": 2, "persons": ["P1", "P2"],
                                                "confirmed": True}, {"mentions": 1}]})
    assert wire.on_intent(intent) == [("terms", {"terms": [{"term": "bridge", "persons": ["P1", "P2"]}]})]
    words = ViewIntent(id="words", block="capture-terms", kind="artefact", audience="room",
                       payload={"words": []})
    assert wire.on_intent(words) == []          # the ranked word list is not the live transcript


def test_l7_the_role_prompt_goes_to_its_own_seat_only(tmp_path):
    # kills the mutant "role_prompt dropped" (today) and "role_prompt broadcast to the table"
    room = room_at(tmp_path, "1")
    try:
        one, two = seat_socket(room, 1), seat_socket(room, 2)
        room.inject(ViewIntent(id="role_prompt:P1", block="intro-round", kind="status",
                               audience="person:P1",
                               payload={"key": "roleDetected", "role": "Weaver"}), "01")
        assert of(one, "role_prompt")[-1] == {**of(one, "role_prompt")[-1],
                                              "key": "roleDetected", "role": "Weaver"}
        assert of(two, "role_prompt") == []
    finally:
        room.stop()


def test_l8_a_phone_pick_and_done_move_the_interview(tmp_path):
    # kills the mutant "phone interview input ignored" (today: on_text drops pick/turn_*)
    room = room_at(tmp_path, "2")              # seated before the interview opens, as a real table is
    try:
        sent = seat_socket(room, 1)
        for seat in (2, 3, 4, 5):
            seat_socket(room, seat)
        room.advance("3", "test")
        table = room.table("01")
        conn = table._conns[0]
        table.on_text(conn, json.dumps({"type": "turn_start", "t": 1.0, "id": "s1"}))
        q = of(sent, "questions")[-1]
        table.on_text(conn, json.dumps({"type": "pick", "question_id": q["question_id"],
                                        "option_id": q["options"][0]["id"], "t": 2.0, "id": "p1"}))
        assert of(sent, "picked"), "a phone pick must reach the interview block"
        turns_before = len(of(sent, "turn"))
        table.on_text(conn, json.dumps({"type": "turn_done", "t": 3.0, "id": "d1"}))
        assert len(of(sent, "turn")) > turns_before
    finally:
        room.stop()


from surfaces.inscribe_workshop.app import create_app


def desk_socket(room: Room, nn: str = "01") -> list[dict]:
    create_app(room)
    sent: list[dict] = []
    conn = Connection(lambda data: sent.append(json.loads(data)) or True)
    room.table(nn).connect(conn)
    room.table(nn).on_text(conn, json.dumps({"type": "hello", "client": "desk"}))
    return sent


def test_l6_a_reloaded_phone_and_desk_get_the_interview_state(tmp_path):
    # kills the mutant "hello replays no turn/questions" (today)
    room = room_at(tmp_path, "3")
    try:
        room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "start"}, 1.0))
        late_phone = seat_socket(room, 4)
        late_desk = desk_socket(room)
        for sent in (late_phone, late_desk):
            assert of(sent, "turn") and of(sent, "questions")
    finally:
        room.stop()


def test_l9_desk_state_carries_intro_speaker_interview_and_poster(tmp_path):
    # kills the mutants "vorstellen None", "speaking_seat only in feedback", "poster status None"
    room = room_at(tmp_path, "1b")
    try:
        for seat in range(1, 6):
            seat_socket(room, seat)
        room.vorstellen_tap("01", 1, "vorstellen_speak")
        room.feed_final("01", {"speaker": "P1", "text": "I weave cloth", "turn_id": "i1"})
        desk = desk_socket(room)
        v = of(desk, "desk_state")[-1]["vorstellen"]
        assert v and v["stt"]["P1"] == "STT ok (3 words)" and v["stt_tick"]["P1"] == "·"
    finally:
        room.stop()
    room = room_at(tmp_path / "b", "3")
    try:
        room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "start"}, 1.0))
        create_app(room)
        state = room.desk.state("01")
        assert state["interview_t0"] is not None
        turn = room.table("01")._replay.get("turn") or {}
        assert turn.get("state") == "answering" and turn.get("person") == "P1"
        assert state["speaking_seat"] == 1
    finally:
        room.stop()
    room = room_at(tmp_path / "c", "6")
    try:
        room.inject(ViewIntent(id="poster:01", block="poster", kind="artefact", audience="room",
                               payload={"artefact": "poster-01.png", "title": "Bridge",
                                        "w": 900, "h": 1200, "version": 1}), "01")
        create_app(room)
        assert room.desk.state("01")["poster"]["status"] == "ok"
    finally:
        room.stop()


def test_l2_the_cue_sheet_comes_from_the_instance(tmp_path):
    # kills the mutant "static cue sheet only" (today: the desk always shows the example's cue sheet)
    import shutil

    from fastapi.testclient import TestClient

    from surfaces.inscribe_workshop.app import create_app
    inst_dir = tmp_path / "inst"
    shutil.copytree(EXAMPLE, inst_dir)
    sheet = json.loads((inst_dir / "content" / "cue-sheet.json").read_text(encoding="utf-8"))
    sheet["title"] = "Another invented title"
    (inst_dir / "content" / "cue-sheet.json").write_text(json.dumps(sheet), encoding="utf-8")
    tpl = load_template(REPO / "templates" / "inscribe" / "template.toml", "workshop")
    room = Room(template=tpl, run_dir=tmp_path / "run", tables=["01"],
                instance=instance_mod.load(inst_dir), token="t", base_url="http://x",
                log=lambda line: None)
    room.start()
    try:
        client = TestClient(create_app(room))
        body = client.get("/desk/cue-sheet-data.js").text
        assert body.startswith("export const CUE_SHEET = ") and "Another invented title" in body
        assert "Another invented title" in client.get("/table/01/cue-sheet-data.js").text
    finally:
        room.stop()



def test_l1_the_speak_queue_carries_no_top_rule_in_the_discussion():
    # kills the mutant "border-top reset dropped" (today: the earlier sort/setting rule wins, a hairline shows)
    import re
    css = (REPO / "stage" / "static" / "workshop" / "workshop.css").read_text(encoding="utf-8")
    rule = re.search(r"\.speak-queue, body\[data-step\] \.speak-queue \{([^}]*)\}", css)
    assert rule and "border-top: 0" in rule.group(1)
    border = css.index('body[data-step="sort"] .speak-queue, body[data-step="setting"] .speak-queue')
    assert rule.start() > border               # the reset comes later, same specificity: it wins


def test_interview_views_follow_the_turn_seat(tmp_path):
    # kills the mutant "the mic seat is always seat 1": the answering seat's phone must be
    # told "mic" and the seat before it in the ring "questions", turn after turn.
    room = room_at(tmp_path, "3")
    try:
        socks = {s: seat_socket(room, s) for s in range(1, 6)}
        seen = set()
        for turn in range(1, 6):
            room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "start"},
                                            room.clock()))
            person = of(socks[1], "turn")[-1]["person"]
            mic = int(person[1:])
            seen.add(mic)
            views = {s: [m["view"] for m in of(sent, "view_state")][-1] for s, sent in socks.items()}
            assert views[mic] == "mic", (turn, person, views)
            assert views[(mic - 2) % 5 + 1] == "questions", (turn, person, views)
            room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "done"},
                                            room.clock()))
        # kills the mutant "seat <= ring_size becomes seat < ring_size": the last seat must get the mic too
        assert 5 in seen, seen
    finally:
        room.stop()


def test_a_finished_turn_does_not_move_the_mic_seat():
    # kills the mutants that drop "ready" or "pass_on" from the exclusion in follow_interview: those states
    # still name the last speaker and must not move the mic, even if a person is set
    from surfaces.inscribe_workshop.seats import SeatState
    for state in ("ready", "pass_on"):
        seats = SeatState()
        assert seats.follow_interview("turn", {"state": "answering", "person": "P2"}) is True
        assert seats.follow_interview("turn", {"state": state, "person": "P4"}) is False, state
        assert seats._turn_seat == 2, state
    seats = SeatState()
    assert seats.follow_interview("turn", {"state": "answering", "person": "P5"}) is True
    assert seats._turn_seat == 5


def test_the_interview_state_ends_with_the_interview_phase(tmp_path):
    # Reason: final review -- step is also None at cue 4, so 3 -> 4 kept the turn, the clock and the mic seat
    room = room_at(tmp_path, "3")
    try:
        socks = {s: seat_socket(room, s) for s in range(1, 6)}
        room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "start"}, 1.0))
        create_app(room)
        assert room.desk.state("01")["speaking_seat"] == 1
        room.advance("4", "test")
        state = room.desk.state("01")
        assert state["speaking_seat"] is None and state["interview_t0"] is None
        table = room.table("01")
        assert table.seats.mic_seat() == 1 and table.seats._turn_seat is None
        late = seat_socket(room, 5, nn="01")
        assert not of(late, "turn") and not of(late, "questions") and not of(late, "picked")
    finally:
        room.stop()


def test_vorstellen_is_only_on_the_desk_state_of_the_intro_cue(tmp_path):
    # Reason: final review -- vorstellen_live stayed in the replay, so every later cue showed the skip button
    room = room_at(tmp_path, "1b")
    try:
        for seat in range(1, 6):
            seat_socket(room, seat)
        room.vorstellen_tap("01", 1, "vorstellen_speak")
        create_app(room)
        assert room.desk.state("01")["vorstellen"]
        room.advance("2", "test")
        assert room.desk.state("01")["vorstellen"] is None
        room.advance("3", "test")
        assert room.desk.state("01")["vorstellen"] is None
    finally:
        room.stop()


def test_after_done_the_finished_speaker_keeps_the_mic_view_gap_g21(tmp_path):
    # Pins the current behaviour (gate entry G-21): the surface sends no seat:presence, so the
    # mic does not move on `done`; it stays with the last speaker until the next start.
    room = room_at(tmp_path, "3")
    try:
        socks = {s: seat_socket(room, s) for s in range(1, 6)}
        room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "start"}, 1.0))
        room.act_table("01", UserAction("turn:control", "tap", "operator", {"op": "done"}, 2.0))
        assert of(socks[1], "turn")[-1]["state"] == "pass_on"
        views = {s: [m["view"] for m in of(sent, "view_state")][-1] for s, sent in socks.items()}
        assert views[1] == "mic" and views[5] == "questions"
    finally:
        room.stop()


def test_desk_state_survives_a_turn_without_a_numeric_person(tmp_path):
    # Reason: final review -- int(person[1:]) raised ValueError inside send_states under the table lock
    room = room_at(tmp_path, "3")
    try:
        create_app(room)
        room.table("01")._replay["turn"] = {"state": "answering", "person": "P"}
        assert room.desk.state("01")["speaking_seat"] is None
    finally:
        room.stop()
