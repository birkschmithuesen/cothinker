from pathlib import Path
from typing import Any

import pytest

from tests.client import Client
from tests.conftest import StartMeeting
from tests.example_meeting import EXAMPLE
from tests.invented_plugins import speech_saying
from tests.invented_setup import NOTHING, TEXT, Json, input_, plugin, setup, write_setup

QUESTION: Json = {"text": "Is it late?", "name": "Robin", "reference": "m-1"}
CALL: Json = {"call": "mark", "node": "chat", "function": "ask", "argument": QUESTION}


def receipt(client: Client, **call: Any) -> Json:
    client.send("call", **call)
    client.wait_for(lambda: client.newest("receipt", call=call["call"]) is not None)
    receipt = client.newest("receipt", call=call["call"])
    assert receipt
    return receipt


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"node": "ghost"}, "the setup has no plugin node ghost"),
        ({"function": "sing"}, "the plugin node chat has no function sing"),
        ({"node": "speech"}, "the speech layer has no function ask"),
        ({"node": "transcript"}, "the plugin node transcript has no function ask"),
        ({"argument": {"text": "Is it late?"}}, "argument.name is missing"),
        ({"argument": {**QUESTION, "text": 5}}, "argument.text must be a string"),
        ({"argument": {**QUESTION, "age": 5}}, "argument.age is not a known field"),
        ({"argument": "Is it late?"}, "argument must be an object"),
    ],
)
def test_refuses_a_call_that_the_plugin_node_does_not_offer(
    start_meeting: StartMeeting, change: Json, reason: str
) -> None:
    client = start_meeting(EXAMPLE).watch("transcript", "chat")
    client.wait_for(lambda: client.status("transcript") == "running")
    client.wait_for(lambda: client.status("chat") == "running")
    assert receipt(client, **{**CALL, **change}) == {
        "type": "receipt",
        "call": "mark",
        "delivered": False,
        "reason": reason,
    }


@pytest.mark.parametrize(
    ("command", "status"),
    [(["sh", "-c", "cat > /dev/null"], "starting"), (["true"], "failed")],
)
def test_refuses_a_call_to_a_plugin_node_that_is_not_running(
    start_meeting: StartMeeting, tmp_path: Path, command: list[str], status: str
) -> None:
    notes = plugin(
        command=command,
        inputs=[input_()],
        functions=[{"name": "clear", "argument": NOTHING}],
    )
    speech = speech_saying(type_=TEXT)
    file = write_setup(tmp_path, setup(), speech=speech, notes=notes)
    client = start_meeting(file).watch("notes")
    client.wait_for(lambda: client.status("notes") == status)
    refused = receipt(client, call="mark", node="notes", function="clear", argument={})
    assert (refused["delivered"], refused["reason"]) == (
        False,
        "the plugin node notes is not running",
    )


def test_only_the_caller_gets_the_receipt(start_meeting: StartMeeting) -> None:
    meeting = start_meeting(EXAMPLE)
    caller, other = meeting.watch("chat"), meeting.watch("chat")
    caller.wait_for(lambda: caller.status("chat") == "running")
    other.wait_for(lambda: other.newest("snapshot") is not None)
    assert receipt(caller, **CALL)["delivered"]
    other.wait_for(lambda: "q-m-1" in other.items("chat"))
    assert other.newest("receipt") is None


def test_every_call_is_in_the_meeting_log_with_its_receipt(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    client = meeting.watch("chat")
    client.wait_for(lambda: client.status("chat") == "running")
    delivered = {**CALL, "call": "mark 1"}
    refused: Json = {**CALL, "call": "mark 2", "argument": {}}
    receipt(client, **delivered)
    receipt(client, **refused)
    first, second = [record for record in meeting.log() if record["type"] == "call"]
    assert 0 < first.pop("time") <= second.pop("time")
    assert first == {**delivered, "type": "call", "delivered": True, "reason": None}
    assert second == {
        **refused,
        "type": "call",
        "delivered": False,
        "reason": "argument.name is missing",
    }
