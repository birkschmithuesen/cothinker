from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import ConfigDict, Field, TypeAdapter

STRICT = ConfigDict(extra="forbid", strict=True)

type Status = Literal["open", "final", "cut"]


class Source(TypedDict):
    node: str
    output: str


class Utterance(TypedDict):
    text: str


class Question(TypedDict):
    text: str
    asked: Literal["spoken", "typed"]
    name: NotRequired[str]
    reference: NotRequired[str]


class Answer(TypedDict):
    in_reply_to: str
    text: str


class WaitingQuestion(TypedDict):
    id: str
    item: str
    text: str
    due: float


class State(TypedDict):
    waiting: list[WaitingQuestion]


class Configuration(TypedDict):
    pass


class Start(TypedDict):
    type: Literal["start"]
    protocol: int
    node: str
    configuration: Configuration
    next_output: int
    state: State | None
    continued: bool
    time: float


Input = TypedDict(
    "Input",
    {
        "type": Literal["input"],
        "entry": int,
        "input": Literal["utterance"],
        "id": str,
        "time": float,
        "from": Source,
        "item": str,
        "status": Status,
        "content": Utterance,
    },
)


class Ask(TypedDict):
    text: str
    name: str
    reference: str


class Call(TypedDict):
    type: Literal["call"]
    function: Literal["ask"]
    argument: Ask
    time: float


class Rejected(TypedDict):
    type: Literal["rejected"]
    what: Literal["output", "state"]
    number: int | None
    reason: str


class Time(TypedDict):
    type: Literal["time"]
    time: float


class Ended(TypedDict):
    type: Literal["ended"]


class Stop(TypedDict):
    type: Literal["stop"]


type ToPlugin = Annotated[
    Start | Input | Call | Rejected | Time | Ended | Stop,
    Field(discriminator="type"),
]

to_plugin = TypeAdapter[ToPlugin](ToPlugin, config=STRICT)


class Ready(TypedDict):
    type: Literal["ready"]
    plugin: str
    version: str
    protocol: int


class Output(TypedDict):
    type: Literal["output"]
    number: int
    output: Literal["question", "answer"]
    item: str
    status: Literal["final"]
    content: Question | Answer


class NewState(TypedDict):
    type: Literal["state"]
    state: State


class Done(TypedDict):
    type: Literal["done"]
    input: Literal["utterance"]
    entry: int
    state: State


type FromPlugin = Ready | Output | NewState | Done
