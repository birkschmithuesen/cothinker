from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic

from tests.client import Client
from tests.conftest import StartMeeting, Steer
from tests.example_meeting import EXAMPLE
from tests.invented_plugins import (
    playback_of_sentences,
    program,
    reader,
    repeater_of,
)
from tests.invented_setup import (
    TEXT,
    Json,
    input_,
    output,
    plugin,
    setup,
    write_setup,
)
from tests.steered import received, watch


def newest(client: Client, node: str) -> dict[str, str]:
    return {entry["item"]: entry["content"]["text"] for entry in client.entries(node)}


def test_stop_tells_every_plugin_and_switches_off(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    stop = meeting.command("stop")
    assert (stop.returncode, stop.stderr) == (0, "")
    assert stop.stdout == "The system is switched off\n"
    assert meeting.kernel.wait(timeout=5) == 0
    meeting.wait_until_all_programs_are_gone()
    client.wait_for(lambda: received(client, "speech") == [{"type": "stop"}])
    client.wait_for(lambda: received(client, "notes") == [{"type": "stop"}])


def test_the_programs_of_the_example_meeting_stop_at_once(
    start_meeting: StartMeeting, example: Path
) -> None:
    meeting = start_meeting(example, speed=1)
    asked_at = monotonic()
    assert meeting.command("stop").returncode == 0
    assert monotonic() - asked_at < 8
    meeting.wait_until_all_programs_are_gone()


def test_an_ended_meeting_can_be_switched_off(start_meeting: StartMeeting) -> None:
    meeting = start_meeting(EXAMPLE, speed=1)
    assert meeting.command("end").returncode == 0
    assert meeting.command("stop").returncode == 0
    assert meeting.kernel.wait(timeout=5) == 0


def test_stop_warns_when_entries_are_unread(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    speech = playback_of_sentences(tmp_path, 3)
    file = write_setup(tmp_path, setup(speech=speech), notes=reader())
    meeting = start_meeting(file)
    client = meeting.watch("speech")
    client.wait_for(lambda: "u-3" in client.items("speech"))
    stop = meeting.command("stop")
    assert (stop.returncode, stop.stdout) == (1, "")
    assert stop.stderr.splitlines() == [
        "Not switched off, because work is unfinished",
        "Unread entries: 3",
        "Open items: 0",
        "Use --anyway to switch off all the same",
    ]
    assert meeting.command("status").returncode == 0
    assert meeting.command("stop", "--anyway").returncode == 0
    assert meeting.kernel.wait(timeout=5) == 0


def test_stop_warns_when_items_are_open_and_closes_them_as_cut(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    notes = repeater_of(TEXT)
    file = write_setup(tmp_path, setup(), speech=speech.definition, notes=notes)
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    speech.say("u-1", "open", text="Good")
    speech.say("u-1", "open", text="Good morning")
    speech.say("u-2", "open", text="Hello")
    speech.say("u-2", "final", text="Hello.")
    speech.say("u-3", "cut", text="We")
    speech.say("u-3", "open", text="We plan")
    client.wait_for(lambda: newest(client, "notes").get("u-3") == "We plan")
    last = client.entries()[-1]["entry"]

    stop = meeting.command("stop")
    assert (stop.returncode, stop.stdout) == (1, "")
    assert "Open items: 4" in stop.stderr.splitlines()
    assert meeting.command("stop", "--anyway").returncode == 0

    def closing() -> list[Json]:
        later = [entry for entry in client.entries() if entry["entry"] > last]
        return [entry for entry in later if entry["status"] == "cut"]

    client.wait_for(lambda: len(closing()) == 4)
    assert [(entry["from"]["node"], entry["item"]) for entry in closing()] == [
        ("speech", "u-1"),
        ("speech", "u-3"),
        ("notes", "u-1"),
        ("notes", "u-3"),
    ]
    for cut in closing():
        [open_] = [
            entry
            for entry in client.entries()
            if entry["id"] == cut["id"] and entry["status"] == "open"
        ]
        assert cut["content"] == open_["content"]
        assert cut["time"] >= open_["time"]
    assert meeting.log()[-4:] == [{"type": "output", **entry} for entry in closing()]


def test_what_a_program_says_while_it_stops_still_reaches_log_and_clients(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    speech = plugin(command=program("last_words"), outputs=[output()])
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech)
    meeting = start_meeting(file)
    client = meeting.watch("speech")
    client.wait_for(lambda: client.newest("snapshot") is not None)
    assert meeting.command("stop").returncode == 0
    client.wait_for(lambda: len(client.entries()) == 100)
    assert meeting.log() == [{"type": "output", **entry} for entry in client.entries()]


def test_a_plugin_that_ignores_stop_is_killed_after_10_seconds(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    notes = plugin(
        command=program("ignores_stop"), inputs=[input_()], outputs=[output()]
    )
    file = write_setup(tmp_path, setup(), speech=speech.definition, notes=notes)
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    client.wait_for(lambda: client.items("notes") == ["u-1"])
    asked_at = monotonic()
    with ThreadPoolExecutor() as background:
        stop = background.submit(meeting.command, "stop", "--anyway")
        client.wait_for(lambda: received(client, "speech") == [{"type": "stop"}])
        meanwhile = meeting.command("status")
        assert (meanwhile.returncode, meanwhile.stdout) == (1, "")
        assert meanwhile.stderr == "The system is being switched off\n"
        assert stop.result().returncode == 0
    assert 10 <= monotonic() - asked_at < 20
    meeting.wait_until_all_programs_are_gone()
    assert meeting.errors == (
        "The plugin node notes did not stop within 10 seconds and is killed\n"
    )
    assert [
        (entry["item"], entry["status"])
        for entry in meeting.log()
        if entry["from"]["node"] == "notes"
    ] == [("u-1", "cut")]
