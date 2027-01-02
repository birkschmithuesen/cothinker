import json
from pathlib import Path

from tests.conftest import StartMeeting
from tests.invented_plugins import playback_of_sentences, reader
from tests.invented_setup import setup, write_setup
from tests.meeting import Meeting


def meeting_with_three_unread_entries(
    start_meeting: StartMeeting, folder: Path
) -> Meeting:
    speech = playback_of_sentences(folder, 3)
    file = write_setup(folder, setup(speech=speech), notes=reader())
    meeting = start_meeting(file)
    client = meeting.watch("speech", "notes")
    client.wait_for(lambda: "u-3" in client.items("speech"))
    client.wait_for(lambda: client.state("notes") is not None)
    return meeting


def test_status_shows_the_meeting_and_each_plugin_node(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    meeting = meeting_with_three_unread_entries(start_meeting, tmp_path)
    status = meeting.command("status")
    assert (status.returncode, status.stderr) == (0, "")
    assert status.stdout.splitlines() == [
        f"Meeting ID: {meeting.id}",
        "Status: running",
        "Listening: yes",
        "Status of the speech layer: running, unread entries: 0",
        "Status of the plugin node notes: running, unread entries: 3",
    ]


def test_the_reply_of_the_kernel_holds_the_status_as_data(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    meeting = meeting_with_three_unread_entries(start_meeting, tmp_path)
    printed = meeting.command("status").stdout
    code, reply = meeting.post_command('{"command": "status"}')
    client = meeting.connect()
    client.wait_for(lambda: client.newest("meeting") is not None)
    assert code == 200
    assert json.loads(reply) == {
        "ok": True,
        "message": printed.strip(),
        "data": {
            "meeting": {
                "id": meeting.id,
                "started_at": client.messages[0]["started_at"],
                "status": "running",
                "listening": True,
            },
            "nodes": [
                {"node": "speech", "status": "running", "unread": 0},
                {"node": "notes", "status": "running", "unread": 3},
            ],
        },
    }
