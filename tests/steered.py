import json
import socket
from collections.abc import Iterable
from contextlib import ExitStack
from functools import cached_property
from typing import Any, NamedTuple

from tests.client import Client
from tests.invented_plugins import program
from tests.invented_setup import Json, fields, output, plugin
from tests.meeting import Meeting
from tests.patience import PATIENCE

UTTERANCE = output()
RECEIVED = output(fields({"message": {"type": "string"}}), name="received")


class Running(NamedTuple):
    connection: socket.socket
    start: Json


class Steered:
    def __init__(
        self,
        *,
        outputs: Iterable[Json] = (UTTERANCE,),
        ready: str = "at once",
        **definition: Any,
    ) -> None:
        self._opened = ExitStack()
        self._waiting = self._opened.enter_context(
            socket.create_server(("127.0.0.1", 0))
        )
        self._waiting.settimeout(PATIENCE)
        port = self._waiting.getsockname()[1]
        self.definition = plugin(
            command=program("steered", str(port), ready),
            outputs=[*outputs, RECEIVED],
            **definition,
        )

    def send(self, type_: str, **fields: Any) -> None:
        order = json.dumps({"type": type_, **fields})
        self._running.connection.sendall(f"{order}\n".encode())

    def say(self, item: str, status: str, **content: Any) -> None:
        self.send(
            "output", output="utterance", item=item, status=status, content=content
        )

    def get_ready(self) -> None:
        self.send("ready", plugin="example/steered", version="1.0.0", protocol=1)

    def crash(self, how: str = "exit") -> None:
        self.send(how)
        del self._running

    def expect_a_new_start(self) -> None:
        assert self._running
        del self._running

    def crash_until_it_has_failed(self) -> None:
        for _ in range(4):
            self.crash()

    @property
    def start(self) -> Json:
        return self._running.start

    def close(self) -> None:
        self._opened.close()

    @cached_property
    def _running(self) -> Running:
        connection, _ = self._waiting.accept()
        self._opened.enter_context(connection)
        connection.settimeout(PATIENCE)
        with connection.makefile() as from_program:
            return Running(connection, start=json.loads(from_program.readline()))


def watch(meeting: Meeting, *nodes: str) -> Client:
    client = meeting.watch(*nodes)
    client.wait_for(lambda: all(client.newest("snapshot", node=node) for node in nodes))
    return client


def received(client: Client, node: str) -> list[Json]:
    return [
        json.loads(entry["content"]["message"])
        for entry in client.entries(node)
        if entry["from"]["output"] == "received"
    ]
