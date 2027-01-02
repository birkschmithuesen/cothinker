from pathlib import Path

import pytest

from tests.client import Client
from tests.conftest import StartMeeting
from tests.fake_plugins import fake_answerer_in
from tests.invented_plugins import speech_saying
from tests.invented_setup import TEXT, Json, node, setup, wire, write_setup

SPOKEN_QUESTIONS = {
    "u-4": "How many chairs can the library lend us?",
    "u-12": "Who looks after the coffee during the day?",
}


def ask(client: Client, text: str, reference: str) -> Json:
    asked = {"text": text, "name": "Robin", "reference": reference}
    client.wait_for(lambda: client.status("chat") == "running")
    client.send("call", call=reference, node="chat", function="ask", argument=asked)
    return asked


@pytest.mark.parametrize("utterance", SPOKEN_QUESTIONS)
def test_writes_a_spoken_question_down_and_answers_it_2_seconds_later(
    start_meeting: StartMeeting, example: Path, utterance: str
) -> None:
    client = start_meeting(example).watch("transcript", "chat")
    client.wait_for(lambda: f"a-q-{utterance}" in client.items("chat"))
    [said] = [e for e in client.entries("transcript") if e["item"] == utterance]
    [question] = [e for e in client.entries("chat") if e["item"] == f"q-{utterance}"]
    [answer] = [e for e in client.entries("chat") if e["item"] == f"a-q-{utterance}"]
    text = SPOKEN_QUESTIONS[utterance]
    assert question["from"] == {"node": "chat", "output": "question"}
    assert question["status"] == "final"
    assert question["content"] == {"text": text, "asked": "spoken"}
    assert answer["from"] == {"node": "chat", "output": "answer"}
    assert answer["status"] == "final"
    assert answer["content"] == {
        "in_reply_to": question["id"],
        "text": f"Fixed answer to: {text}",
    }
    assert answer["time"] >= said["time"] + 2


def test_a_typed_question_gets_a_receipt_then_the_question_then_its_answer(
    start_meeting: StartMeeting, example: Path
) -> None:
    client = start_meeting(example).watch("chat")
    asked = ask(client, "Is the cellar dry", "m-1")
    client.wait_for(lambda: "a-q-m-1" in client.items("chat"))
    [question] = [e for e in client.entries("chat") if e["item"] == "q-m-1"]
    [answer] = [e for e in client.entries("chat") if e["item"] == "a-q-m-1"]
    assert question["from"] == {"node": "chat", "output": "question"}
    assert question["status"] == "final"
    assert question["content"] == {**asked, "asked": "typed"}
    assert answer["from"] == {"node": "chat", "output": "answer"}
    assert answer["status"] == "final"
    assert answer["content"] == {
        "in_reply_to": question["id"],
        "text": "Fixed answer to: Is the cellar dry",
    }
    receipt, question_arrives, answer_arrives = (
        client.messages.index(message)
        for message in (
            {"type": "receipt", "call": "m-1", "delivered": True, "reason": None},
            {"type": "output", "node": "chat", "entry": question},
            {"type": "output", "node": "chat", "entry": answer},
        )
    )
    assert receipt < question_arrives < answer_arrives


def test_answers_at_the_first_full_second_after_2_seconds(
    start_meeting: StartMeeting, example: Path
) -> None:
    meeting = start_meeting(example, speed=2)
    client = meeting.watch("chat")
    ask(client, "Is the cellar dry", "m-1")
    client.wait_for(lambda: "a-q-m-1" in client.items("chat"))
    [asked_at] = [line["time"] for line in meeting.log() if line["type"] == "call"]
    [answer] = [e for e in client.entries("chat") if e["item"] == "a-q-m-1"]
    assert 2 <= answer["time"] - asked_at < 4


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("Good morning.", "final"),
        ("Is it late? I guess so.", "final"),
        ("Is it late?", "open"),
        ("Is it late?", "cut"),
    ],
)
def test_other_speech_gives_no_output(
    start_meeting: StartMeeting, tmp_path: Path, language: str, text: str, status: str
) -> None:
    speech = speech_saying({"text": text}, type_=TEXT, status=status)
    nodes = [node("chat", plugin=str(fake_answerer_in(language)))]
    wires = [wire(to=("chat", "utterance"))]
    file = write_setup(tmp_path, setup(nodes=nodes, wires=wires), speech=speech)
    client = start_meeting(file).watch("speech", "chat")
    client.wait_for(lambda: client.items("speech") == ["u-1"])
    ask(client, "Is the cellar dry?", "m-1")
    client.wait_for(lambda: "a-q-m-1" in client.items("chat"))
    assert client.items("chat") == ["q-m-1", "a-q-m-1"]


def test_the_state_lists_the_waiting_questions(
    start_meeting: StartMeeting, example: Path
) -> None:
    meeting = start_meeting(example, speed=0.01)
    client = meeting.watch("chat")
    ask(client, "Is the cellar dry?", "m-1")
    ask(client, "Is it late?", "m-2")
    client.wait_for(
        lambda: len((client.state("chat") or {"waiting": []})["waiting"]) == 2
    )
    first, second = client.entries("chat")
    asked_at = [record["time"] for record in meeting.log() if record["type"] == "call"]
    waiting = {
        "waiting": [
            {
                "id": first["id"],
                "item": "q-m-1",
                "text": "Is the cellar dry?",
                "due": pytest.approx(asked_at[0] + 2),
            },
            {
                "id": second["id"],
                "item": "q-m-2",
                "text": "Is it late?",
                "due": pytest.approx(asked_at[1] + 2),
            },
        ]
    }
    assert client.state("chat") == waiting
    late_client = meeting.watch("chat")
    late_client.wait_for(lambda: late_client.newest("snapshot") is not None)
    assert late_client.state("chat") == waiting


def test_an_answered_question_leaves_the_state(
    start_meeting: StartMeeting, example: Path
) -> None:
    client = start_meeting(example).watch("chat")
    ask(client, "Is the cellar dry?", "m-1")
    client.wait_for(lambda: "a-q-m-1" in client.items("chat"))
    client.wait_for(lambda: client.state("chat") == {"waiting": []})


def test_answers_a_question_with_special_characters(
    start_meeting: StartMeeting, example: Path
) -> None:
    client = start_meeting(example).watch("chat")
    question = "Zoë asks:\u2028“Is it late?”\u2029☕"
    ask(client, question, "m-1")
    client.wait_for(lambda: "a-q-m-1" in client.items("chat"))
    [answer] = [e for e in client.entries("chat") if e["item"] == "a-q-m-1"]
    assert answer["content"]["text"] == f"Fixed answer to: {question}"
