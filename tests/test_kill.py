from pathlib import Path

import pytest

from tests.conftest import StartMeeting
from tests.example_meeting import EXAMPLE
from tests.fake_plugins import example_with, fake_answerer_in, repeater_in
from tests.invented_plugins import PLAYBACK, playback_of_two
from tests.invented_setup import setup, write_setup
from tests.killable import Killable
from tests.same_result import whole_result


class Programs:
    def __init__(self, folder: Path, language: str) -> None:
        self.speech = Killable(PLAYBACK, folder / "speech")
        self.transcript = Killable(repeater_in(language), folder / "transcript")
        self.chat = Killable(fake_answerer_in(language), folder / "chat")
        self.setup = example_with(
            folder,
            speech=self.speech.folder,
            transcript=self.transcript.folder,
            chat=self.chat.folder,
        )


@pytest.fixture
def programs(tmp_path: Path, language: str) -> Programs:
    return Programs(tmp_path, language)


def test_crashes_leave_the_result_of_the_playback_as_it_is(
    start_meeting: StartMeeting, programs: Programs
) -> None:
    undisturbed = start_meeting(EXAMPLE).watch("speech", "transcript", "chat")
    client = start_meeting(programs.setup, speed=60).watch(
        "speech", "transcript", "chat"
    )
    client.wait_for(lambda: "u-2" in client.items("speech"))
    programs.speech.kill()
    client.wait_for(lambda: "u-3" in client.items("transcript"))
    programs.transcript.kill()
    client.wait_for(lambda: bool((client.state("chat") or {}).get("waiting")))
    programs.chat.kill()
    assert whole_result(client) == whole_result(undisturbed)


def test_a_question_that_waited_during_the_crash_is_still_answered(
    start_meeting: StartMeeting, programs: Programs
) -> None:
    client = start_meeting(programs.setup, speed=1).watch("chat")
    client.wait_for(lambda: client.status("chat") == "running")
    asked = {"text": "Is the cellar dry?", "name": "Robin", "reference": "m-1"}
    client.send("call", call="m-1", node="chat", function="ask", argument=asked)
    client.wait_for(lambda: bool((client.state("chat") or {}).get("waiting")))
    programs.chat.kill()
    client.wait_for(lambda: client.status("chat") == "starting")
    assert client.items("chat") == ["q-m-1"]
    client.wait_for(lambda: len(client.entries("chat")) == 2)
    question, answer = client.entries("chat")
    assert (answer["item"], answer["status"]) == ("a-q-m-1", "final")
    assert answer["content"] == {
        "in_reply_to": question["id"],
        "text": "Fixed answer to: Is the cellar dry?",
    }


def test_the_playback_goes_on_when_the_pause_ended_while_it_was_down(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    playback = Killable(PLAYBACK, tmp_path / "playback")
    speech = playback_of_two(tmp_path, second_ends_at=30, plugin="playback")
    meeting = start_meeting(
        write_setup(tmp_path, setup(speech=speech, nodes=[], wires=[])), speed=30
    )
    client = meeting.watch("speech")
    client.wait_for(lambda: client.items("speech") == ["u-1"])
    assert meeting.command("pause").returncode == 0
    client.wait_for(lambda: "paused_at" in (client.state("speech") or {}))
    for _ in range(3):
        playback.kill()
    assert meeting.command("resume").returncode == 0
    client.wait_for(lambda: client.items("speech") == ["u-1", "u-2"])
    assert client.entries("speech")[1]["content"]["t_end"] > 30
