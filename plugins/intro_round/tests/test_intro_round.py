# CoThinker — tests of plugins/intro_round (mic check, role finding, introduction round)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Golden-pinned tests for the `intro-round` block (issue #90). The intro
order/skip golden fixtures under `tests/golden/intro_round/` were recorded
from the previous one-day implementation's own pure introduction-round
module (procedure in the task brief); the role/points/desk/mic-check
fixtures are derived directly from that implementation's hub payload
builders, read at the same commit.

    python3 -m pytest -q plugins/intro_round/tests
"""
from __future__ import annotations

import json
from pathlib import Path

from plugins.intro_round import make_plugin
from plugins.intro_round.intro import IntroRound
from plugins.intro_round.mic_check import TICK_FAIL, TICK_OK
from plugins.intro_round.roles import points_payload, role_finding_card_payload, role_for_seat
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore

GOLDEN = Path(__file__).resolve().parents[3] / "tests" / "golden" / "intro_round"


def _golden(name: str) -> dict:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


def _effect_dict(e) -> dict:
    return {"type": type(e).__name__, **vars(e)}


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def set(self, t: float) -> None:
        self.t = t


class FakeLane:
    """A `LanePort` double: `submit` calls `on_result` synchronously with the
    next scripted reply, in submission order."""

    def __init__(self, replies) -> None:
        self._replies = list(replies)
        self.submitted: list = []

    def submit(self, job_id, prompt, *, on_result, on_dropped) -> None:
        self.submitted.append((job_id, prompt))
        on_result(self._replies.pop(0), 0.1)

    def stats(self) -> dict:
        return {}


def _ctx(tmp_path, emitted, clock, agent=None):
    return PluginContext(instance=None, session_dir=tmp_path,
                        state=StateStore(tmp_path / "intro-round"), agent=agent,
                        llm=None, language="en", clock=clock,
                        emit=emitted.append, artefact=lambda name, text: None)


def _new_block(tmp_path, config, agent=None, clock=None):
    emitted: list = []
    clock = clock or FakeClock()
    block = make_plugin()
    block.start(_ctx(tmp_path, emitted, clock, agent=agent), config)
    return block, emitted, clock


def _phase(to: str):
    return CoreEvent("phase", {"to": to})


def _action(intent_id, kind, person, payload, at=0.0):
    return CoreEvent("action", {"intent_id": intent_id, "kind": kind,
                                "person": person, "payload": payload, "at": at})


def _utterance(speaker, text):
    return CoreEvent("utterance", {"speaker": speaker, "text": text})


def _intent(emitted, intent_id):
    return next(i for i in reversed(emitted) if i.id == intent_id)


# --- test_intro_order_matches_golden ---------------------------------------

def test_intro_order_matches_golden():
    case = _golden("order.input.json")
    expected = _golden("order.expected.json")
    clock = FakeClock()
    round_ = IntroRound(tuple(case["order"]), clock, per_person_s=case["per_person_s"],
                        blink_s=case["blink_s"])
    for step, want in zip(case["steps"], expected):
        clock.set(step["t"])
        effects = getattr(round_, step["call"])(*step["args"])
        assert [_effect_dict(e) for e in effects] == want["effects"], step["label"]
        assert round_.payload() == want["payload"], step["label"]


# --- test_skip_and_force_end ------------------------------------------------

def test_skip_and_force_end():
    case = _golden("skip.input.json")
    expected = _golden("skip.expected.json")
    clock = FakeClock()
    round_ = IntroRound(tuple(case["order"]), clock, per_person_s=case["per_person_s"],
                        blink_s=case["blink_s"])
    for step, want in zip(case["steps"], expected):
        clock.set(step["t"])
        effects = getattr(round_, step["call"])(*step["args"])
        assert [_effect_dict(e) for e in effects] == want["effects"], step["label"]
        assert round_.payload() == want["payload"], step["label"]

    # Cleo is now mid-turn (the last golden step); an operator forced end
    # closes the round at once, unlike a skip, which would let her finish.
    assert round_.current == "Cleo" and round_.speaking == "Cleo"
    clock.set(8.0)
    effects = round_.force_end()
    assert [_effect_dict(e) for e in effects] == [
        {"type": "MicReleased", "person": "Cleo", "expired": False},
        {"type": "IntroRoundEnded"},
    ]
    assert round_.finished
    assert round_.speaking is None and round_.current is None
    assert round_.done == ["Ada"]
    assert round_.skipped == ["Ben", "Cleo", "Deb"]

    # Already finished: a second forced end is a no-op.
    assert round_.force_end() == []


# --- test_points_payload_matches_golden ------------------------------------

def test_points_payload_matches_golden():
    case = _golden("roles.input.json")
    expected = _golden("points.expected.json")
    assert points_payload(case["roles"], case["icons"]) == expected


# --- test_role_finding_card_matches_golden ---------------------------------

def test_role_finding_card_matches_golden(tmp_path):
    case = _golden("roles.input.json")
    expected = _golden("role_finding_card.expected.json")
    scout = role_for_seat(case["roles"], 1)
    scribe = role_for_seat(case["roles"], 3)
    assert role_finding_card_payload(scout, case["icons"]) == expected["1"]
    assert role_finding_card_payload(scribe, case["icons"]) == expected["3"]

    # The block emits the same card per configured person, once, on entering
    # the role-finding phase -- plus `role_names` (room) and `role_prompt`
    # (the deterministic "roleDetected" case, see `roles.py`'s own docstring
    # on what is -- and is not -- ported from the voice-driven original).
    config = {"persons": ["P1", "P3"], "roles": case["roles"], "icons": case["icons"]}
    block, emitted, _clock = _new_block(tmp_path, config)
    block.on_event(_phase("1"))
    card_p1 = _intent(emitted, "role_finding_card:P1")
    card_p3 = _intent(emitted, "role_finding_card:P3")
    assert card_p1.audience == "person:P1" and card_p1.payload["card"] == expected["1"]
    assert card_p3.audience == "person:P3" and card_p3.payload["card"] == expected["3"]
    names = _intent(emitted, "role_names")
    assert names.audience == "room"
    assert names.payload == {"names": {"P1": "Ada · scout", "P3": "scribe"}}
    prompt_p1 = _intent(emitted, "role_prompt:P1")
    assert prompt_p1.payload == {"key": "roleDetected", "role": "Ada · scout"}


# --- test_desk_payload_matches_golden --------------------------------------

def _run_turns(block, clock, turns):
    for turn in turns:
        person, text = turn["person"], turn["text"]
        clock.set(clock.t + 1.0)
        block.on_event(_action("vorstellen:room", "tap", person, {"op": "speak"}, at=clock.t))
        if text:
            block.on_event(_utterance(person, text))
        clock.set(clock.t + 1.0)
        block.on_event(_action("vorstellen:room", "tap", person, {"op": "done"}, at=clock.t))


def test_desk_payload_matches_golden(tmp_path):
    # No `persons` configured (a table the template loads but nobody has set
    # up yet): entering "1b" emits nothing -- same as `timer` with no items.
    inert, inert_emitted, _inert_clock = _new_block(tmp_path, {})
    inert.on_event(_phase("1b"))
    assert inert_emitted == []

    case = _golden("desk.input.json")
    expected = _golden("desk.expected.json")
    replies = [t["lane_reply"] for t in case["turns"] if t["text"]]
    lane = FakeLane(replies)
    config = {"persons": case["persons"], "per_person_s": case["per_person_s"]}
    block, emitted, clock = _new_block(tmp_path, config, agent=lane)
    block.on_event(_phase("1b"))
    _run_turns(block, clock, case["turns"])
    desk = _intent(emitted, "intro:desk")
    assert desk.audience == "operator"
    assert desk.payload == expected


# --- test_mic_check_ticks_match_golden -------------------------------------

def test_mic_check_ticks_match_golden(tmp_path):
    case = _golden("mic_check.input.json")
    expected = _golden("mic_check.expected.json")
    replies = [t["lane_reply"] for t in case["turns"] if t["text"]]
    lane = FakeLane(replies)
    config = {"persons": case["persons"], "per_person_s": case["per_person_s"]}
    block, emitted, clock = _new_block(tmp_path, config, agent=lane)
    block.on_event(_phase("1b"))
    _run_turns(block, clock, case["turns"])
    desk = _intent(emitted, "intro:desk")
    seen_ticks = {p: t for p, t in desk.payload["stt_tick"].items() if t in (TICK_OK, TICK_FAIL)}
    assert seen_ticks == expected["ticks"]
    # P3's call failed (ok: false) -- the previous implementation's hard rule
    # holds here too: a failed call never produces a tick, "not yet" stays.
    assert desk.payload["stt_tick"]["P3"] == "·"
    assert len(lane.submitted) == 3   # every non-empty turn fires its own job
