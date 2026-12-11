from __future__ import annotations

import json
from pathlib import Path

from shared.instance import load as load_instance
from shared.surface import ViewIntent
from shared.templates import load_template
from surfaces.inscribe_workshop.room import Connection, Room
from surfaces.inscribe_workshop.strings import render_strings_bytes

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"
EXAMPLE = REPO / "instances" / "example-workshop"
STATIC = REPO / "surfaces" / "inscribe_workshop" / "static"
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def _room(tmp_path, instance=True) -> Room:
    room = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path, tables=("01",),
                instance=load_instance(EXAMPLE) if instance else None, token="tok",
                base_url="https://phone.example.org", clock=lambda: 1700000000.0,
                log=lambda line: None)
    room.start()
    return room


def _to(room, cue):
    for step in PHASES[1:PHASES.index(cue) + 1]:
        room.advance(step, "operator")


def _phone(room, seat=1):
    got: list[dict] = []
    conn = Connection(lambda data: got.append(json.loads(data)) or True)
    table = room.table("01")
    table.connect(conn)
    table.on_text(conn, json.dumps({"type": "hello", "seat": seat}))
    return got


def _last(msgs, typ):
    found = [m for m in msgs if m["type"] == typ]
    return found[-1] if found else None


def test_transition_reaches_a_connected_phone_on_advance(tmp_path):
    room = _room(tmp_path)
    _to(room, "1b")
    msgs = _phone(room)
    room.advance("2", "operator")
    mode = _last(msgs, "room_mode")
    assert (mode["mode"], mode["label_key"]) == ("transition", "room.crossing")
    assert mode["colour"].startswith("#")
    room.advance("3", "operator")
    assert _last(msgs, "room_mode")["mode"] == "work"
    room.stop()


def test_hello_sends_the_cue_table_mode_and_a_desk_row_wins_until_the_next_cue(tmp_path):
    room = _room(tmp_path)
    _to(room, "7")
    assert _last(_phone(room), "room_mode")["label_key"] == "room.return"
    room.set_room_mode("work", None, None, "operator")
    assert room.room_mode()["mode"] == "work"
    room.advance("8", "operator")
    assert room.room_mode()["mode"] == "work"            # cue 8 has no transition
    room.stop()


def test_without_an_instance_cue_table_the_desk_alone_decides(tmp_path):
    room = _room(tmp_path, instance=False)
    _to(room, "2")
    assert room.room_mode() == {"mode": "work", "label_key": None, "colour": None}
    room.stop()


def test_late_phone_gets_the_last_cue_messages(tmp_path):
    room = _room(tmp_path)
    _to(room, "6")
    room.inject(ViewIntent(id="write-text:scene_state", block="write-text", kind="status",
                           audience="room", payload={"state": "ready", "version": 1,
                                                     "prologue": {"narration": "N", "lines": []}}),
                "01")
    room.inject(ViewIntent(id="poster:01", block="poster", kind="artefact", audience="room",
                           payload={"artefact": "poster-01.png", "title": "T"}), "01")
    msgs = _phone(room)
    assert _last(msgs, "step")["step"] == "prologue"
    assert _last(msgs, "scene_state")["state"] == "ready"
    assert _last(msgs, "release")["released_at"] == 1
    assert _last(msgs, "mic_off")["title"] == "T"
    room.advance("7", "operator")
    room.advance("8", "operator")
    later = _phone(room, seat=2)
    assert _last(later, "scene_state") is not None          # the prologue stays for feedback
    assert _last(later, "discussion_eval") is None
    room.stop()


def test_phone_strings_carry_the_instance_room_words():
    text = render_strings_bytes("en", STATIC, load_instance(EXAMPLE), log=lambda line: None)
    assert b'"crossing": "Crossing"' in text and b'"returnIcon": "reset"' in text


def test_a_phase_change_after_a_desk_row_wins_also_after_a_hub_restart(tmp_path):
    room = _room(tmp_path)
    _to(room, "1b")
    room.set_room_mode("work", None, None, "operator")
    room.advance("2", "operator")
    assert room.room_mode()["mode"] == "transition"
    room.stop()
    again = _room(tmp_path)
    assert again.room_mode()["mode"] == "transition"
    again.stop()


def test_room_mode_and_hello_never_wait_for_the_display_lock(tmp_path):
    # A wall poll holds the display lock and then takes table locks, so a hello (which holds
    # a table lock) must never need the display lock: with it held elsewhere, both return.
    import threading
    room = _room(tmp_path)
    _to(room, "7")
    held, release = threading.Event(), threading.Event()

    def poller():
        with room.display._lock:
            held.set()
            release.wait(10)

    poll = threading.Thread(target=poller, daemon=True)
    poll.start()
    assert held.wait(5)
    out: list = []

    def hello():
        out.append(room.room_mode())
        out.append(_last(_phone(room), "room_mode"))

    worker = threading.Thread(target=hello, daemon=True)
    worker.start()
    worker.join(3)
    blocked = worker.is_alive()
    release.set()
    poll.join(5)
    worker.join(5)
    assert not blocked, "room_mode/hello waited for the display lock"
    assert [m["label_key"] for m in out] == ["room.return", "room.return"]
    room.stop()


def _poster_intent():
    return ViewIntent(id="poster:01", block="poster", kind="artefact", audience="room",
                      payload={"artefact": "poster-01.png", "title": "T"})


def test_release_and_mic_off_replay_only_at_the_prologue_and_feedback_steps(tmp_path):
    room = _room(tmp_path)
    _to(room, "6")
    room.inject(_poster_intent(), "01")
    for seat, cue in ((2, "7"), (3, "8")):                   # prologue / feedback keep the poster
        room.advance(cue, "operator")
        msgs = _phone(room, seat=seat)
        assert _last(msgs, "release") is not None, cue
        assert _last(msgs, "mic_off") is not None, cue
    for cue in ("7", "6", "5"):                              # back to sort: both are dropped
        room.advance(cue, "operator")
    msgs = _phone(room, seat=4)
    assert _last(msgs, "release") is None and _last(msgs, "mic_off") is None
    room.stop()


def test_a_step_change_prunes_the_replay_of_the_old_step(tmp_path):
    room = _room(tmp_path)
    _to(room, "5")
    room.inject(ViewIntent(id="condense:discussion", block="condense", kind="status",
                           audience="room", payload={"points": [{"q": "Who?", "a": "Us"}]}),
                "01")
    assert _last(_phone(room), "discussion_eval") is not None      # replayed while at sort
    _to_from = ("6", "7", "8")
    for cue in _to_from:
        room.advance(cue, "operator")
    assert _last(_phone(room, seat=2), "discussion_eval") is None   # gone with the step
    room.inject(ViewIntent(id="feedback-round:status", block="feedback-round", kind="status",
                           audience="room", payload={"keywords": ["one"]}), "01")
    room.inject(ViewIntent(id="talk:feedback", block="talk", kind="status", audience="room",
                           payload={"seconds": {"01:P1": 4.0}, "average_seconds": 4.0,
                                    "participants": 1}), "01")
    late = _phone(room, seat=3)
    assert _last(late, "feedback_keywords") is not None
    assert _last(late, "feedback_talk_share") is not None
    room.advance("9", "operator")
    for cue in ("8", "7", "6", "5"):
        room.advance(cue, "operator")
    back = _phone(room, seat=4)
    assert _last(back, "feedback_keywords") is None
    assert _last(back, "feedback_talk_share") is None
    room.stop()


def _wall(room):
    return room.display.wall_state()


def test_a_real_room_gives_the_wall_themes_at_cue_5_and_the_feedback_themes_at_8(tmp_path):
    from surfaces.external_display import scenario as scenario_mod
    from surfaces.inscribe_workshop import scenario_play
    room = _room(tmp_path)
    scen = scenario_mod.load(load_instance(EXAMPLE))
    ids = [p.id for p in room.template.phases]
    _to(room, "5")
    scenario_play.play(room, scen, "5")
    state = _wall(room)
    group = next(g for g in state["groups"] if g["table"] == "01")
    assert state["terms"], "the table's own terms reach the wall"
    assert [th["name"] for th in group["themes"]] == ["Light on the water", "Ways across"]
    assert all(th["term_ids"] for th in group["themes"])
    for cue in ids[ids.index("5") + 1:ids.index("8") + 1]:
        room.advance(cue, "operator")
    scenario_play.play(room, scen, "8")
    state = _wall(room)
    # the scenario's themes name two keywords each; a heading needs three (as before)
    assert all(len(th["term_ids"]) >= 3 for th in state["feedback_wall"]["themes"])
    assert state["feedback_wall"]["themes"] == []
    room.stop()
