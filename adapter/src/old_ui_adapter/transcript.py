from collections import deque
from datetime import datetime, timedelta
from typing import TypedDict

from pydantic import TypeAdapter

from old_ui_adapter.messages import Entry
from old_ui_adapter.old_state import Line, LiveLine, TranscriptState, old_time

LINES_SHOWN = 10
NOT_WORKING: Line = {"speaker": "", "started_at": "", "text": "Not working right now"}


class Utterance(TypedDict):
    text: str
    t_start: float


utterance = TypeAdapter(Utterance)


class Transcript:
    def __init__(self, started_at: datetime) -> None:
        self._started_at = started_at
        self._finished: deque[Entry] = deque(maxlen=LINES_SHOWN)
        self._open: dict[str, Entry] = {}

    def add(self, entry: Entry) -> None:
        if entry["from"]["output"] != "utterance":
            return
        self._open.pop(entry["item"], None)
        if entry["status"] == "final":
            self._finished.append(entry)
        elif entry["status"] == "open":
            self._open[entry["item"]] = entry

    def shown(self, *, broken: bool) -> TranscriptState:
        lines = [self._line(entry) for entry in self._finished]
        if broken:
            return {
                "transcript_recent": [*lines, NOT_WORKING][-LINES_SHOWN:],
                "transcript_partial": None,
            }
        newest = next(reversed(self._open.values()), None)
        return {
            "transcript_recent": lines,
            "transcript_partial": newest and self._live_line(newest),
        }

    def _live_line(self, entry: Entry) -> LiveLine:
        return {"turn_id": entry["item"], **self._line(entry)}

    def _line(self, entry: Entry) -> Line:
        said = utterance.validate_python(entry["content"])
        moment = self._started_at + timedelta(seconds=said["t_start"])
        return {"speaker": "", "started_at": old_time(moment), "text": said["text"]}
