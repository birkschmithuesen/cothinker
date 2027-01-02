import json
from itertools import count
from pathlib import Path
from typing import Any

import httpx

from tests.client import Client
from tests.fake_plugins import example_in, fake_answerer_in
from tests.invented_plugins import outputs_of
from tests.invented_setup import Json, input_, write_plugin
from tests.meeting import Meeting
from tests.patience import PATIENCE, look_until
from tests.steered import Steered, received

TOO_FAST = 429
FAKE_ANSWERER = fake_answerer_in("python")
OUTPUTS = outputs_of(FAKE_ANSWERER)
FUNCTIONS: list[Json] = json.loads((FAKE_ANSWERER / "plugin.json").read_text())[
    "functions"
]
CHAT: Json = {"inputs": [input_()], "outputs": OUTPUTS, "functions": FUNCTIONS}


def example_with_chat(folder: Path, chat: Steered) -> Path:
    file = example_in(folder, repeater="python", fake_answerer="python")
    write_plugin(folder / "chat", chat.definition)
    setup = json.loads(file.read_text())
    [node] = [node for node in setup["nodes"] if node["id"] == "chat"]
    node["plugin"] = "chat"
    file.write_text(json.dumps(setup))
    return file


class SteeredAnswers:
    def __init__(self, chat: Steered) -> None:
        self._chat = chat
        self._numbers = count(100, 100)

    def write_down(self, text: str, **question: str) -> str:
        number = next(self._numbers)
        content = {"text": text, **question}
        self._send(number, "question", f"q-{number}", "final", content)
        return f"chat:{number}"

    def answer(self, question: str, text: str, status: str = "final") -> None:
        content = {"in_reply_to": question, "text": text}
        self._send(next(self._numbers), "answer", f"a-{question}", status, content)

    def _send(
        self, number: int, output: str, item: str, status: str, content: Json
    ) -> None:
        self._chat.send(
            "output",
            number=number,
            output=output,
            item=item,
            status=status,
            content=content,
        )


class Person:
    def __init__(self) -> None:
        self._cookies = httpx.Cookies()

    def ask(self, address: str, text: str) -> None:
        self.act(address, kind="message", intent_id="chat:room", text=text)

    def set_name(self, address: str, name: str) -> None:
        self.act(address, kind="edit", intent_id="participant:name", text=name)

    def act(self, address: str, **action: Any) -> None:
        with httpx.Client(
            cookies=self._cookies, timeout=PATIENCE, trust_env=False
        ) as browser:
            answer = look_until(
                lambda: browser.post(f"{address}/actions", json=action),
                lambda answer: answer.status_code != TOO_FAST,
            )
            assert answer.raise_for_status().json()["mode"] == "live"
            self._cookies = browser.cookies


def messages(snapshot: Json) -> list[Json]:
    return snapshot["chat"]["messages"]


def shown(snapshot: Json) -> list[tuple[str, str]]:
    return [(message["text"], message["status"]) for message in messages(snapshot)]


def questions_received(client: Client) -> list[str]:
    return [
        message["argument"]["text"]
        for message in received(client, "chat")
        if message["type"] == "call"
    ]


def asked(meeting: Meeting) -> list[str]:
    return [
        record["argument"]["text"]
        for record in meeting.log()
        if record["type"] == "call"
    ]
