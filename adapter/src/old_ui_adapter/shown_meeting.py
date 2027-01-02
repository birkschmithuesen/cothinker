from collections.abc import Iterable
from datetime import datetime

from old_ui_adapter.actions import Actions
from old_ui_adapter.chat import Chat
from old_ui_adapter.messages import Entry, FromKernel, NodeStatus, Snapshot
from old_ui_adapter.old_state import OldState, write_old_state
from old_ui_adapter.settings import Settings
from old_ui_adapter.spool import Spool
from old_ui_adapter.transcript import Transcript

SPEECH_LAYER = "speech"


class ShownMeeting:
    def __init__(self, settings: Settings, id_: str, started_at: datetime) -> None:
        self.id = id_
        self.folder = settings.data / "sessions" / id_
        self.spool = settings.data / "spool"
        self.folder.mkdir(parents=True, exist_ok=True)
        self._transcript_node = settings.transcript_node
        self._chat_node = settings.chat_node
        self._started_at = started_at
        self._statuses: dict[str, NodeStatus] = {}
        self._transcript = Transcript(started_at)
        self._chat = Chat(started_at)
        self.actions = Actions(
            Spool(self.spool / id_ / "actions.jsonl", self.folder / "asked-up-to"),
            self._chat,
        )

    @property
    def chat_is_starting(self) -> bool:
        return self._statuses.get(self._chat_node) == "starting"

    def reload(
        self,
        speech: Snapshot,
        utterances: Snapshot,
        chat: Snapshot,
        older_chat: Iterable[Entry],
    ) -> None:
        self._transcript = Transcript(self._started_at)
        for entry in utterances["entries"]:
            self._transcript.add(entry)
        self.actions.give_up_questions_without_receipt()
        for entry in (*older_chat, *chat["entries"]):
            self._chat.add(entry)
        for snapshot in (speech, utterances, chat):
            self._statuses[snapshot["node"]] = snapshot["status"]
        self.show()

    def take(self, message: FromKernel) -> None:
        match message["type"]:
            case "receipt":
                self.actions.take_receipt(message)
            case "status":
                self._statuses[message["node"]] = message["status"]
            case "output" if message["node"] == self._transcript_node:
                self._transcript.add(message["entry"])
            case "output" if message["node"] == self._chat_node:
                self._chat.add(message["entry"])
            case _:
                return
        self.show()

    def show(self) -> None:
        state: OldState = {
            **self._transcript.shown(
                broken=self._has_failed(SPEECH_LAYER, self._transcript_node)
            ),
            **self._chat.shown(broken=self._has_failed(self._chat_node)),
        }
        write_old_state(self.folder, state)

    def _has_failed(self, *nodes: str) -> bool:
        return any(self._statuses.get(node) == "failed" for node in nodes)
