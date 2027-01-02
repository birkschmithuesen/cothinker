import json
import socket
from threading import Thread

import pytest

from tests.conftest import StartMeeting
from tests.example_meeting import EXAMPLE
from tests.kernel import cothinker


def test_a_command_says_so_when_no_meeting_runs_at_the_address() -> None:
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        port = str(taken.getsockname()[1])
        command = cothinker("status", "--port", port)
    assert (command.returncode, command.stdout) == (1, "")
    assert command.stderr == f"No meeting runs at http://127.0.0.1:{port}\n"


def test_a_command_says_so_when_something_else_runs_at_the_address() -> None:
    with socket.create_server(("127.0.0.1", 0)) as other:
        Thread(target=lambda: other.accept()[0].close()).start()
        port = str(other.getsockname()[1])
        command = cothinker("status", "--port", port)
    assert (command.returncode, command.stdout) == (1, "")
    assert command.stderr.startswith(
        f"What runs at http://127.0.0.1:{port} did not answer like a meeting: "
    )


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("status", "This command is broken: expected value"),
        ('{"command": "dance"}', "This command is broken: unknown variant `dance`"),
        (
            '{"command": "status", "node": "notes"}',
            "This command is broken: unknown field `node`",
        ),
    ],
)
def test_the_kernel_refuses_a_broken_command(
    start_meeting: StartMeeting, body: str, reason: str
) -> None:
    code, text = start_meeting(EXAMPLE).post_command(body)
    reply = json.loads(text)
    assert (code, reply["ok"]) == (400, False)
    assert reply["message"].startswith(reason)


def test_the_kernel_refuses_a_command_from_a_browser_page(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    code, _ = meeting.post_command(
        '{"command": "status"}', Origin="https://example.org"
    )
    assert code == 403
