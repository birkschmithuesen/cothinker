import json
from datetime import datetime
from pathlib import Path
from typing import Literal, TypedDict

from old_ui_adapter.files import replace_file


class Line(TypedDict):
    speaker: str
    started_at: str
    text: str


class LiveLine(Line):
    turn_id: str


class TranscriptState(TypedDict):
    transcript_recent: list[Line]
    transcript_partial: LiveLine | None


class ChatMessage(TypedDict):
    id: str
    role: Literal["participant", "agent"]
    name: str
    text: str
    at: str
    reply_to: str | None
    status: Literal["pending", "answered", "failed", "unavailable"]


class ChatThread(TypedDict):
    messages: list[ChatMessage]


class ChatState(TypedDict):
    chat: ChatThread
    call_answer: str


class OldState(TranscriptState, ChatState):
    pass


NEUTRAL = {
    "version": 2,
    "mirror": "",
    "main": {"id": "", "markdown": "", "set_at": ""},
    "parked": 0,
    "age_visible_after_s": 20,
    "follow_up_after_s": 120,
}


def old_time(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def write_old_state(folder: Path, state: OldState) -> None:
    content = {**NEUTRAL, "updated": old_time(datetime.now().astimezone()), **state}
    replace_file(folder / "buehne.json", json.dumps(content))
