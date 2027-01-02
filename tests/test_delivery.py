from itertools import pairwise
from pathlib import Path

from tests.client import Client
from tests.conftest import StartMeeting, Steer
from tests.example_meeting import EXAMPLE, LINES, TEXT_FILE
from tests.invented_plugins import (
    PLAYBACK,
    REPEATER,
    playback_of_sentences,
    program,
    reader,
    repeater_of,
    speech_saying,
)
from tests.invented_setup import (
    TEXT,
    fields,
    input_,
    node,
    output,
    plugin,
    setup,
    wire,
    write_setup,
)
from tests.steered import received, watch

STRING = {"type": "string"}
NUMBER = {"type": "number"}


def test_removes_the_fields_that_the_input_did_not_ask_for(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    speech = speech_saying(
        {
            "text": "Good morning.",
            "loudness": 0.4,
            "place": {"room": "Library", "floor": 2},
            "words": [{"text": "Good", "sure": 1}, {"text": "morning", "sure": 0.5}],
        },
        type_=fields(
            {
                "text": STRING,
                "loudness": NUMBER,
                "place": fields({"room": STRING, "floor": NUMBER}),
                "words": {
                    "type": "array",
                    "items": fields({"text": STRING, "sure": NUMBER}),
                },
            }
        ),
    )
    notes = repeater_of(
        fields(
            {
                "text": STRING,
                "place": fields({"room": STRING}),
                "words": {"type": "array", "items": fields({"text": STRING})},
            }
        )
    )
    file = write_setup(tmp_path, setup(), speech=speech, notes=notes)
    client = start_meeting(file).watch("notes")
    client.wait_for(lambda: len(client.entries("notes")) == 1)
    assert client.entries("notes")[0]["content"] == {
        "text": "Good morning.",
        "place": {"room": "Library"},
        "words": [{"text": "Good"}, {"text": "morning"}],
    }


def number_received(client: Client, at_least: int) -> int:
    client.wait_for(lambda: "u-250" in client.items("speech"))
    last_utterance = client.entries("speech")[-1]["time"]

    def count() -> int:
        state = client.state("notes")
        return state["received"] if state and state["time"] > last_utterance else 0

    client.wait_for(lambda: count() >= at_least)
    return count()


def test_a_plugin_gets_at_most_100_unfinished_entries(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    speech = playback_of_sentences(tmp_path, 250)
    file = write_setup(tmp_path, setup(speech=speech), notes=reader())
    meeting = start_meeting(file, speed=60)
    client = meeting.watch("speech", "notes")
    assert number_received(client, at_least=100) == 100
    assert meeting.unread("notes") == 250


def test_done_covers_every_entry_up_to_it_and_makes_room_for_more(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    speech = playback_of_sentences(tmp_path, 250)
    notes = reader(done_after=100, done_up_to=60)
    file = write_setup(tmp_path, setup(speech=speech), notes=notes)
    meeting = start_meeting(file, speed=60)
    client = meeting.watch("speech", "notes")
    assert number_received(client, at_least=101) == 160
    assert meeting.unread("notes") == 190


def test_each_input_has_its_own_bookmark_and_its_own_100_unfinished_entries(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_(), input_(name="again")])
    file = write_setup(
        tmp_path,
        setup(wires=[wire(), wire(to=("notes", "again"))]),
        speech=speech.definition,
        notes=notes.definition,
    )
    meeting = start_meeting(file)
    client = watch(meeting, "notes")

    def entries(name: str) -> list[int]:
        return [
            message["entry"]
            for message in received(client, "notes")
            if message["input"] == name
        ]

    for number in range(1, 151):
        speech.say(f"u-{number}", "final", text="Good morning.")
    client.wait_for(lambda: len(entries("utterance")) == len(entries("again")) == 100)
    assert meeting.unread("notes") == 300
    notes.send("done", input="utterance", entry=entries("utterance")[59])
    client.wait_for(lambda: len(entries("utterance")) == 150)
    assert len(entries("again")) == 100
    assert meeting.unread("notes") == 90 + 150


def test_done_saves_the_bookmark_and_the_state_together(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    client = meeting.watch("speech", "transcript")
    everything = {"passed_on": len(LINES)}
    while client.state("transcript") != everything:
        client.receive()
        if client.state("transcript"):
            saved = meeting.saved("transcript")
            bookmark = saved["bookmarks"]["utterance"]
            done = [entry for entry in meeting.log() if entry["entry"] <= bookmark]
            said = [entry for entry in done if entry["from"]["node"] == "speech"]
            assert saved["state"] == {"passed_on": len(said)}


def test_done_with_an_entry_the_plugin_does_not_have_changes_nothing(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    speech = playback_of_sentences(tmp_path, 1)
    notes = plugin(command=program("wrong_done"), inputs=[input_()], state=TEXT)
    file = write_setup(tmp_path, setup(speech=speech), notes=notes)
    meeting = start_meeting(file)
    client = meeting.watch("notes")
    client.wait_for(lambda: client.state("notes") is not None)
    assert client.state("notes") == {"text": "right"}
    assert meeting.unread("notes") == 0


def test_the_time_reaches_only_plugins_that_need_it(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    speech = {
        "plugin": str(PLAYBACK),
        "configuration": {"file": str(TEXT_FILE)},
    }
    nodes = [node(), node("timeless", plugin="timeless")]
    wires = [wire(), wire(to=("timeless", "utterance"))]
    count = len(LINES)
    file = write_setup(
        tmp_path,
        setup(speech=speech, nodes=nodes, wires=wires),
        notes=reader(done_after=count, done_up_to=count),
        timeless=reader(done_after=count, done_up_to=count, needs_time=False),
    )
    meeting = start_meeting(file, speed=300)
    client = meeting.watch("notes", "timeless")
    client.wait_for((meeting.folder / "nodes" / "timeless.json").exists)
    client.wait_for(lambda: client.state("notes") is not None)
    assert client.state("timeless") is None


def test_the_time_comes_once_per_meeting_second(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    file = write_setup(
        tmp_path, setup(), speech=speech_saying(type_=TEXT), notes=reader()
    )
    client = start_meeting(file, speed=10).watch("notes")

    def seconds() -> list[int]:
        return [
            int(message["state"]["time"])
            for message in client.messages
            if message["type"] == "state"
        ]

    client.wait_for(lambda: len(seconds()) == 13)
    steps = [later - earlier for earlier, later in pairwise(seconds())]
    assert min(steps) == 1
    assert steps.count(1) >= 9, "a few late ones may be skipped"


def test_a_slow_plugin_falls_behind_alone(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    more_than_a_pipe_holds = playback_of_sentences(tmp_path, 250, words=200)
    slow = plugin(
        command=program("slow_repeater"), inputs=[input_()], outputs=[output()]
    )
    nodes = [node(), node("transcript", plugin=str(REPEATER))]
    wires = [wire(), wire(to=("transcript", "utterance"))]
    file = write_setup(
        tmp_path,
        setup(speech=more_than_a_pipe_holds, nodes=nodes, wires=wires),
        notes=slow,
    )
    client = start_meeting(file).watch("speech", "transcript", "notes")
    client.wait_for(lambda: "u-250" in client.items("transcript"))
    client.wait_for(lambda: "u-1" in client.items("notes"))
    finished = client.items("notes")
    assert len(finished) < 250
    assert finished == [f"u-{number}" for number in range(1, len(finished) + 1)]
