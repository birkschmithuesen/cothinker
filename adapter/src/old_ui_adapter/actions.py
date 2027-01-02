from collections import deque
from typing import NamedTuple

from old_ui_adapter.chat import Chat
from old_ui_adapter.kernel_connection import KernelConnection
from old_ui_adapter.messages import Question, Receipt
from old_ui_adapter.reports import report
from old_ui_adapter.spool import Message, NameChange, Spool

NAME_OF_THE_ANSWERER = "robo"


class Waiting(NamedTuple):
    line_end: int
    question: Question


class Actions:
    def __init__(self, spool: Spool, chat: Chat) -> None:
        self._spool = spool
        self._chat = chat
        self._names: dict[str, str] = {}
        self._waiting = deque[Waiting]()
        self._on_their_way: set[str] = set()

    def read(self) -> bool:
        actions = self._spool.new_actions()
        for end, action in actions:
            if action["kind"] == "edit":
                self._take_name(action)
            elif end <= self._spool.asked_up_to:
                continue
            elif action["kind"] == "message":
                self._take_message(end, action)
            else:
                report(f"Ignored: tap on {action['intent_id']}")
        return bool(actions)

    async def ask(self, kernel: KernelConnection, chat_node: str) -> None:
        while self._waiting:
            line_end, question = self._waiting.popleft()
            self._spool.save_as_asked(line_end)
            self._on_their_way.add(question["reference"])
            await kernel.send(
                {
                    "type": "call",
                    "call": question["reference"],
                    "node": chat_node,
                    "function": "ask",
                    "argument": question,
                }
            )

    def take_receipt(self, receipt: Receipt) -> None:
        self._on_their_way.discard(receipt["call"])
        if not receipt["delivered"]:
            report(f"The kernel refused a question: {receipt['reason']}")
            self._chat.show_as_failed(receipt["call"])

    def give_up_questions_without_receipt(self) -> None:
        while self._on_their_way:
            self._chat.show_as_failed(self._on_their_way.pop())

    def _take_message(self, line_end: int, message: Message) -> None:
        person, at = message["person"], message["at"]
        question: Question = {
            "text": message["payload"]["text"],
            "name": self._names.get(person, ""),
            "reference": f"{person}-{round(at.timestamp() * 1000)}",
        }
        self._chat.show_question(question, at.astimezone())
        self._waiting.append(Waiting(line_end, question))

    def _take_name(self, change: NameChange) -> None:
        name = " ".join(change["payload"]["name"].replace("*", "").split())
        if name and name.casefold() != NAME_OF_THE_ANSWERER:
            self._names[change["person"]] = name
