from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal, NamedTuple, TypedDict

from pydantic import Field, TypeAdapter, ValidationError

from old_ui_adapter.files import replace_file
from old_ui_adapter.reports import report


class Text(TypedDict):
    text: str


class Name(TypedDict):
    name: str


class Message(TypedDict):
    kind: Literal["message"]
    at: datetime
    person: str
    payload: Text


class NameChange(TypedDict):
    kind: Literal["edit"]
    person: str
    payload: Name


class Tap(TypedDict):
    kind: Literal["tap"]
    intent_id: str


type Action = Annotated[Message | NameChange | Tap, Field(discriminator="kind")]

action_of = TypeAdapter[Action](Action)


class SpooledAction(NamedTuple):
    end: int
    action: Action


class Spool:
    def __init__(self, actions: Path, position: Path) -> None:
        self._actions = actions
        self._position = position
        self._read_up_to = 0
        self.asked_up_to = int(position.read_text()) if position.exists() else 0

    def new_actions(self) -> list[SpooledAction]:
        if not self._actions.exists():
            return []
        actions: list[SpooledAction] = []
        with self._actions.open("rb") as file:
            file.seek(self._read_up_to)
            for line in file:
                if not line.endswith(b"\n"):
                    break
                self._read_up_to += len(line)
                try:
                    action = action_of.validate_json(line)
                except ValidationError:
                    report(f"Skipped a broken action before byte {self._read_up_to}")
                else:
                    actions.append(SpooledAction(self._read_up_to, action))
        return actions

    def save_as_asked(self, up_to: int) -> None:
        replace_file(self._position, str(up_to))
