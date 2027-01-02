from pathlib import Path

from tests.conftest import StartMeeting
from tests.example_meeting import LINES
from tests.fake_plugins import repeater_in
from tests.invented_plugins import speech_saying
from tests.invented_setup import fields, node, setup, write_setup


def test_passes_every_utterance_on_unchanged(
    start_meeting: StartMeeting, example: Path
) -> None:
    client = start_meeting(example).watch("speech", "transcript")
    client.wait_for(lambda: len(client.entries("transcript")) == len(LINES))
    said, passed_on = client.entries("speech"), client.entries("transcript")
    for before, after in zip(said, passed_on, strict=True):
        assert after["from"] == {"node": "transcript", "output": "utterance"}
        for field in ("item", "status", "content"):
            assert after[field] == before[field]


def test_its_state_counts_the_finished_utterances(
    start_meeting: StartMeeting, example: Path
) -> None:
    meeting = start_meeting(example)
    client = meeting.watch("transcript")
    everything = {"passed_on": len(LINES)}
    client.wait_for(lambda: client.state("transcript") == everything)
    late_client = meeting.watch("transcript")
    late_client.wait_for(lambda: late_client.newest("snapshot") is not None)
    assert late_client.state("transcript") == everything


def test_passes_special_characters_on_unchanged(
    start_meeting: StartMeeting, tmp_path: Path, language: str
) -> None:
    content = {
        "text": "Zoë said:\u2028“Good morning”\u2029☕",
        "t_start": 0,
        "t_end": 1,
    }
    number = {"type": "number"}
    type_ = fields({"text": {"type": "string"}, "t_start": number, "t_end": number})
    speech = speech_saying(content, type_=type_)
    nodes = [node(plugin=str(repeater_in(language)))]
    file = write_setup(tmp_path, setup(nodes=nodes), speech=speech)
    client = start_meeting(file).watch("notes")
    client.wait_for(lambda: len(client.entries("notes")) == 1)
    assert client.entries("notes")[0]["content"] == content
