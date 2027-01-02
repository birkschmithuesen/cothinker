from datetime import datetime
from pathlib import Path

import pytest

from tests.conftest import StartMeeting
from tests.example_meeting import EXAMPLE, LINES
from tests.invented_plugins import PLAYBACK, playback_of
from tests.invented_setup import Json, setup, write_setup
from tests.kernel import cothinker
from tests.meeting import Meeting


def played_back(meeting: Meeting) -> list[Json]:
    client = meeting.watch("speech")
    client.wait_for(lambda: len(client.entries()) == len(LINES))
    return client.entries()


def test_plays_every_line_of_the_text_file(start_meeting: StartMeeting) -> None:
    entries = played_back(start_meeting(EXAMPLE))
    assert [entry["item"] for entry in entries] == [f"u-{n}" for n in range(1, 16)]
    assert {entry["status"] for entry in entries} == {"final"}
    for entry, line in zip(entries, LINES, strict=True):
        continues = (
            {"continues": f"u-{line['continues']}"} if "continues" in line else {}
        )
        assert entry["content"] == {**line, **continues}


def test_the_invented_meeting_has_what_the_plugins_need(
    start_meeting: StartMeeting,
) -> None:
    contents = [entry["content"] for entry in played_back(start_meeting(EXAMPLE))]
    assert len([content for content in contents if content["text"].endswith("?")]) == 2
    assert [content["continues"] for content in contents if "continues" in content] == [
        "u-6"
    ]
    assert 85 < contents[-1]["t_end"] <= 90
    assert {content["language"] for content in contents} == {"en"}


def test_plays_at_the_pace_of_the_kernels_clock(start_meeting: StartMeeting) -> None:
    speed = 100
    meeting = start_meeting(EXAMPLE, speed=speed)
    entries = played_back(meeting)
    client = meeting.watch("speech")
    client.wait_for(lambda: client.newest("meeting") is not None)
    started_at = datetime.fromisoformat(client.messages[0]["started_at"])
    seconds = (datetime.now().astimezone() - started_at).total_seconds()
    assert seconds * speed >= LINES[-1]["t_end"]
    for entry in entries:
        assert entry["time"] >= entry["content"]["t_end"]


def test_says_an_utterance_at_the_first_full_second_after_its_end(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    sentences = [
        {"t_start": number, "t_end": number + 1, "text": f"Sentence {number}."}
        for number in range(12)
    ]
    speech = playback_of(tmp_path, *sentences)
    file = write_setup(tmp_path, setup(speech=speech, nodes=[], wires=[]))
    client = start_meeting(file, speed=4).watch("speech")
    client.wait_for(lambda: len(client.entries()) == len(sentences))
    delays = [entry["time"] - entry["content"]["t_end"] for entry in client.entries()]
    assert min(delays) >= 0
    in_time = [delay for delay in delays if delay < 0.8]
    assert len(in_time) >= 9, "a few may be late on a busy machine"


def test_sends_nothing_more_at_the_end_of_the_text(
    start_meeting: StartMeeting,
) -> None:
    client = start_meeting(EXAMPLE).watch("speech")
    client.wait_for(lambda: len(client.entries()) == len(LINES))
    client.listen(seconds=0.2)
    assert len(client.entries()) == len(LINES)


def test_the_meeting_stays_open_at_the_end_of_the_text(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    entries = played_back(meeting)
    client = meeting.watch("speech")
    client.wait_for(lambda: client.newest("snapshot") is not None)
    assert client.entries() == entries
    assert client.messages[0]["status"] == "running"
    assert client.messages[0]["listening"]


def example_with_text(folder: Path, text: str | None) -> Path:
    if text is not None:
        (folder / "text.jsonl").write_text(text)
    playback = {
        "plugin": str(PLAYBACK),
        "configuration": {"file": "text.jsonl"},
    }
    return write_setup(folder, setup(speech=playback, nodes=[], wires=[]))


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (None, "{file} can't be read: "),
        (
            '{"t_start": 1, "t_end": 2, "text": "One."}\n{"text": "Two."}',
            "line 2 of {file} is not an utterance: ",
        ),
        (
            '{"t_start": 1, "t_end": 2, "text": "One.", "name": "Robin"}',
            "line 1 of {file} is not an utterance: ",
        ),
        ("Good morning", "line 1 of {file} is not an utterance: "),
    ],
)
def test_does_not_start_when_the_text_file_is_missing_or_broken(
    tmp_path: Path, text: str | None, reason: str
) -> None:
    file = example_with_text(tmp_path, text)
    data = tmp_path / "meetings"
    start = cothinker("start", file, "--data", data, "--port", "0")
    assert (start.returncode, start.stdout) == (1, "")
    reason = reason.format(file=tmp_path / "text.jsonl")
    assert start.stderr.startswith(f"The playback can't start: {reason}")
    assert start.stderr.endswith(
        "The meeting did not start: the speech layer ended with exit status: 1\n"
    )
    assert list(data.iterdir()) == []
