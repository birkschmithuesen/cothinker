from asyncio import Future, TaskGroup, sleep
from contextlib import suppress
from datetime import datetime
from socket import create_server, socket
from typing import Never

from websockets.exceptions import ConnectionClosed

from old_ui_adapter.kernel_connection import KernelConnection, stay_connected
from old_ui_adapter.messages import Entry, Meeting, Snapshot
from old_ui_adapter.old_server import run_old_server
from old_ui_adapter.pages import serve_pages
from old_ui_adapter.reports import end
from old_ui_adapter.settings import Settings
from old_ui_adapter.shown_meeting import SPEECH_LAYER, ShownMeeting

SECONDS_BETWEEN_READS = 0.1


class Adapter:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._shown = Future[ShownMeeting]()
        self._kernel: KernelConnection | None = None

    async def run(self) -> None:
        old_repository = self._settings.old_repository
        pages = listen(self._settings.port)
        async with TaskGroup() as tasks:
            tasks.create_task(stay_connected(self._settings.kernel, self._follow))
            meeting = await self._shown
            tasks.create_task(self._handle_actions(meeting))
            old_server = listen()
            tasks.create_task(serve_pages(pages, address(old_server), old_repository))
            tasks.create_task(run_old_server(old_repository, meeting, old_server))
            print_addresses(address(pages))

    async def _follow(self, kernel: KernelConnection) -> Never:
        message = await kernel.receive()
        assert message["type"] == "meeting"
        meeting = self._meeting_of(message)
        speech = await kernel.watch(SPEECH_LAYER)
        utterances = await kernel.watch(self._settings.transcript_node)
        chat = await kernel.watch(self._settings.chat_node)
        meeting.reload(speech, utterances, chat, await older_entries(kernel, chat))
        if not self._shown.done():
            self._shown.set_result(meeting)
        self._kernel = kernel
        try:
            while True:
                meeting.take(await kernel.receive())
        finally:
            self._kernel = None

    async def _handle_actions(self, meeting: ShownMeeting) -> Never:
        while True:
            if meeting.actions.read():
                meeting.show()
            if self._kernel and not meeting.chat_is_starting:
                with suppress(ConnectionClosed):
                    await meeting.actions.ask(self._kernel, self._settings.chat_node)
            await sleep(SECONDS_BETWEEN_READS)

    def _meeting_of(self, message: Meeting) -> ShownMeeting:
        id_ = message["id"]
        if not self._shown.done():
            started_at = datetime.fromisoformat(message["started_at"])
            return ShownMeeting(self._settings, id_, started_at)
        shown = self._shown.result()
        if shown.id != id_:
            end(
                f"The kernel runs another meeting now: {id_}. "
                "Start the adapter again to show it."
            )
        return shown


async def older_entries(kernel: KernelConnection, newest: Snapshot) -> list[Entry]:
    older: list[Entry] = []
    oldest, more = newest["entries"], newest["more"]
    while more:
        page = await kernel.page(newest["node"], before=oldest[0]["entry"])
        older = page["entries"] + older
        oldest, more = page["entries"], page["more"]
    return older


def listen(port: int = 0) -> socket:
    try:
        return create_server(("127.0.0.1", port))
    except OSError as error:
        end(f"Port {port} can't be used: {error}")


def address(listener: socket) -> str:
    return f"http://127.0.0.1:{listener.getsockname()[1]}"


def print_addresses(pages: str) -> None:
    print(f"Meet Dev: {pages}/meet-dev/")
    print(f"Meeting chat: {pages}/chat/")
    print(f"Room display: {pages}/room/", flush=True)


async def run(settings: Settings) -> None:
    await Adapter(settings).run()
