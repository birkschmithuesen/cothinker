from typing import Annotated, Literal, TypedDict

from pydantic import ConfigDict, Field, JsonValue, TypeAdapter

STRICT = ConfigDict(extra="forbid", strict=True)

type Status = Literal["open", "final", "cut"]
type NodeStatus = Literal["starting", "running", "failed"]


class Source(TypedDict):
    node: str
    output: str


Entry = TypedDict(
    "Entry",
    {
        "entry": int,
        "id": str,
        "time": float,
        "from": Source,
        "item": str,
        "status": Status,
        "content": JsonValue,
    },
)


class Meeting(TypedDict):
    type: Literal["meeting"]
    id: str
    started_at: str
    status: Literal["running", "paused", "ended"]
    listening: bool


class Snapshot(TypedDict):
    type: Literal["snapshot"]
    node: str
    status: NodeStatus
    state: JsonValue
    entries: list[Entry]
    more: bool


class Outputs(TypedDict):
    type: Literal["outputs"]
    node: str
    entries: list[Entry]
    more: bool


class Output(TypedDict):
    type: Literal["output"]
    node: str
    entry: Entry


class NewState(TypedDict):
    type: Literal["state"]
    node: str
    state: JsonValue


class NewStatus(TypedDict):
    type: Literal["status"]
    node: str
    status: NodeStatus


class Receipt(TypedDict):
    type: Literal["receipt"]
    call: str
    delivered: bool
    reason: str | None


type FromKernel = Annotated[
    Meeting | Snapshot | Outputs | Output | NewState | NewStatus | Receipt,
    Field(discriminator="type"),
]

from_kernel = TypeAdapter[FromKernel](FromKernel, config=STRICT)


class Watch(TypedDict):
    type: Literal["watch"]
    node: str


class Page(TypedDict):
    type: Literal["page"]
    node: str
    before: int


class Question(TypedDict):
    text: str
    name: str
    reference: str


class Call(TypedDict):
    type: Literal["call"]
    call: str
    node: str
    function: Literal["ask"]
    argument: Question


type ToKernel = Watch | Page | Call
