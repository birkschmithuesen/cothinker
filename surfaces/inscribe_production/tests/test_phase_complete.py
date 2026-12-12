# CoThinker — InScribe production surface: the phase-complete message and its shortcuts
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The chat history of the group page as the original build shows it: the
phase-complete message with its two shortcut buttons, the hint shown once
before the first shortcut, and what each button does (issue #397).

One level-1 test per state the chat declares (ADR 0035, `[chat]` of
`states.toml`): `CHAT_STATE_TESTS` names the test of each state, and
`test_every_declared_chat_state_has_a_test` keeps both in step.

python3 -m pytest -q surfaces/inscribe_production/tests/test_phase_complete.py
"""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import fixture, page, phase_complete, progress

REPO = Path(__file__).resolve().parents[3]
TOKEN = "tok-a"
HINT_EN = "Buttons are shortcuts – you can always just write or speak instead."
CHAT_STATE_TESTS: dict[str, str] = {}


def covers(state: str):
    def mark(fn):
        CHAT_STATE_TESTS[state] = fn.__name__
        return fn
    return mark


class Rig:
    def __init__(self, host, group, client):
        self.host, self.group, self.client = host, group, client
        self.data = fixture.load()["group-a"]

    def state(self) -> dict:
        return self.client.get(f"/g/{TOKEN}/chat/state").json()

    def messages(self) -> list[dict]:
        return self.state()["nachrichten"]

    def goto(self, phase: str) -> None:
        assert self.client.post(f"/g/{TOKEN}/chat/phase",
                                json={"confirmed": True, "phase": phase}).status_code == 200

    def seed(self, phase: str) -> None:
        fixture.seed(self.group, phase, self.data)

    def press(self, message_id: int, data: str):
        return self.client.post(f"/g/{TOKEN}/chat/button",
                                json={"message_id": message_id, "data": data})

    @property
    def phase(self) -> str:
        return self.group.runtime.phases.current().id


def _rig(make_host, language="en") -> Rig:
    host = make_host(load=fixture.fixture_loader(), llm_for=lambda package: fixture.FixtureLlm())
    group = host.start_group("group-a", TOKEN, language=language)
    return Rig(host, group, TestClient(app_module.create_app(host)))


@pytest.fixture
def rig(make_host):
    return _rig(make_host)


def _offers(messages):
    return [m for m in messages if any(d.startswith("phase:") for _, d in m["knoepfe"])]


def _offer(messages):
    return _offers(messages)[0]


# -- the declared states ---------------------------------------------------------

def test_every_declared_chat_state_has_a_test():
    declared = tomllib.loads((REPO / "surfaces/inscribe_production/states.toml")
                             .read_text(encoding="utf-8"))["chat"]["states"]
    assert sorted(declared) == sorted(CHAT_STATE_TESTS)
    assert all(name in globals() for name in CHAT_STATE_TESTS.values())


@covers("empty")
def test_an_empty_chat_says_nothing_is_there_yet():
    chat = page.ChatView(title="g", messages=[], last=0, change=0, phase_number=1)
    html = page.chat_body(chat, page.page_text("en")["chat"], group_link=False)
    assert '<p class="leer">Nothing here yet.' in html
    assert 'class="blase' not in html


@covers("conversation")
def test_the_conversation_shows_the_groups_and_the_bots_bubbles(rig):
    rig.state()
    rig.client.post(f"/g/{TOKEN}/chat/send", json={"text": "we waited at the quay"})
    messages = rig.messages()
    assert [m["von"] for m in messages] == ["bot", "gruppe"]
    chat = page.ChatView(title="g", messages=messages, last=2, change=0, phase_number=1)
    html = page.chat_body(chat, page.page_text("en")["chat"], group_link=False)
    assert 'class="blase gruppe text"' in html and "we waited at the quay" in html
    assert 'class="blase bot text"' in html and "Phase 1 of 7" in html


@covers("phase-complete")
def test_a_phase_with_its_terms_gets_the_summary_and_both_shortcuts(rig):
    rig.state()
    rig.seed("terms")
    messages = rig.messages()
    assert [m["von"] for m in messages] == ["bot", "bot", "bot"]
    hint, offer = messages[1], messages[2]
    assert (hint["text"], hint["typ"], hint["knoepfe"]) == (HINT_EN, "system", [])
    assert offer["text"] == ("✅ Phase 1 · Terms complete\n"
                             "Terms: harbour · night shift · waiting · handover\n\n"
                             "Continue to phase 2 · Questions?")
    assert offer["knoepfe"] == [["Continue to phase 2 · Questions", "phase:2"],
                                ["Change something first", "stay:2"]]
    chat = page.ChatView(title="g", messages=messages, last=3, change=0, phase_number=1)
    html = page.chat_body(chat, page.page_text("en")["chat"], group_link=False)
    assert '<div class="leiste-label">Shortcut:</div>' in html
    assert html.count('<button type="button" data-message="3"') == 2


@covers("after-continue")
def test_continue_moves_to_the_next_phase_and_greets_it(rig):
    rig.state()
    rig.seed("terms")
    offer = _offer(rig.messages())
    assert rig.press(offer["id"], "phase:2").status_code == 202
    assert rig.phase == "questions"
    messages = rig.messages()
    used = next(m for m in messages if m["id"] == offer["id"])
    assert used["knoepfe"] == []
    tail = [m["text"] for m in messages if m["id"] > offer["id"]]
    assert tail[0] == "We're now at 2 · Questions. If that's not right, tell me."
    assert tail[1].startswith("**Phase 2 of 7 · Questions**")
    # a second press finds no button any more
    assert rig.press(offer["id"], "phase:2").status_code == 400
    assert rig.phase == "questions"


@covers("after-change-something-first")
def test_change_something_first_keeps_the_phase_and_answers(rig):
    rig.state()
    rig.seed("terms")
    offer = _offer(rig.messages())
    assert rig.press(offer["id"], "stay:2").status_code == 202
    assert rig.phase == "terms"
    messages = rig.messages()
    assert next(m for m in messages if m["id"] == offer["id"])["knoepfe"] == []
    assert messages[-1]["text"] == "Good, we'll stay here."
    before = len(messages)
    assert len(rig.messages()) == before          # silent from now on
    assert rig.press(offer["id"], "stay:2").status_code == 400


FINAL_ASK_EN = "Is this final? If anything is wrong or missing, just tell me now and I'll change it."
ALL_CORRECT_EN = "All correct – start interview selection"


def _frame_offer(rig):
    rig.goto("frame")
    rig.state()
    rig.seed("frame")
    return _offer(rig.messages())


@covers("final-check")
def test_frame_continue_asks_first_and_does_not_move(rig):
    offer = _frame_offer(rig)
    assert offer["knoepfe"][0][1] == "phase:5"
    assert rig.press(offer["id"], "phase:5").status_code == 202
    assert rig.phase == "frame"
    messages = rig.messages()
    assert next(m for m in messages if m["id"] == offer["id"])["knoepfe"] == []
    ask = messages[-1]
    assert ask["text"] == FINAL_ASK_EN
    assert ask["knoepfe"] == [[ALL_CORRECT_EN, "confirm:5"], ["Change something", "revise:5"]]
    assert not any(m["text"].startswith("We're now at") for m in messages)


@covers("final-check-all-correct")
def test_all_correct_moves_to_interview_selection_and_greets_it(rig):
    offer = _frame_offer(rig)
    rig.press(offer["id"], "phase:5")
    ask = rig.messages()[-1]
    assert rig.press(ask["id"], "confirm:5").status_code == 202
    assert rig.phase == "selection"
    messages = rig.messages()
    assert next(m for m in messages if m["id"] == ask["id"])["knoepfe"] == []
    tail = [m["text"] for m in messages if m["id"] > ask["id"]]
    assert tail[0] == "We're now at 5 · Interview Selection. If that's not right, tell me."
    assert rig.press(ask["id"], "confirm:5").status_code == 400


@covers("final-check-change-something")
def test_change_something_keeps_the_frame_phase_and_asks_what_to_change(rig):
    offer = _frame_offer(rig)
    rig.press(offer["id"], "phase:5")
    ask = rig.messages()[-1]
    assert rig.press(ask["id"], "revise:5").status_code == 202
    assert rig.phase == "frame"
    messages = rig.messages()
    assert next(m for m in messages if m["id"] == ask["id"])["knoepfe"] == []
    assert messages[-1]["text"] == "What should I change? Just tell me."
    assert messages[-1]["knoepfe"] == []
    assert rig.press(ask["id"], "revise:5").status_code == 400
    assert rig.press(ask["id"], "confirm:5").status_code == 400
    assert rig.phase == "frame"


def test_the_frame_check_returns_after_a_change_and_asks_again(rig):
    offer = _frame_offer(rig)
    rig.press(offer["id"], "phase:5")
    rig.press(rig.messages()[-1]["id"], "revise:5")
    rig.data = {**rig.data, "piece": {**rig.data["piece"],
                "frame": {**rig.data["piece"]["frame"], "place": "a quay, east side"}}}
    rig.seed("frame")
    again = _offers(rig.messages())
    assert len(again) == 1 and "a quay, east side" in again[0]["text"]
    rig.press(again[0]["id"], "phase:5")
    assert rig.messages()[-1]["text"] == FINAL_ASK_EN
    assert rig.phase == "frame"


def test_a_stale_confirm_for_a_phase_already_reached_is_refused(rig):
    from surfaces.inscribe_production.extensions import ExtensionSet
    from surfaces.inscribe_production.group_view import GroupView
    rig.goto("frame")
    view = GroupView(rig.group.runtime, ExtensionSet())
    view.sync()
    rig.seed("frame")
    view.sync()
    offer = next(m for m in view.messages if m.get("shortcut"))
    assert view.take_shortcut(offer["id"], "phase:5") == ("phase", 5)
    view.ask_final(5)
    ask = view.messages[-1]
    rig.goto("selection")                 # a phase-bar tap; the view has not synced
    assert ask["knoepfe"]
    assert view.take_shortcut(ask["id"], "confirm:5") is None
    assert rig.phase == "selection"


def test_the_german_final_check_uses_the_german_words(make_host):
    rig = _rig(make_host, language="de")
    offer = _frame_offer(rig)
    rig.press(offer["id"], "phase:5")
    ask = rig.messages()[-1]
    assert ask["text"].startswith("Ist das endgültig?")
    assert [d for _, d in ask["knoepfe"]] == ["confirm:5", "revise:5"]


@covers("renewed-after-a-change")
def test_the_offer_returns_once_after_the_group_changed_something(rig):
    rig.state()
    rig.seed("terms")
    offer = _offer(rig.messages())
    rig.press(offer["id"], "stay:2")
    rig.data = {**rig.data, "terms": [*rig.data["terms"], "tide"]}
    rig.seed("terms")
    again = _offers(rig.messages())
    assert len(again) == 1 and "tide" in again[0]["text"]
    rig.seed("terms")
    assert len(_offers(rig.messages())) == 1   # once per change


@covers("interview-guide")
def test_the_interview_guide_bubble_follows_the_intro_of_phase_three(rig):
    rig.seed("questions")
    rig.goto("interviews")
    texts = [m["text"] for m in rig.messages()]
    guide = next(i for i, t in enumerate(texts) if "We say who we are" in t)
    assert texts[guide - 1].startswith("**Phase 3 of 7 · Interviews**")


# -- variants: which phase is complete, which language ---------------------------------

OFFERS = [
    ("questions", "2 · Questions", "3 · Interviews",
     ["Questions: What does a normal night look like? · Who do you hand over to? · "
      "What do you wait for?", "Opening: We say who we are and what the interview is for.",
      "Closing: We thank them and ask whether we may quote them."]),
    ("interviews", "3 · Interviews", "4 · Frame",
     ["Interviews: Interview 1 · Interview 2", "Analyses: 2 analysed"]),
    ("frame", "4 · Frame", "5 · Interview Selection",
     ["Setting: a quay · before dawn", "Characters: Ada · Ben",
      "Scene sequence: 1 · Arrival · 2 · The late boat · 3 · Handover"]),
]


@pytest.mark.parametrize("phase,done,following,lines", OFFERS)
def test_every_phase_with_a_next_stage_offers_it(rig, phase, done, following, lines):
    rig.goto(phase)
    rig.state()
    rig.seed(phase)
    offer = _offer(rig.messages())
    assert offer["text"].split("\n\n")[0].splitlines()[0] == f"✅ Phase {done} complete"
    for line in lines:
        assert line in offer["text"]
    assert offer["text"].endswith(f"Continue to phase {following}?")
    assert [d for _, d in offer["knoepfe"]] == [f"phase:{int(following[0])}",
                                                  f"stay:{int(following[0])}"]


@pytest.mark.parametrize("phase", ["selection", "cards", "script"])
def test_the_last_three_phases_offer_nothing(rig, phase):
    rig.goto(phase)
    rig.state()
    rig.seed(phase)
    assert _offers(rig.messages()) == []


def test_material_that_was_there_before_the_phase_began_is_no_offer(rig):
    rig.seed("terms")
    assert _offers(rig.messages()) == []


def test_an_interview_still_recording_is_no_offer(rig):
    rig.goto("interviews")
    rig.state()
    rig.data = {**rig.data, "recording": True}
    rig.seed("interviews")
    assert _offers(rig.messages()) == []


def test_the_hint_is_shown_once_before_the_first_shortcut_only(rig):
    rig.state()
    rig.seed("terms")
    rig.goto("questions")
    rig.seed("questions")
    shown = [m["text"] for m in rig.messages()]
    assert shown.count(HINT_EN) == 1
    assert len([m for m in rig.messages() if m["text"].startswith("✅")]) == 2
    assert len(_offers(rig.messages())) == 1      # the first one was retired by the phase change


def test_the_german_page_uses_the_german_words(make_host):
    rig = _rig(make_host, language="de")
    rig.state()
    rig.seed("terms")
    offer = _offer(rig.messages())
    assert offer["text"].startswith("✅ Phase 1 · Begriffe abgeschlossen\nBegriffe: harbour")
    assert offer["text"].endswith("Weiter zu Phase 2 · Fragen?")
    assert [l for l, _ in offer["knoepfe"]] == ["Weiter zu Phase 2 · Fragen", "Noch etwas ändern"]
    assert rig.messages()[1]["text"].startswith("Knöpfe sind Abkürzungen")


def test_continue_from_the_interview_phase_closes_an_open_interview(rig):
    rig.goto("interviews")
    rig.state()
    rig.seed("interviews")
    offer = _offer(rig.messages())          # the offer stands before the next interview begins
    rig.client.post(f"/g/{TOKEN}/chat/interview", json={"an": True})
    assert progress.is_recording(rig.group.runtime.intents.current()) is True
    assert rig.press(offer["id"], "phase:4").status_code == 202
    assert rig.phase == "frame"
    assert progress.is_recording(rig.group.runtime.intents.current()) is False


def test_with_terms_and_guide_in_phase_one_the_nearest_stage_is_offered_first(rig):
    rig.state()
    rig.seed("terms")
    # the interview guide exists as well: stages 2 and 3 are both ready
    guide_file = progress.guide_path(rig.group.runtime.cfg.session_dir, "en")
    guide_file.parent.mkdir(parents=True, exist_ok=True)
    guide_file.write_text(fixture.guide_markdown(rig.data["questions"], rig.data.get("guide_opening", ""),
                                                 rig.data.get("guide_closing", "")), encoding="utf-8")
    offer = _offer(rig.messages())
    assert offer["text"].endswith("Continue to phase 2 · Questions?")
    assert [d for _, d in offer["knoepfe"]] == ["phase:2", "stay:2"]
    assert rig.press(offer["id"], "phase:2").status_code == 202
    rig.seed("questions")
    later = _offers(rig.messages())
    assert len(later) == 1 and later[0]["text"].endswith("Continue to phase 3 · Interviews?")


def test_a_value_longer_than_the_limit_is_cut_at_a_word_with_an_ellipsis():
    value = " ".join(["harbour"] * 40)                 # 319 characters
    cut = phase_complete.shorten(value)
    assert cut == " ".join(["harbour"] * 14) + "…"
    assert len(cut) <= phase_complete.TRUNCATE
    assert phase_complete.shorten("a short one") == "a short one"


def test_a_frame_with_only_a_setting_is_no_offer(rig):
    rig.goto("frame")
    rig.state()
    rig.data = {**rig.data, "piece": {**rig.data["piece"], "cast": [], "scenes": []}}
    rig.seed("frame")
    assert "a quay" in progress.piece_of(rig.group.runtime.intents.current())["frame"]["place"]
    assert _offers(rig.messages()) == []


def test_a_phase_bar_tap_retires_the_open_offers_buttons(rig):
    rig.state()
    rig.seed("terms")
    offer = _offer(rig.messages())
    rig.goto("interviews")
    used = next(m for m in rig.messages() if m["id"] == offer["id"])
    assert used["knoepfe"] == []
    assert rig.press(offer["id"], "phase:2").status_code == 400
    assert rig.phase == "interviews"


def test_a_stale_continue_that_would_move_back_is_refused(rig):
    from surfaces.inscribe_production.extensions import ExtensionSet
    from surfaces.inscribe_production.group_view import GroupView
    rig.goto("terms")
    view = GroupView(rig.group.runtime, ExtensionSet())
    view.sync()
    rig.seed("terms")
    view.sync()
    offer = next(m for m in view.messages if m.get("shortcut"))
    rig.goto("interviews")            # the view has not synced since: the button is still there
    assert offer["knoepfe"]
    assert view.take_shortcut(offer["id"], "phase:2") is None
    assert rig.phase == "interviews"


def test_a_continue_to_the_phase_the_group_is_already_in_is_refused(rig):
    from surfaces.inscribe_production.extensions import ExtensionSet
    from surfaces.inscribe_production.group_view import GroupView
    rig.goto("terms")
    view = GroupView(rig.group.runtime, ExtensionSet())
    view.sync()
    rig.seed("terms")
    view.sync()
    offer = next(m for m in view.messages if m.get("shortcut"))
    rig.goto("questions")             # phase 2, the very stage the button names; view not synced
    assert offer["knoepfe"]
    assert view.take_shortcut(offer["id"], "phase:2") is None
    assert rig.phase == "questions"


def test_the_buttons_of_an_ordinary_choice_bubble_stay_after_a_phase_change(rig):
    from surfaces.inscribe_production.extensions import ExtensionSet
    from surfaces.inscribe_production.group_view import GroupView
    view = GroupView(rig.group.runtime, ExtensionSet())
    view.sync()
    choice = view._append("bot", "Pick one", [("Yes", "yes"), ("No", "no")])
    assert choice["shortcut"] is None
    rig.goto("questions")
    view.sync()
    assert choice["knoepfe"] == [("Yes", "yes"), ("No", "no")]


def test_characters_and_scenes_without_a_setting_are_no_offer(rig):
    rig.goto("frame")
    rig.state()
    rig.data = {**rig.data, "piece": {**rig.data["piece"], "frame": {}}}
    rig.seed("frame")
    fields = progress.piece_fields(rig.group.runtime.intents.current())
    assert fields["characters"] and fields["scenes"] and not fields["setting"]
    assert _offers(rig.messages()) == []


def test_a_button_of_another_bubble_cannot_be_forged(rig):
    rig.state()
    rig.seed("terms")
    offer = _offer(rig.messages())
    assert rig.press(offer["id"], "phase:6").status_code == 400
    assert rig.phase == "terms"
