from pathlib import Path

import pytest

from tests.client import Client
from tests.conftest import OpenOldPages, StartMeeting, Steer
from tests.invented_plugins import PLAYBACK, outputs_of
from tests.invented_setup import input_
from tests.old_chat import CHAT, Person, SteeredAnswers, example_with_chat, shown
from tests.old_pages import live, steered_setup, texts
from tests.steered import received, watch


def write_down_the_call(client: Client, answerer: SteeredAnswers, text: str) -> str:
    def questions() -> list[dict[str, str]]:
        return [
            message["argument"]
            for message in received(client, "chat")
            if message["type"] == "call" and message["argument"]["text"] == text
        ]

    client.wait_for(lambda: questions() != [])
    [question] = questions()
    return answerer.write_down(**question, asked="typed")


def test_a_question_whose_answer_was_cut_shows_as_failed_until_it_goes_on(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(**CHAT)
    meeting = start_meeting(example_with_chat(tmp_path, chat))
    client = watch(meeting, "chat")
    old_pages = open_old_pages(meeting.address)
    answerer = SteeredAnswers(chat)
    Person().ask(old_pages.address, "Is the cellar dry?")
    question = write_down_the_call(client, answerer, "Is the cellar dry?")
    answerer.answer(question, "Only in", status="open")
    chat.crash()
    old_pages.wait_for(
        lambda snapshot: shown(snapshot) == [("Is the cellar dry?", "failed")]
    )
    answerer.answer(question, "Only in", status="open")
    old_pages.wait_for(
        lambda snapshot: shown(snapshot) == [("Is the cellar dry?", "pending")]
    )
    answerer.answer(question, "Only in summer.")
    old_pages.wait_for(
        lambda snapshot: (
            shown(snapshot)
            == [("Is the cellar dry?", "answered"), ("Only in summer.", "answered")]
        )
    )


def test_unanswered_questions_are_unavailable_until_the_failed_chat_node_is_restarted(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(**CHAT)
    meeting = start_meeting(example_with_chat(tmp_path, chat), speed=30)
    client = watch(meeting, "chat")
    old_pages = open_old_pages(meeting.address)
    answerer = SteeredAnswers(chat)
    questions = ("Is it late?", "Is the cellar dry?", "Who has the key?")
    for text in questions:
        Person().ask(old_pages.address, text)
    late, dry, key = (write_down_the_call(client, answerer, text) for text in questions)
    answerer.answer(late, "Not yet.")
    answerer.answer(key, "I think", status="open")
    chat.crash_until_it_has_failed()
    client.wait_for(lambda: client.status("chat") == "failed")
    Person().ask(old_pages.address, "Who comes?")
    old_pages.wait_for(
        lambda snapshot: (
            shown(snapshot)
            == [
                ("Is it late?", "answered"),
                ("Is the cellar dry?", "unavailable"),
                ("Who has the key?", "unavailable"),
                ("Not yet.", "answered"),
                ("Who comes?", "unavailable"),
            ]
        )
    )

    assert meeting.command("restart", "chat").returncode == 0
    old_pages.wait_for(
        lambda snapshot: (
            shown(snapshot)
            == [
                ("Is it late?", "answered"),
                ("Is the cellar dry?", "pending"),
                ("Who has the key?", "failed"),
                ("Not yet.", "answered"),
                ("Who comes?", "failed"),
            ]
        )
    )
    client.wait_for(lambda: client.status("chat") == "running")
    Person().ask(old_pages.address, "Who comes now?")
    now = write_down_the_call(client, answerer, "Who comes now?")
    for question, text in ((dry, "Only in summer."), (now, "Forty people.")):
        answerer.answer(question, text)
    old_pages.wait_for(
        lambda snapshot: (
            shown(snapshot)
            == [
                ("Is it late?", "answered"),
                ("Is the cellar dry?", "answered"),
                ("Who has the key?", "failed"),
                ("Not yet.", "answered"),
                ("Who comes?", "failed"),
                ("Who comes now?", "answered"),
                ("Only in summer.", "answered"),
                ("Forty people.", "answered"),
            ]
        )
    )


def test_an_adapter_started_late_knows_that_the_chat_node_has_failed(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    chat = steer(**CHAT)
    meeting = start_meeting(example_with_chat(tmp_path, chat), speed=30)
    client = watch(meeting, "chat")
    typed = {"asked": "typed", "name": "Robin", "reference": "m-1"}
    SteeredAnswers(chat).write_down("Is the cellar dry?", **typed)
    chat.crash_until_it_has_failed()
    client.wait_for(lambda: client.status("chat") == "failed")
    old_pages = open_old_pages(meeting.address)
    assert shown(old_pages.snapshot()) == [("Is the cellar dry?", "unavailable")]


@pytest.mark.parametrize("failing", ["speech", "transcript"])
def test_not_working_right_now_is_the_last_line_until_the_failed_node_is_restarted(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
    failing: str,
) -> None:
    outputs = outputs_of(PLAYBACK)
    speech, transcript = (
        steer(outputs=outputs),
        steer(inputs=[input_()], outputs=outputs),
    )
    meeting = start_meeting(steered_setup(tmp_path, speech, transcript), speed=30)
    old_pages = open_old_pages(meeting.address)
    lines = [f"Lamp {number} is repaired." for number in range(1, 11)]
    for line in lines:
        transcript.say(line, "final", text=line, t_start=1.0, t_end=2.0)
    transcript.say("last", "open", text="Lamp 11", t_start=2.0, t_end=3.0)
    old_pages.wait_for(lambda snapshot: live(snapshot) == "Lamp 11")

    {"speech": speech, "transcript": transcript}[failing].crash_until_it_has_failed()
    snapshot = old_pages.wait_for(
        lambda snapshot: texts(snapshot) == [*lines[1:], "Not working right now"]
    )
    assert live(snapshot) is None
    assert snapshot["transcript_recent"][-1]["speaker"] == ""
    old_pages.kill_adapter()
    old_pages = open_old_pages(meeting.address)
    assert texts(old_pages.snapshot()) == [*lines[1:], "Not working right now"]

    assert meeting.command("restart", failing).returncode == 0
    old_pages.wait_for(lambda snapshot: texts(snapshot) == lines)
    transcript.say("last", "final", text="All repaired.", t_start=2.0, t_end=4.0)
    old_pages.wait_for(
        lambda snapshot: texts(snapshot) == [*lines[1:], "All repaired."]
    )
