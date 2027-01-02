import time
from collections.abc import Iterable
from pathlib import Path

import pytest

from tests.client import Client
from tests.conftest import StartMeeting, Steer
from tests.example_meeting import EXAMPLE, LINES
from tests.invented_plugins import playback_of_two, reader
from tests.invented_setup import Json, input_, setup, write_setup
from tests.meeting import Meeting
from tests.same_result import Result, whole_result
from tests.steered import received, watch


def give(meeting: Meeting, command: str, answer: str) -> None:
    given = meeting.command(command)
    assert (given.returncode, given.stderr) == (0, "")
    assert given.stdout == f"{answer}\n"


def pause(meeting: Meeting) -> None:
    give(meeting, "pause", "The meeting is paused")


def resume(meeting: Meeting) -> None:
    give(meeting, "resume", "The meeting goes on")


def shown_status(meeting: Meeting) -> list[str]:
    return meeting.command("status").stdout.splitlines()[1:3]


def test_everybody_sees_whether_the_meeting_is_paused(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    client = meeting.connect()

    def shows(client: Client, status: str, listening: bool) -> None:
        client.wait_for(
            lambda: (
                client.newest("meeting") is not None
                and client.messages[-1]["status"] == status
            )
        )
        assert client.messages[-1]["listening"] is listening
        assert shown_status(meeting) == [
            f"Status: {status}",
            f"Listening: {'yes' if listening else 'no'}",
        ]

    pause(meeting)
    shows(client, "paused", listening=False)
    shows(meeting.connect(), "paused", listening=False)
    resume(meeting)
    shows(client, "running", listening=True)
    shows(meeting.connect(), "running", listening=True)


@pytest.mark.parametrize(
    ("before", "command", "reason"),
    [
        ([], "resume", "The meeting is not paused"),
        (["pause", "resume"], "resume", "The meeting is not paused"),
        (["pause"], "pause", "The meeting is already paused"),
        (["end"], "pause", "The meeting has already ended"),
        (["pause", "end"], "resume", "The meeting has already ended"),
    ],
)
def test_refuses_a_command_that_changes_nothing(
    start_meeting: StartMeeting, before: list[str], command: str, reason: str
) -> None:
    meeting = start_meeting(EXAMPLE)
    for earlier in before:
        assert meeting.command(earlier).returncode == 0
    status = shown_status(meeting)
    refused = meeting.command(command)
    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == f"{reason}\n"
    assert shown_status(meeting) == status


def test_only_the_speech_layer_is_told(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    pause(meeting)
    resume(meeting)
    meeting.command("end")
    client.wait_for(lambda: {"type": "ended"} in received(client, "speech"))
    client.wait_for(lambda: received(client, "notes") == [{"type": "ended"}])
    paused, resumed, _ = received(client, "speech")
    assert (paused["type"], resumed["type"]) == ("pause", "resume")
    assert 0 <= paused["time"] < resumed["time"]


def wait_until_the_playback_halts(client: Client) -> Json:
    client.wait_for(lambda: "paused_at" in (client.state("speech") or {}))
    state = client.state("speech")
    assert state
    return state


def test_no_utterance_arrives_during_a_pause_while_the_clock_keeps_running(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    due_during_the_pause = 1200
    speech = playback_of_two(tmp_path, second_ends_at=due_during_the_pause)
    file = write_setup(tmp_path, setup(speech=speech), notes=reader())
    meeting = start_meeting(file)
    client = meeting.watch("speech", "notes")
    client.wait_for(lambda: client.items("speech") == ["u-1"])
    pause(meeting)

    def meeting_time() -> float:
        return (client.state("notes") or {"time": 0})["time"]

    client.wait_for(lambda: meeting_time() > due_during_the_pause + 10)
    assert client.items("speech") == ["u-1"]


def test_goes_on_from_the_same_spot_and_moves_later_times_by_the_pause(
    start_meeting: StartMeeting,
) -> None:
    speed = 60
    meeting = start_meeting(EXAMPLE, speed=speed)
    client = meeting.watch("speech")
    client.wait_for(lambda: len(client.entries()) >= 1)
    before = time.monotonic()
    pause(meeting)
    paused = time.monotonic()
    said = wait_until_the_playback_halts(client)["last_line"]
    resuming = time.monotonic()
    resume(meeting)
    resumed = time.monotonic()
    client.wait_for(lambda: len(client.entries()) == len(LINES))
    moved = client.entries()[-1]["content"]["t_end"] - LINES[-1]["t_end"]
    assert (resuming - paused) * speed <= moved <= (resumed - before) * speed
    assert 1 <= said < len(LINES)
    for number, (entry, line) in enumerate(
        zip(client.entries(), LINES, strict=True), start=1
    ):
        by = moved if number > said else 0
        content = entry["content"]
        assert entry["item"] == f"u-{number}"
        assert content["text"] == line["text"]
        assert content["t_start"] == pytest.approx(line["t_start"] + by)
        assert content["t_end"] == pytest.approx(line["t_end"] + by)
        assert entry["time"] >= content["t_end"]


def played_back_with_pauses(
    meeting: Meeting, client: Client, *, after: Iterable[int]
) -> Result:
    for count in after:
        client.wait_for(lambda count=count: len(client.entries("speech")) >= count)
        pause(meeting)
        resume(meeting)
    return whole_result(client)


def texts(result: Result) -> dict[tuple[str, str], list[tuple[str, str]]]:
    return {
        source: [(item, content["text"]) for item, _, content, _ in entries]
        for source, entries in result.items()
    }


def test_pauses_leave_every_text_and_its_order_as_they_are(
    start_meeting: StartMeeting,
) -> None:
    undisturbed = start_meeting(EXAMPLE).watch("speech", "transcript", "chat")
    meeting = start_meeting(EXAMPLE, speed=100)
    client = meeting.watch("speech", "transcript", "chat")
    with_pauses = played_back_with_pauses(meeting, client, after=[0, 0, 5, len(LINES)])
    assert texts(with_pauses) == texts(whole_result(undisturbed))
    client.wait_for(
        lambda: (client.state("speech") or {"paused_for": 0})["paused_for"] > 0
    )
