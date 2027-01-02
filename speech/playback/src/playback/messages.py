from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import ConfigDict, Field, TypeAdapter

STRICT = ConfigDict(extra="forbid", strict=True)


class Configuration(TypedDict):
    file: str


class State(TypedDict):
    last_line: int
    paused_for: float
    paused_at: NotRequired[float]


class Start(TypedDict):
    type: Literal["start"]
    protocol: int
    node: str
    configuration: Configuration
    next_output: int
    state: State | None
    continued: bool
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


type FromKernel = Annotated[
    Start | Rejected | Time | Ended | Stop | Pause | Resume,
    Field(discriminator="type"),
]

from_kernel = TypeAdapter[FromKernel](FromKernel, config=STRICT)


class Ready(TypedDict):
    type: Literal["ready"]
    plugin: str
    version: str
    protocol: int


class UtteranceContent(TypedDict):
    text: str
    t_start: float
    t_end: float
    language: NotRequired[Literal["de", "en"]]
    continues: NotRequired[str]


class Output(TypedDict):
    type: Literal["output"]
    number: int
    output: Literal["utterance"]
    item: str
    status: Literal["final"]
    content: UtteranceContent


class NewState(TypedDict):
    type: Literal["state"]
    state: State


type ToKernel = Ready | Output | NewState
