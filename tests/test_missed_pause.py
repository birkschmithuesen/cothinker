from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from tests.conftest import ReturnTo, StartMeeting, Steer
from tests.invented_plugins import PLAYBACK, playback_of_two, reader
from tests.invented_setup import Json, setup, write_setup
from tests.killable import Killable
from tests.meeting import Meeting
from tests.steered import received, watch


def test_a_restarted_speech_layer_hears_of_every_pause_with_its_own_times(
    start_meeting: StartMeeting, return_to: ReturnTo, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech.definition)
    meeting = start_meeting(file, speed=30)
    client = watch(meeting, "speech")

    def told() -> list[Json]:
        return received(client, "speech")

    speech.crash_until_it_has_failed()
    client.wait_for(lambda: client.status("speech") == "failed")
    for command in ("pause", "resume", "pause"):
        assert meeting.command(command).returncode == 0
    assert meeting.command("restart", "speech").returncode == 0
    client.wait_for(lambda: len(told()) == 3)
    assert meeting.command("resume").returncode == 0
    client.wait_for(lambda: len(told()) == 4)
    pauses = told()
    times = [message["time"] for message in pauses]
    assert [message["type"] for message in pauses] == ["pause", "resume"] * 2
    assert times == sorted(set(times))
    assert times[2] < speech.start["time"] < times[3]

    speech.crash()
    client.wait_for(lambda: len(told()) == 8)
    assert told()[4:] == pauses
    meeting.kill_kernel()
    speech.expect_a_new_start()
    client = watch(return_to(meeting), "speech")
    client.wait_for(lambda: len(told()) == 12)
    assert told()[8:] == pauses


class Moment(NamedTuple):
    earliest: float
    latest: float


def meeting_time(meeting: Meeting, *, after: float = 0) -> float:
    client = meeting.watch("notes")

    def newest() -> float:
        state = client.newest("state")
        return state["state"]["time"] if state else 0

    client.wait_for(lambda: newest() > after)
    return newest()


def moment_of(meeting: Meeting, command: str) -> Moment:
    earliest = meeting_time(meeting)
    assert meeting.command(command).returncode == 0
    return Moment(earliest, latest=meeting_time(meeting))


@pytest.fixture(params=["cothinker restart speech", "cothinker return"])
def bring_back(
    request: pytest.FixtureRequest, return_to: ReturnTo
) -> Callable[[Meeting], Meeting]:
    def bring_back(meeting: Meeting) -> Meeting:
        if request.param == "cothinker return":
            meeting.kill_kernel()
            return return_to(meeting)
        assert meeting.command("restart", "speech").returncode == 0
        return meeting

    return bring_back


def test_the_playback_moves_later_times_by_every_pause_it_missed(
    start_meeting: StartMeeting,
    bring_back: Callable[[Meeting], Meeting],
    tmp_path: Path,
) -> None:
    written_end = 200
    playback = Killable(PLAYBACK, tmp_path / "playback")
    speech = playback_of_two(tmp_path, second_ends_at=written_end, plugin="playback")
    file = write_setup(
        tmp_path, setup(speech=speech, wires=[]), notes=reader(wired=False)
    )
    meeting = start_meeting(file, speed=100)
    client = meeting.watch("speech")
    client.wait_for(lambda: client.items("speech") == ["u-1"])

    began, ended = [moment_of(meeting, "pause")], list[Moment]()
    client.wait_for(lambda: "paused_at" in (client.state("speech") or {}))
    for _ in range(4):
        playback.kill()
    client.wait_for(lambda: client.status("speech") == "failed")
    for _ in range(2):
        meeting_time(meeting, after=began[-1].latest + 20)
        ended.append(moment_of(meeting, "resume"))
        meeting_time(meeting, after=ended[-1].latest + 20)
        began.append(moment_of(meeting, "pause"))
    meeting_time(meeting, after=began[-1].latest + 20)
    meeting = bring_back(meeting)
    client = watch(meeting, "speech")
    client.wait_for(lambda: client.status("speech") == "running")
    ended.append(moment_of(meeting, "resume"))

    client.wait_for(lambda: client.items("speech") == ["u-1", "u-2"])
    moved = client.entries("speech")[1]["content"]["t_end"] - written_end
    pauses = list(zip(began, ended, strict=True))
    shortest = sum(end.earliest - begin.latest for begin, end in pauses)
    longest = sum(end.latest - begin.earliest for begin, end in pauses)
    assert shortest <= moved <= longest
