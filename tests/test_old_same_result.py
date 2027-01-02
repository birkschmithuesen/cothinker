from pathlib import Path

from tests.conftest import OpenOldPages, StartMeeting
from tests.example_meeting import LINES
from tests.invented_setup import Json
from tests.old_chat import Person, messages, shown
from tests.old_pages import OldPages, texts


def without_times_and_ids(snapshot: Json) -> Json:
    asked = {message["id"]: message["text"] for message in messages(snapshot)}
    return {
        **snapshot,
        "updated": None,
        "transcript_recent": [
            {**line, "started_at": None} for line in snapshot["transcript_recent"]
        ],
        "chat": [
            {
                **message,
                "id": None,
                "at": None,
                "reply_to": asked.get(message["reply_to"]),
            }
            for message in messages(snapshot)
        ],
    }


def played_back(old_pages: OldPages) -> Json:
    robin = Person()
    robin.ask(old_pages.address, "Is it late?")
    old_pages.wait_for(lambda snapshot: len(messages(snapshot)) == 2)
    robin.set_name(old_pages.address, "Robin")
    robin.ask(old_pages.address, "Is the cellar dry?")
    return old_pages.wait_for(
        lambda snapshot: (
            len(messages(snapshot)) == 4
            and texts(snapshot)[-1:] == [LINES[-1]["text"]]
            and snapshot["call_answer"].endswith("the coffee during the day?")
        )
    )


def test_two_playbacks_give_the_same_old_snapshot(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages, example: Path
) -> None:
    first, second = (
        played_back(open_old_pages(start_meeting(example, speed=speed).address))
        for speed in (30, 60)
    )
    assert without_times_and_ids(first) == without_times_and_ids(second)
    assert texts(first) == [line["text"] for line in LINES[-10:]]
    assert shown(first) == [
        ("Is it late?", "answered"),
        ("Fixed answer to: Is it late?", "answered"),
        ("Is the cellar dry?", "answered"),
        ("Fixed answer to: Is the cellar dry?", "answered"),
    ]
    assert first["call_answer"] == (
        "Fixed answer to: Who looks after the coffee during the day?"
    )
