from pathlib import Path

from tests.client import Client
from tests.conftest import StartMeeting, Steer
from tests.example_meeting import EXAMPLE
from tests.invented_plugins import playback_of_two, reader
from tests.invented_setup import input_, setup, write_setup
from tests.steered import received, watch


def test_end_tells_every_plugin(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    end = meeting.command("end")
    assert (end.returncode, end.stderr) == (0, "")
    assert end.stdout == "The meeting has ended\n"
    client.wait_for(lambda: received(client, "speech") == [{"type": "ended"}])
    client.wait_for(lambda: received(client, "notes") == [{"type": "ended"}])


def wait_until_ended(client: Client) -> None:
    client.wait_for(lambda: client.newest("meeting", status="ended") is not None)
    newest = client.newest("meeting")
    assert newest
    assert (newest["status"], newest["listening"]) == ("ended", False)


def test_everybody_sees_the_meeting_as_ended(start_meeting: StartMeeting) -> None:
    meeting = start_meeting(EXAMPLE)
    early = meeting.connect()
    early.wait_for(lambda: early.newest("meeting") is not None)
    meeting.command("end")
    wait_until_ended(early)
    wait_until_ended(meeting.connect())
    assert meeting.command("status").stdout.splitlines()[1:3] == [
        "Status: ended",
        "Listening: no",
    ]


def test_the_playback_sends_nothing_more_after_the_end_while_the_system_runs_on(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    due_much_later = 1200
    speech = playback_of_two(tmp_path, second_ends_at=due_much_later)
    file = write_setup(tmp_path, setup(speech=speech), notes=reader())
    meeting = start_meeting(file)
    client = meeting.watch("speech", "notes")
    client.wait_for(lambda: client.items("speech") == ["u-1"])
    meeting.command("end")

    def time() -> float:
        return (client.state("notes") or {"time": 0})["time"]

    client.wait_for(lambda: time() > due_much_later + 10)
    assert client.items("speech") == ["u-1"]


def test_a_meeting_ends_only_once(start_meeting: StartMeeting) -> None:
    meeting = start_meeting(EXAMPLE)
    meeting.command("end")
    again = meeting.command("end")
    assert (again.returncode, again.stdout) == (1, "")
    assert again.stderr == "The meeting has already ended\n"
