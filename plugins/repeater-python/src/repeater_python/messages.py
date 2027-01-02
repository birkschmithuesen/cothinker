from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import ConfigDict, Field, JsonValue, TypeAdapter

STRICT = ConfigDict(extra="forbid", strict=True)

type Status = Literal["open", "final", "cut"]


class Source(TypedDict):
    node: str
    output: str


class Start(TypedDict):
    type: Literal["start"]
    protocol: int
    node: str
    configuration: JsonValue
    next_output: int
    state: JsonValue
    continued: bool
    time: float


Input = TypedDict(
    "Input",
    {
        "type": Literal["input"],
        "entry": int,
        "input": str,
        "id": str,
        "time": float,
        "from": Source,
        "item": str,
        "status": Status,
        "content": JsonValue,
    },
)


class Call(TypedDict):
    type: Literal["call"]
    function: str
    argument: JsonValue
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


class Pause(TypedDict):
    type: Literal["pause"]
    time: float


class Resume(TypedDict):
    type: Literal["resume"]
    time: float


type ToPlugin = Annotated[
    Start | Input | Call | Rejected | Time | Ended | Stop | Pause | Resume,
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
    output: str
    item: str
    status: Status
    content: JsonValue


class State(TypedDict):
    type: Literal["state"]
    state: JsonValue


class Done(TypedDict):
    type: Literal["done"]
    input: str
    entry: int
    state: NotRequired[JsonValue]


type FromPlugin = Annotated[Ready | Output | State | Done, Field(discriminator="type")]

from_plugin = TypeAdapter[FromPlugin](FromPlugin, config=STRICT)
