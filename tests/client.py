import json
import time
from collections.abc import Callable
from contextlib import ExitStack, suppress
from typing import Any

from websockets.sync.client import connect

from tests.invented_setup import Json
from tests.patience import PATIENCE


class Client:
    def __init__(self, address: str) -> None:
        self.messages: list[Json] = []
        self._opened = ExitStack()
        self._connection = self._opened.enter_context(
            connect(
                address.replace("http", "ws", 1) + "/ws", proxy=None, max_queue=None
            )
        )

    def send(self, type_: str, **fields: Any) -> None:
        self._connection.send(json.dumps({"type": type_, **fields}))

    def receive(self, patience: float = PATIENCE) -> Json:
        message: Json = json.loads(self._connection.recv(max(0, patience)))
        self.messages.append(message)
        return message

    def wait_for(
        self, condition: Callable[[], bool], patience: float = PATIENCE
    ) -> None:
        deadline = time.monotonic() + patience
        while not condition():
            try:
                self.receive(deadline - time.monotonic())
            except TimeoutError:
                raise AssertionError(f"waited in vain, got {self.messages}") from None

    def listen(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        with suppress(TimeoutError):
            while True:
                self.receive(deadline - time.monotonic())

    def newest(self, type_: str, **fields: Any) -> Json | None:
        wanted = {"type": type_, **fields}.items()
        return next(
            (
                message
                for message in reversed(self.messages)
                if wanted <= message.items()
            ),
            None,
        )

    def state(self, node: str) -> Json | None:
        return next(
            (
                message["state"]
                for message in reversed(self.messages)
                if message.get("node") == node and "state" in message
            ),
            None,
        )

    def status(self, node: str) -> str | None:
        return next(
            (
                message["status"]
                for message in reversed(self.messages)
                if message.get("node") == node and "status" in message
            ),
            None,
        )

    def entries(self, node: str | None = None) -> list[Json]:
        entries: dict[int, Json] = {}
        for message in self.messages:
            if message["type"] == "output":
                entries[message["entry"]["entry"]] = message["entry"]
            for entry in message.get("entries", []):
                entries[entry["entry"]] = entry
        return [
            entry
            for _, entry in sorted(entries.items())
            if node in (None, entry["from"]["node"])
        ]

    def items(self, node: str) -> list[str]:
        return [entry["item"] for entry in self.entries(node)]

    def close(self) -> None:
        self._opened.close()
