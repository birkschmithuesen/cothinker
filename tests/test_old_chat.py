import json
from contextlib import closing
from pathlib import Path

import pytest

from tests.conftest import OpenOldPages, ReturnTo, StartMeeting, Steer
from tests.example_meeting import EXAMPLE
from tests.invented_setup import Json
from tests.old_chat import (
    CHAT,
    Person,
    SteeredAnswers,
    asked,
    example_with_chat,
    messages,
    questions_received,
    shown,
)
from tests.old_pages import texts
from tests.patience import PATIENCE
from tests.relay import Relay
from tests.steered import watch


def test_a_typed_question_is_pending_at_once_and_gets_its_answer_below_it(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(**CHAT)
    old_pages = open_old_pages(start_meeting(example_with_chat(tmp_path, chat)).address)
    assert messages(old_pages.snapshot()) == []
    Person().ask(old_pages.address, "Is the cellar dry?")
    snapshot = old_pages.wait_for(lambda snapshot: messages(snapshot) != [])
    [question] = messages(snapshot)
    assert shown(snapshot) == [("Is the cellar dry?", "pending")]
    assert (question["role"], question["reply_to"]) == ("participant", None)

    answerer = SteeredAnswers(chat)
    written_down = answerer.write_down(
        "Is the cellar dry?", asked="typed", name="", reference=question["id"]
    )
    answerer.answer(written_down, "Only in summer.")
    snapshot = old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 2)
    assert shown(snapshot) == [
        ("Is the cellar dry?", "answered"),
        ("Only in summer.", "answered"),
    ]
    answer = messages(snapshot)[1]
    assert (answer["role"], answer["reply_to"]) == ("agent", question["id"])


def test_a_refused_question_shows_as_failed(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(**{**CHAT, "functions": []})
    old_pages = open_old_pages(start_meeting(example_with_chat(tmp_path, chat)).address)
    Person().ask(old_pages.address, "Is the cellar dry?")
    old_pages.wait_for(
        lambda snapshot: shown(snapshot) == [("Is the cellar dry?", "failed")]
    )


def test_a_name_set_once_is_on_the_later_messages_of_that_person(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages
) -> None:
    old_pages = open_old_pages(start_meeting(EXAMPLE).address)
    robin, guest = Person(), Person()
    robin.ask(old_pages.address, "Is it late?")
    robin.set_name(old_pages.address, "  Robin *of*   the  cellar ")
    robin.ask(old_pages.address, "Is the cellar dry?")
    guest.ask(old_pages.address, "Who has the key?")
    robin.set_name(old_pages.address, "robo")
    robin.ask(old_pages.address, "Who comes?")
    snapshot = old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 8)
    names = {message["text"]: message["name"] for message in messages(snapshot)}
    assert names == {
        "Is it late?": "",
        "Is the cellar dry?": "Robin of the cellar",
        "Who has the key?": "",
        "Who comes?": "Robin of the cellar",
        "Fixed answer to: Is it late?": "",
        "Fixed answer to: Is the cellar dry?": "",
        "Fixed answer to: Who has the key?": "",
        "Fixed answer to: Who comes?": "",
    }


def test_the_answer_to_a_spoken_question_is_the_call_answer_and_not_in_the_chat(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages
) -> None:
    old_pages = open_old_pages(start_meeting(EXAMPLE).address)
    Person().ask(old_pages.address, "Is the cellar dry?")
    answer = "Fixed answer to: Who looks after the coffee during the day?"
    snapshot = old_pages.wait_for(
        lambda snapshot: (
            snapshot["call_answer"] == answer and len(messages(snapshot)) == 2
        )
    )
    assert shown(snapshot) == [
        ("Is the cellar dry?", "answered"),
        ("Fixed answer to: Is the cellar dry?", "answered"),
    ]


def test_the_chat_keeps_50_messages(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(**CHAT)
    old_pages = open_old_pages(start_meeting(example_with_chat(tmp_path, chat)).address)
    for number in range(1, 53):
        Person().ask(old_pages.address, f"Question {number}?")
    last = ("Question 52?", "pending")
    snapshot = old_pages.wait_for(lambda snapshot: last in shown(snapshot))
    assert shown(snapshot) == [
        (f"Question {number}?", "pending") for number in range(3, 53)
    ]


def without_time(snapshot: Json) -> list[Json]:
    return [{**message, "at": None} for message in messages(snapshot)]


def test_the_chat_and_the_names_are_back_after_the_adapter_restarts(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages
) -> None:
    meeting = start_meeting(EXAMPLE)
    old_pages = open_old_pages(meeting.address)
    robin = Person()
    robin.set_name(old_pages.address, "Robin")
    robin.ask(old_pages.address, "Is it late?")
    old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 2)
    robin.ask(old_pages.address, "Is the cellar dry?")
    before = old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 4)
    old_pages.kill_adapter()

    old_pages = open_old_pages(meeting.address)
    assert without_time(old_pages.snapshot()) == without_time(before)
    robin.ask(old_pages.address, "Who comes?")
    after = old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 6)
    assert without_time(after)[:4] == without_time(before)
    assert messages(after)[4]["name"] == "Robin"
    assert asked(meeting) == ["Is it late?", "Is the cellar dry?", "Who comes?"]


def test_the_chat_is_back_when_many_questions_were_spoken_since(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(**CHAT)
    meeting = start_meeting(example_with_chat(tmp_path, chat))
    answerer = SteeredAnswers(chat)
    typed = {"asked": "typed", "name": "Robin", "reference": "m-1"}
    answerer.answer(answerer.write_down("Is it late?", **typed), "Not yet.")
    for number in range(1, 121):
        spoken = answerer.write_down(f"Question {number}?", asked="spoken")
        answerer.answer(spoken, f"Answer {number}.")
    client = meeting.watch("chat")
    client.wait_for(
        lambda: any(
            entry["content"].get("text") == "Answer 120."
            for entry in client.entries("chat")
        )
    )
    snapshot = open_old_pages(meeting.address).snapshot()
    assert shown(snapshot) == [("Is it late?", "answered"), ("Not yet.", "answered")]
    assert snapshot["call_answer"] == "Answer 120."


@pytest.mark.parametrize("restarts", [False, True])
def test_a_question_typed_without_a_connection_is_asked_once_when_it_is_back(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages, restarts: bool
) -> None:
    meeting = start_meeting(EXAMPLE)
    with closing(Relay(meeting.address)) as relay:
        old_pages = open_old_pages(relay.address)
        relay.cut()
        Person().ask(old_pages.address, "Is it late?")
        Person().ask(old_pages.address, "Is the cellar dry?")
        pending = [("Is it late?", "pending"), ("Is the cellar dry?", "pending")]
        old_pages.wait_for(lambda snapshot: shown(snapshot) == pending)
        if restarts:
            old_pages.kill_adapter()
        relay.restore(meeting.address)
        if restarts:
            old_pages = open_old_pages(relay.address)
        old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 4)
    assert asked(meeting) == ["Is it late?", "Is the cellar dry?"]


def test_a_question_typed_while_the_kernel_is_gone_waits_for_the_chat_plugin(
    start_meeting: StartMeeting,
    return_to: ReturnTo,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(ready="when told", **CHAT)
    meeting = start_meeting(example_with_chat(tmp_path, chat), speed=30)
    chat.get_ready()
    pending = [("Is it late?", "pending")]
    with closing(Relay(meeting.address)) as relay:
        old_pages = open_old_pages(relay.address)
        meeting.kill_kernel()
        relay.cut()
        chat.expect_a_new_start()
        Person().ask(old_pages.address, "Is it late?")
        before = old_pages.wait_for(lambda snapshot: shown(snapshot) == pending)
        meeting = return_to(meeting)
        relay.restore(meeting.address)
        after = old_pages.wait_for(lambda snapshot: texts(snapshot) != texts(before))
        assert shown(after) == pending
        chat.get_ready()
        client = watch(meeting, "chat")
        client.wait_for(lambda: questions_received(client) == ["Is it late?"])
        assert shown(old_pages.snapshot()) == pending


def test_a_question_typed_between_two_restarts_of_the_chat_plugin_waits_for_it(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(**CHAT)
    meeting = start_meeting(example_with_chat(tmp_path, chat), speed=5)
    client = watch(meeting, "chat")
    old_pages = open_old_pages(meeting.address)
    assert shown(old_pages.snapshot()) == []
    for _ in range(2):
        client.wait_for(lambda: client.status("chat") == "running")
        chat.crash()
        client.wait_for(lambda: client.status("chat") == "starting")
    Person().ask(old_pages.address, "Is it late?")
    pending = [("Is it late?", "pending")]
    old_pages.wait_for(lambda snapshot: shown(snapshot) == pending)
    client.wait_for(lambda: questions_received(client) == ["Is it late?"])
    assert shown(old_pages.snapshot()) == pending


def test_a_question_lost_on_its_way_to_the_kernel_fails_and_is_not_asked_again(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages
) -> None:
    meeting = start_meeting(EXAMPLE)
    robin = Person()
    with closing(Relay(meeting.address)) as relay:
        old_pages = open_old_pages(relay.address)
        relay.lose_messages_from("client")
        robin.ask(old_pages.address, "Is it late?")
        assert relay.something_is_lost.wait(PATIENCE)
        relay.cut()
        relay.restore(meeting.address)
        old_pages.wait_for(
            lambda snapshot: shown(snapshot) == [("Is it late?", "failed")]
        )
        robin.ask(old_pages.address, "Is it late now?")
        old_pages.wait_for(
            lambda snapshot: (
                shown(snapshot)
                == [
                    ("Is it late?", "failed"),
                    ("Is it late now?", "answered"),
                    ("Fixed answer to: Is it late now?", "answered"),
                ]
            )
        )
    assert asked(meeting) == ["Is it late now?"]


@pytest.mark.parametrize("restarts", [False, True])
def test_a_question_with_a_lost_receipt_gets_its_answer_and_is_not_asked_again(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages, restarts: bool
) -> None:
    meeting = start_meeting(EXAMPLE)
    client = meeting.watch("chat")
    with closing(Relay(meeting.address)) as relay:
        old_pages = open_old_pages(relay.address)
        relay.lose_messages_from("kernel")
        Person().ask(old_pages.address, "Is it late?")
        client.wait_for(
            lambda: any(
                entry["content"].get("name") == "" for entry in client.entries("chat")
            )
        )
        relay.cut()
        if restarts:
            old_pages.kill_adapter()
        relay.restore(meeting.address)
        if restarts:
            old_pages = open_old_pages(relay.address)
        old_pages.wait_for(
            lambda snapshot: (
                shown(snapshot)
                == [
                    ("Is it late?", "answered"),
                    ("Fixed answer to: Is it late?", "answered"),
                ]
            )
        )
    assert asked(meeting) == ["Is it late?"]


def test_a_question_is_asked_once_when_the_adapter_dies_as_it_saves_how_far_it_is(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages, tmp_path: Path
) -> None:
    meeting = start_meeting(EXAMPLE)
    old_pages = open_old_pages(meeting.address)
    can_not_be_replaced = (
        tmp_path / "old-pages" / "sessions" / meeting.id / "asked-up-to"
    )
    can_not_be_replaced.mkdir()
    Person().ask(old_pages.address, "Is it late?")
    assert "IsADirectoryError" in old_pages.wait_until_all_processes_are_gone()
    can_not_be_replaced.rmdir()
    old_pages = open_old_pages(meeting.address)
    old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 2)
    assert asked(meeting) == ["Is it late?"]


def test_taps_for_the_queue_listening_and_screens_are_logged_as_ignored(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages
) -> None:
    old_pages = open_old_pages(start_meeting(EXAMPLE).address)
    screen: Json = {
        "op": "register",
        "name": "wall",
        "width": 1920,
        "height": 1080,
        "orientation": "landscape",
    }
    for intent, payload in (
        ("queue:room", {"op": "request"}),
        ("listen:room", {"op": "toggle"}),
        ("screens:register", screen),
    ):
        Person().act(
            old_pages.address,
            kind="tap",
            intent_id=intent,
            target="wall",
            payload=payload,
        )
    Person().ask(old_pages.address, "Is it late?")
    old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 2)
    assert old_pages.kill_adapter().splitlines()[1:] == [
        "Ignored: tap on queue:room",
        "Ignored: tap on listen:room",
        "Ignored: tap on screens:register",
    ]


def test_a_half_written_line_waits_for_its_end_and_a_broken_line_is_skipped(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages, tmp_path: Path
) -> None:
    meeting = start_meeting(EXAMPLE)
    old_pages = open_old_pages(meeting.address)
    Person().ask(old_pages.address, "Is it late?")
    old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 2)
    old_pages.kill_adapter()

    spool = tmp_path / "old-pages" / "spool" / meeting.id / "actions.jsonl"
    line = spool.read_text()
    second = same_line_by_another_person(line, "a" * 16, "Is the cellar dry?")
    third = same_line_by_another_person(line, "b" * 16, "Who comes to the café?")
    append(spool, line[:40] + "\n" + second + third[:-20])
    old_pages = open_old_pages(meeting.address)
    old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 4)
    append(spool, third[-20:])
    old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 6)
    assert asked(meeting) == [
        "Is it late?",
        "Is the cellar dry?",
        "Who comes to the café?",
    ]
    reports = old_pages.kill_adapter().splitlines()[1:]
    assert reports == [f"Skipped a broken action before byte {len(line) + 41}"]


def same_line_by_another_person(line: str, person: str, text: str) -> str:
    action = {**json.loads(line), "person": person, "payload": {"text": text}}
    return json.dumps(action, ensure_ascii=False) + "\n"


def append(file: Path, text: str) -> None:
    with file.open("a", encoding="utf-8") as opened:
        opened.write(text)
