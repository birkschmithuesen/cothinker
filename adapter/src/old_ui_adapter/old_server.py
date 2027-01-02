import os
import sys
from asyncio.subprocess import PIPE, create_subprocess_exec
from pathlib import Path
from socket import socket
from typing import Never

from old_ui_adapter import old_server_program
from old_ui_adapter.reports import end
from old_ui_adapter.shown_meeting import ShownMeeting


async def run_old_server(
    old_repository: Path, meeting: ShownMeeting, listener: socket
) -> Never:
    with listener:
        server = await create_subprocess_exec(
            sys.executable,
            "-m",
            old_server_program.__name__,
            str(listener.fileno()),
            meeting.folder,
            meeting.spool,
            cwd=old_repository,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            pass_fds=[listener.fileno()],
            process_group=0,
            stdin=PIPE,
        )
    end(f"The old contract server ended with exit code {await server.wait()}")
