from pathlib import Path

from tests.conftest import StartMeeting, Steer
from tests.fake_plugins import repeater_in
from tests.invented_plugins import PLAYBACK, outputs_of, repeater_of
from tests.invented_setup import TEXT, Json, input_, node, setup, write_setup
from tests.meeting import Meeting
from tests.steered import received, watch


def snapshot(meeting: Meeting, node: str) -> list[Json]:
    return watch(meeting, node).entries(node)


def versions(entries: list[Json]) -> list[tuple[str, str, str]]:
    return [
        (entry["item"], entry["status"], entry["content"]["text"]) for entry in entries
    ]


def logged(meeting: Meeting, node: str) -> list[Json]:
    return [line for line in meeting.log() if line["from"]["node"] == node]


def test_a_client_sees_each_open_version_and_the_snapshot_holds_the_newest(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech.definition)
    meeting = start_meeting(file)
    client = watch(meeting, "speech")
    speech.say("u-1", "open", text="Good")
    speech.say("u-1", "open", text="Good mor")
    speech.say("u-1", "open", text="Good morning")
    client.wait_for(lambda: len(client.entries("speech")) == 3)
    assert versions(client.entries("speech")) == [
        ("u-1", "open", "Good"),
        ("u-1", "open", "Good mor"),
        ("u-1", "open", "Good morning"),
    ]
    assert versions(snapshot(meeting, "speech")) == [("u-1", "open", "Good morning")]


def test_the_repeater_passes_every_version_on(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path, language: str
) -> None:
    speech = steer(outputs=outputs_of(PLAYBACK))
    nodes = [node(plugin=str(repeater_in(language)))]
    file = write_setup(tmp_path, setup(nodes=nodes), speech=speech.definition)
    client = watch(start_meeting(file), "notes")
    said = [
        ("u-1", "open", "Good"),
        ("u-2", "open", "Hel"),
        ("u-1", "open", "Good morning"),
        ("u-1", "final", "Good morning."),
        ("u-2", "cut", "Hello"),
    ]

    def say_and_wait(version: tuple[str, str, str]) -> None:
        item, status, text = version
        speech.say(item, status, text=text, t_start=1.0, t_end=2.5)
        client.wait_for(lambda: versions(client.entries("notes"))[-1:] == [version])

    for version in said:
        say_and_wait(version)
    assert versions(client.entries("notes")) == said
    client.wait_for(lambda: client.state("notes") == {"passed_on": 1})


def test_a_later_version_of_a_finished_item_is_dropped(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    notes = repeater_of(TEXT)
    file = write_setup(tmp_path, setup(), speech=speech.definition, notes=notes)
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    speech.say("u-1", "final", text="Good morning.")
    speech.say("u-1", "final", text="Good evening.")
    speech.say("u-1", "open", text="Good night")
    speech.say("u-1", "cut", text="Good night")
    speech.say("u-2", "final", text="Hello.")
    client.wait_for(lambda: "u-2" in client.items("notes"))
    finished = [("u-1", "final", "Good morning."), ("u-2", "final", "Hello.")]
    assert versions(client.entries("speech")) == finished
    assert versions(client.entries("notes")) == finished
    assert versions(snapshot(meeting, "speech")) == finished
    assert versions(logged(meeting, "speech")) == finished


def test_the_sender_can_reopen_an_item_that_was_cut(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    notes = repeater_of(TEXT)
    file = write_setup(tmp_path, setup(), speech=speech.definition, notes=notes)
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    cut = ("u-1", "cut", "Good mor")
    reopened = ("u-1", "open", "Good morning")
    finished = ("u-1", "final", "Good morning.")
    speech.say("u-1", "open", text="Good mor")
    speech.say("u-1", "cut", text="Good mor")
    speech.say("u-1", "open", text="Good morning")
    client.wait_for(lambda: versions(client.entries("notes"))[-1:] == [reopened])
    assert versions(snapshot(meeting, "speech")) == [cut, reopened]
    assert versions(logged(meeting, "speech")) == [cut]
    speech.say("u-1", "final", text="Good morning.")
    client.wait_for(lambda: versions(client.entries("notes"))[-1:] == [finished])
    assert versions(snapshot(meeting, "speech")) == [cut, finished]
    assert versions(logged(meeting, "speech")) == [cut, finished]


def test_a_plugin_that_falls_behind_gets_only_the_newest_open_version(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    client = watch(start_meeting(file), "speech", "notes")
    for number in range(1, 101):
        speech.say(f"u-{number}", "final", text="Good morning.")
    client.wait_for(lambda: len(received(client, "notes")) == 100)
    hundredth = received(client, "notes")[-1]["entry"]
    speech.say("u-101", "open", text="Hel")
    speech.say("u-102", "open", text="Good")
    speech.say("u-101", "open", text="Hello")
    speech.say("u-102", "open", text="Good eve")
    speech.say("u-102", "final", text="Good evening.")
    client.wait_for(lambda: len(client.entries("speech")) == 105)
    notes.send("done", input="utterance", entry=hundredth)
    client.wait_for(lambda: len(received(client, "notes")) == 102)
    assert versions(received(client, "notes")[100:]) == [
        ("u-101", "open", "Hello"),
        ("u-102", "final", "Good evening."),
    ]
