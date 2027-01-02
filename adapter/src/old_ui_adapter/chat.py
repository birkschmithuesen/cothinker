from datetime import datetime, timedelta
from typing import Annotated, Literal, TypedDict

from pydantic import Field, TypeAdapter

from old_ui_adapter.messages import Entry, Question
from old_ui_adapter.old_state import ChatMessage, ChatState, old_time

MESSAGES_SHOWN = 50


class SpokenQuestion(TypedDict):
    asked: Literal["spoken"]


class TypedQuestion(Question):
    asked: Literal["typed"]


class Answer(TypedDict):
    in_reply_to: str
    text: str


type AskedQuestion = Annotated[
    SpokenQuestion | TypedQuestion, Field(discriminator="asked")
]

question_of = TypeAdapter[AskedQuestion](AskedQuestion)
answer_of = TypeAdapter(Answer)


class Chat:
    def __init__(self, started_at: datetime) -> None:
        self._started_at = started_at
        self._messages: dict[str, ChatMessage] = {}
        self._typed: dict[str, str] = {}
        self._spoken: set[str] = set()
        self._call_answer = ""

    def show_question(self, question: Question, at: datetime) -> None:
        id_ = question["reference"]
        self._messages.setdefault(
            id_,
            {
                "id": id_,
                "role": "participant",
                "name": question["name"],
                "text": question["text"],
                "at": old_time(at),
                "reply_to": None,
                "status": "pending",
            },
        )

    def show_as_failed(self, question: str) -> None:
        self._messages[question]["status"] = "failed"

    def add(self, entry: Entry) -> None:
        output, status = entry["from"]["output"], entry["status"]
        moment = self._started_at + timedelta(seconds=entry["time"])
        if output == "question" and status == "final":
            question = question_of.validate_python(entry["content"])
            self._take_question(entry["id"], question, moment)
        elif output == "answer":
            answer = answer_of.validate_python(entry["content"])
            if status == "final":
                self._take_answer(answer, moment)
            else:
                self._take_unfinished_answer(answer, status)

    def shown(self, *, broken: bool) -> ChatState:
        messages = list(self._messages.values())[-MESSAGES_SHOWN:]
        if broken:
            messages = [as_unavailable(message) for message in messages]
        return {"chat": {"messages": messages}, "call_answer": self._call_answer}

    def _take_question(
        self, id_: str, question: AskedQuestion, moment: datetime
    ) -> None:
        if question["asked"] == "spoken":
            self._spoken.add(id_)
            return
        self._typed[id_] = question["reference"]
        self.show_question(question, moment)
        message = self._messages[question["reference"]]
        if message["status"] == "failed":
            message["status"] = "pending"

    def _take_answer(self, answer: Answer, moment: datetime) -> None:
        if answer["in_reply_to"] in self._spoken:
            self._call_answer = answer["text"]
        elif question := self._typed.get(answer["in_reply_to"]):
            self._messages[question]["status"] = "answered"
            id_ = f"agent-{question}"
            self._messages.setdefault(
                id_,
                {
                    "id": id_,
                    "role": "agent",
                    "name": "",
                    "text": answer["text"],
                    "at": old_time(moment),
                    "reply_to": question,
                    "status": "answered",
                },
            )

    def _take_unfinished_answer(
        self, answer: Answer, status: Literal["open", "cut"]
    ) -> None:
        if question := self._typed.get(answer["in_reply_to"]):
            message = self._messages[question]
            message["status"] = "failed" if status == "cut" else "pending"


def as_unavailable(message: ChatMessage) -> ChatMessage:
    if message["status"] == "answered":
        return message
    return {**message, "status": "unavailable"}
