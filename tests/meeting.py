import json
import subprocess
import sys
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from typing import IO

from tests.client import Client
from tests.invented_setup import Json
from tests.kernel import KERNEL, cothinker
from tests.patience import PATIENCE


class Meeting:
    def __init__(self, data: Path, *command: str | Path, port: int = 0) -> None:
        self._clients: list[Client] = []
        self.kernel = subprocess.Popen(
            [KERNEL, *command, "--data", data, "--port", str(port)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert self.kernel.stdout and self.kernel.stderr
        self._output = self.kernel.stdout
        self._errors: list[str] = []
        self._errors_reader = Thread(
            target=self._collect_errors, args=[self.kernel.stderr], daemon=True
        )
        self._errors_reader.start()
        self.id = self._printed("Meeting ID: ")
        self.address = self._printed("Address: ")
        self.folder = data / self.id

    def connect(self) -> Client:
        client = Client(self.address)
        self._clients.append(client)
        return client

    def watch(self, *nodes: str) -> Client:
        client = self.connect()
        for node in nodes:
            client.send("watch", node=node)
        return client

    def command(self, *words: str) -> subprocess.CompletedProcess[str]:
        port = self.address.rpartition(":")[2]
        return cothinker(*words, "--port", port)

    def post_command(self, body: str, **headers: str) -> tuple[int, str]:
        with closing(HTTPConnection(self.address.removeprefix("http://"))) as http:
            http.request("POST", "/command", body, headers)
            reply = http.getresponse()
            return reply.status, reply.read().decode()

    def unread(self, node: str) -> int:
        _, reply = self.post_command('{"command": "status"}')
        nodes: list[Json] = json.loads(reply)["data"]["nodes"]
        return next(shown["unread"] for shown in nodes if shown["node"] == node)

    def log(self) -> list[Json]:
        text = (self.folder / "log.jsonl").read_text()
        return [json.loads(line) for line in text.splitlines()]

    def saved(self, node: str) -> Json:
        return json.loads((self.folder / "nodes" / f"{node}.json").read_text())

    def kill_kernel(self) -> None:
        self.kernel.kill()
        self.kernel.wait()
        self._output.close()

    def wait_until_all_programs_are_gone(self) -> None:
        self._errors_reader.join(PATIENCE)
        assert not self._errors_reader.is_alive(), "a program outlived the kernel"

    @property
    def errors(self) -> str:
        return "".join(self._errors)

    def close(self) -> None:
        for client in self._clients:
            client.close()
        self.kill_kernel()
        self.wait_until_all_programs_are_gone()
        print(self.errors, file=sys.stderr)

    def _printed(self, label: str) -> str:
        line = self._output.readline()
        if not line.startswith(label):
            self.close()
            raise AssertionError(f"expected {label!r}, got {line!r}: {self.errors}")
        return line.removeprefix(label).strip()

    def _collect_errors(self, errors: IO[str]) -> None:
        with errors:
            self._errors.extend(errors)
