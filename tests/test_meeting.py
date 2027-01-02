import random
import socket
from datetime import datetime
from pathlib import Path

import pytest
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect
from websockets.typing import Origin

from tests.conftest import StartMeeting
from tests.example_meeting import EXAMPLE, LINES
from tests.invented_plugins import program
from tests.invented_setup import Json, output, plugin, setup, write_setup
from tests.kernel import cothinker


def test_a_client_gets_the_meeting_then_a_snapshot_then_each_output(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE, speed=20)
    client = meeting.watch("speech")

    def outputs() -> list[Json]:
        return [message for message in client.messages if message["type"] == "output"]

    client.wait_for(lambda: len(outputs()) == 2)
    first, second, *_ = client.messages
    assert first["type"] == "meeting"
    assert first["id"] == meeting.id
    assert (first["status"], first["listening"]) == ("running", True)
    assert datetime.fromisoformat(first["started_at"]).tzinfo
    assert second["type"] == "snapshot"
    assert (second["node"], second["status"]) == ("speech", "running")
    entries = second["entries"] + [message["entry"] for message in outputs()]
    assert [entry["item"] for entry in entries] == [
        f"u-{number}" for number in range(1, len(entries) + 1)
    ]


def test_a_client_that_watches_nothing_gets_only_the_meeting(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    silent = meeting.connect()
    watching = meeting.watch("speech")
    watching.wait_for(lambda: len(watching.entries()) == len(LINES))
    silent.listen(seconds=0.05)
    assert [message["type"] for message in silent.messages] == ["meeting"]


def test_finished_entries_are_on_disk_before_they_are_sent_on(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    client = meeting.watch("speech")
    while len(client.entries()) < len(LINES):
        client.receive()
        newest = client.newest("output")
        if newest:
            assert {"type": "output", **newest["entry"]} in meeting.log()


def test_the_kernels_programs_exit_when_the_kernel_is_killed(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE, speed=60)
    client = meeting.watch("speech")
    client.wait_for(lambda: len(client.entries()) >= 1)
    meeting.kill_kernel()
    meeting.wait_until_all_programs_are_gone()


def test_stderr_of_a_program_does_not_disturb_the_protocol(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    noisy = plugin(command=program("noisy_speech"), outputs=[output()])
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=noisy)
    meeting = start_meeting(file)
    client = meeting.watch("speech")
    client.wait_for(lambda: len(client.entries()) == 1)
    assert client.entries()[0]["content"] == {"text": "Only this counts."}


def test_refuses_a_connection_from_a_browser_page(start_meeting: StartMeeting) -> None:
    address = start_meeting(EXAMPLE).address.replace("http", "ws") + "/ws"
    with (
        pytest.raises(InvalidStatus) as refusal,
        connect(address, origin=Origin("https://example.org"), proxy=None),
    ):
        pass
    assert refusal.value.response.status_code == 403


@pytest.mark.parametrize(
    ("type_", "fields", "reason"),
    [
        ("watch", {"node": "ghost"}, "the setup has no plugin node ghost"),
        ("page", {"node": "ghost", "before": 1}, "the setup has no plugin node ghost"),
        ("watch", {}, "this message is broken: missing field `node`"),
        ("listen", {}, "this message is broken: unknown variant `listen`"),
    ],
)
def test_closes_the_connection_of_a_client_that_makes_a_mistake(
    start_meeting: StartMeeting, type_: str, fields: Json, reason: str
) -> None:
    client = start_meeting(EXAMPLE).connect()
    client.send(type_, **fields)
    with pytest.raises(ConnectionClosed) as closed:
        client.listen(seconds=30)
    assert closed.value.rcvd
    assert closed.value.rcvd.reason.startswith(reason)


def free_port() -> int:
    port = random.randrange(10_000, 32_000)
    try:
        socket.create_server(("127.0.0.1", port)).close()
    except OSError:
        return free_port()
    return port


def test_uses_the_port_it_is_told_to(start_meeting: StartMeeting) -> None:
    port = free_port()
    meeting = start_meeting(EXAMPLE, port=port)
    assert meeting.address == f"http://127.0.0.1:{port}"


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        (["./missing"], "could not be started: No such file or directory"),
        (["true"], "ended with exit status: 0"),
        (["echo", "Good morning"], "sent a broken message: "),
        (["echo", '{"type": "ready", "colour": "red"}'], "sent a broken message: "),
        (
            ["head", "-c", "1000001", "/dev/zero"],
            "sent a message of more than 1000000 bytes",
        ),
        (
            ["echo", '{"type": "state", "state": {}}'],
            "sent another message before it was ready",
        ),
    ],
)
def test_does_not_start_when_the_speech_layer_does_not_get_ready(
    tmp_path: Path, command: list[str], reason: str
) -> None:
    speech = plugin(command=command, outputs=[output()])
    file = write_setup(tmp_path, setup(), speech=speech)
    data = tmp_path / "meetings"
    start = cothinker("start", file, "--data", data, "--port", "0")
    assert (start.returncode, start.stdout) == (1, "")
    assert start.stderr.startswith(
        f"The meeting did not start: the speech layer {reason}"
    )
    assert list(data.iterdir()) == []


def test_does_not_start_when_the_port_is_taken(tmp_path: Path) -> None:
    data = tmp_path / "meetings"
    with socket.create_server(("127.0.0.1", 0)) as taken:
        port = str(taken.getsockname()[1])
        start = cothinker("start", EXAMPLE, "--data", data, "--port", port)
    assert (start.returncode, start.stdout) == (1, "")
    assert start.stderr.startswith(
        f"The meeting did not start: port {port} can't be used: "
    )
    assert not data.exists()


@pytest.mark.parametrize("speed", ["0", "-1", "fast", "nan", "inf"])
def test_refuses_a_speed_that_is_not_above_zero(speed: str) -> None:
    start = cothinker("start", EXAMPLE, f"--speed={speed}")
    assert start.returncode == 2
    assert "the speed has to be a number above 0" in start.stderr
