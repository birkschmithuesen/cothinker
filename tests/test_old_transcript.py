from contextlib import closing
from datetime import datetime
from pathlib import Path

from tests.conftest import OpenOldPages, StartMeeting, Steer
from tests.example_meeting import EXAMPLE, LINES
from tests.invented_plugins import PLAYBACK, outputs_of
from tests.old_pages import live, steered_setup, texts
from tests.relay import Relay


def test_the_old_snapshot_shows_the_last_ten_finished_utterances(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages
) -> None:
    meeting = start_meeting(EXAMPLE)
    client = meeting.watch("transcript")
    client.wait_for(lambda: len(client.entries("transcript")) == len(LINES))
    old_pages = open_old_pages(meeting.address)
    snapshot = old_pages.snapshot()
    assert texts(snapshot) == [line["text"] for line in LINES[-10:]]
    started_at = datetime.fromisoformat(client.messages[0]["started_at"])
    for shown, said in zip(snapshot["transcript_recent"], LINES[-10:], strict=True):
        moment = datetime.fromisoformat(shown["started_at"])
        assert moment.microsecond == 0
        assert 0 <= said["t_start"] - (moment - started_at).total_seconds() < 1


def test_the_newest_speaker_takes_the_one_live_line(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    speech = steer(outputs=outputs_of(PLAYBACK))
    old_pages = open_old_pages(start_meeting(steered_setup(tmp_path, speech)).address)

    assert live(old_pages.snapshot()) is None
    speech.say("u-1", "open", text="We could", t_start=1.0, t_end=1.5)
    old_pages.wait_for(lambda snapshot: live(snapshot) == "We could")
    speech.say("u-2", "open", text="The door", t_start=1.2, t_end=1.7)
    old_pages.wait_for(lambda snapshot: live(snapshot) == "The door")
    speech.say("u-1", "open", text="We could paint", t_start=1.0, t_end=2.0)
    old_pages.wait_for(lambda snapshot: live(snapshot) == "We could paint")
    speech.say("u-1", "final", text="We could paint it.", t_start=1.0, t_end=2.5)
    snapshot = old_pages.wait_for(lambda snapshot: live(snapshot) == "The door")
    assert texts(snapshot) == ["We could paint it."]
    speech.say("u-2", "cut", text="The door", t_start=1.2, t_end=1.7)
    snapshot = old_pages.wait_for(lambda snapshot: live(snapshot) is None)
    assert texts(snapshot) == ["We could paint it."]


def test_no_line_is_missing_after_the_connection_to_the_kernel_was_cut(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    speech = steer(outputs=outputs_of(PLAYBACK))
    meeting = start_meeting(steered_setup(tmp_path, speech))
    client = meeting.watch("transcript")
    with closing(Relay(meeting.address)) as relay:
        old_pages = open_old_pages(relay.address)
        speech.say("u-1", "final", text="Good morning.", t_start=1.0, t_end=2.0)
        speech.say("u-2", "open", text="We could", t_start=3.0, t_end=3.5)
        old_pages.wait_for(lambda snapshot: live(snapshot) == "We could")
        relay.cut()
        speech.say("u-2", "final", text="We could paint it.", t_start=3.0, t_end=4.0)
        speech.say("u-3", "final", text="Good idea.", t_start=5.0, t_end=6.0)
        speech.say("u-4", "open", text="The door", t_start=7.0, t_end=8.0)
        client.wait_for(lambda: "u-4" in client.items("transcript"))
        assert texts(old_pages.snapshot()) == ["Good morning."]
        relay.restore(meeting.address)
        snapshot = old_pages.wait_for(lambda snapshot: live(snapshot) == "The door")
        reloaded = ["Good morning.", "We could paint it.", "Good idea."]
        assert texts(snapshot) == reloaded
        speech.say("u-4", "final", text="The door too.", t_start=7.0, t_end=9.0)
        old_pages.wait_for(
            lambda snapshot: texts(snapshot) == [*reloaded, "The door too."]
        )
