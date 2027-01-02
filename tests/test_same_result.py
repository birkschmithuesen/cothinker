from pathlib import Path

import pytest

from tests.conftest import StartMeeting
from tests.example_meeting import EXAMPLE, LINES
from tests.fake_plugins import LANGUAGES, example_in
from tests.meeting import Meeting
from tests.same_result import Result, whole_result


def played_back(meeting: Meeting) -> Result:
    return whole_result(meeting.watch("speech", "transcript", "chat"))


def test_two_runs_give_the_same_result(start_meeting: StartMeeting) -> None:
    first = played_back(start_meeting(EXAMPLE))
    second = played_back(start_meeting(EXAMPLE, speed=300))
    assert first == second
    assert {source: len(entries) for source, entries in first.items()} == {
        ("speech", "utterance"): len(LINES),
        ("transcript", "utterance"): len(LINES),
        ("chat", "question"): 2,
        ("chat", "answer"): 2,
    }


@pytest.mark.parametrize("repeater", LANGUAGES)
@pytest.mark.parametrize("fake_answerer", LANGUAGES)
def test_every_language_version_gives_the_same_result(
    start_meeting: StartMeeting, tmp_path: Path, repeater: str, fake_answerer: str
) -> None:
    file = example_in(tmp_path, repeater=repeater, fake_answerer=fake_answerer)
    assert played_back(start_meeting(file)) == played_back(start_meeting(EXAMPLE))
