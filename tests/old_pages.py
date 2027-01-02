import json
import subprocess
import sys
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx

from tests.fake_plugins import fake_answerer_in
from tests.invented_plugins import REPEATER
from tests.invented_setup import Json, node, setup, wire, write_setup
from tests.kernel import ROOT
from tests.patience import PATIENCE, look_until
from tests.steered import Steered

OLD_REPOSITORY = ROOT / "reference" / "cothinker"


def steered_setup(
    folder: Path, speech: Steered, transcript: Steered | None = None
) -> Path:
    content = setup(
        nodes=[
            node("transcript", plugin="transcript" if transcript else str(REPEATER)),
            node("chat", plugin=str(fake_answerer_in("python"))),
        ],
        wires=[
            wire(to=("transcript", "utterance")),
            wire(from_=("transcript", "utterance"), to=("chat", "utterance")),
        ],
    )
    steered = {"transcript": transcript.definition} if transcript else {}
    return write_setup(folder, content, speech=speech.definition, **steered)


def adapter(settings: Path) -> list[str | Path]:
    return [sys.executable, "-m", "old_ui_adapter", settings]


def write_settings(folder: Path, **changes: Any) -> Path:
    settings = folder / "settings.json"
    content = {
        "kernel": "http://127.0.0.1:4700",
        "transcript_node": "transcript",
        "chat_node": "chat",
        "port": 0,
        "old_repository": str(OLD_REPOSITORY),
        "data": "old-pages",
        **changes,
    }
    settings.write_text(json.dumps(content))
    return settings


class OldPages:
    def __init__(self, folder: Path, kernel: str) -> None:
        self.adapter = subprocess.Popen(
            adapter(write_settings(folder, kernel=kernel)),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert self.adapter.stdout
        line = self.adapter.stdout.readline()
        assert line.startswith("Meet Dev: "), self.adapter.communicate()
        self.address = line.removeprefix("Meet Dev: ").removesuffix("/meet-dev/\n")
        self.browser = httpx.Client(
            base_url=self.address, timeout=PATIENCE, trust_env=False
        )

    @contextmanager
    def events(self) -> Generator[Iterator[Json]]:
        with self.browser.stream("GET", "/events") as stream:
            yield (
                json.loads(line.removeprefix("data: "))
                for line in stream.raise_for_status().iter_lines()
                if line.startswith("data: ")
            )

    def snapshot(self) -> Json:
        return self.browser.get("/snapshot").raise_for_status().json()

    def wait_for(self, condition: Callable[[Json], bool]) -> Json:
        return look_until(self.snapshot, condition)

    def kill_adapter(self) -> str:
        self.adapter.kill()
        return self.wait_until_all_processes_are_gone()

    def wait_until_all_processes_are_gone(self) -> str:
        _, errors = self.adapter.communicate(timeout=PATIENCE)
        return errors

    def close(self) -> None:
        self.browser.close()
        print(self.kill_adapter(), file=sys.stderr)


def texts(snapshot: Json) -> list[str]:
    return [line["text"] for line in snapshot["transcript_recent"]]


def live(snapshot: Json) -> str | None:
    partial = snapshot["transcript_partial"]
    return partial and partial["text"]
