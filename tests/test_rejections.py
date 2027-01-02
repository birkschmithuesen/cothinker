from pathlib import Path
from typing import Any

import pytest

from tests.client import Client
from tests.conftest import StartMeeting, Steer
from tests.invented_setup import TEXT, Json, input_, setup, write_setup
from tests.meeting import Meeting
from tests.steered import received, watch


def utterance(number: int, item: str, content: Any) -> Json:
    return {
        "number": number,
        "output": "utterance",
        "item": item,
        "status": "final",
        "content": content,
    }


def own_items(client: Client, node: str) -> list[str]:
    return [
        entry["item"]
        for entry in client.entries(node)
        if entry["from"]["output"] != "received"
    ]


def rejections(meeting: Meeting) -> list[Json]:
    return [
        {field: line[field] for field in ("node", "what", "number", "reason")}
        for line in meeting.log()
        if line["type"] == "rejected"
    ]


@pytest.mark.parametrize("number", [7, 6])
def test_an_output_whose_number_does_not_go_up_is_rejected(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path, number: int
) -> None:
    speech = steer()
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech.definition)
    client = watch(start_meeting(file), "speech")
    speech.send("output", **utterance(7, "u-1", {"text": "Good morning."}))
    speech.send("output", **utterance(number, "u-2", {"text": "Too low."}))
    client.wait_for(lambda: bool(received(client, "speech")))
    assert received(client, "speech") == [
        {
            "type": "rejected",
            "what": "output",
            "number": number,
            "reason": f"the number {number} does not go up, the last one was 7",
        }
    ]
    speech.send("output", **utterance(20, "u-3", {"text": "Good evening."}))
    client.wait_for(lambda: "u-3" in client.items("speech"))
    assert own_items(client, "speech") == ["u-1", "u-3"]


@pytest.mark.parametrize(
    ("output", "content", "reason"),
    [
        ("utterance", {}, "output utterance.text is missing"),
        ("utterance", {"text": 7}, "output utterance.text must be a string"),
        (
            "utterance",
            {"text": "Hello.", "mood": "calm"},
            "output utterance.mood is not a known field",
        ),
        ("utterance", "Hello.", "output utterance must be an object"),
        ("summary", {"text": "Hello."}, "the plugin has no output summary"),
    ],
)
def test_only_the_sender_of_a_mismatching_output_is_told(
    start_meeting: StartMeeting,
    steer: Steer,
    tmp_path: Path,
    output: str,
    content: Any,
    reason: str,
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    speech.send("output", **{**utterance(1, "u-1", content), "output": output})
    client.wait_for(lambda: bool(received(client, "speech")))
    rejection = {"what": "output", "number": 1, "reason": reason}
    assert received(client, "speech") == [{"type": "rejected", **rejection}]
    assert rejections(meeting) == [{"node": "speech", **rejection}]
    speech.say("u-1", "final", text="Good morning.")
    client.wait_for(lambda: bool(received(client, "notes")))
    assert [message["content"] for message in received(client, "notes")] == [
        {"text": "Good morning."}
    ]
    assert own_items(client, "speech") == ["u-1"]


def test_only_the_sender_of_a_mismatching_state_is_told_and_the_last_good_one_stays(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer(state=TEXT)
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech.definition)
    meeting = start_meeting(file)
    client = watch(meeting, "speech")
    speech.send("state", state={"text": "right"})
    speech.send("state", state={"text": 7})
    client.wait_for(lambda: bool(received(client, "speech")))
    rejection = {
        "what": "state",
        "number": None,
        "reason": "state.text must be a string",
    }
    assert received(client, "speech") == [{"type": "rejected", **rejection}]
    assert rejections(meeting) == [{"node": "speech", **rejection}]
    assert [
        message["state"] for message in client.messages if message["type"] == "state"
    ] == [{"text": "right"}]
    assert watch(meeting, "speech").state("speech") == {"text": "right"}


def test_done_with_a_mismatching_state_moves_no_bookmark_and_can_be_repeated(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()], state=TEXT)
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    for number in (1, 2):
        speech.say(f"u-{number}", "final", text="Good morning.")
    client.wait_for(lambda: len(received(client, "notes")) == 2)
    first, second = [message["entry"] for message in received(client, "notes")]
    notes.send("done", input="utterance", entry=first, state={"text": "right"})
    notes.send("done", input="utterance", entry=second, state={"text": 7})
    client.wait_for(lambda: len(received(client, "notes")) == 3)
    rejection = {
        "what": "state",
        "number": None,
        "reason": "state.text must be a string, "
        f"so input utterance is not done with entry {second}",
    }
    assert received(client, "notes")[-1] == {"type": "rejected", **rejection}
    assert rejections(meeting) == [{"node": "notes", **rejection}]
    assert meeting.unread("notes") == 1
    assert watch(meeting, "notes").state("notes") == {"text": "right"}

    notes.send("done", input="utterance", entry=second, state={"text": "repeated"})
    client.wait_for(lambda: client.state("notes") == {"text": "repeated"})
    assert meeting.unread("notes") == 0
