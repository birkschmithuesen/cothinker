import json
import re
import subprocess
from contextlib import closing
from pathlib import Path
from signal import SIGINT, SIGKILL, SIGTERM, Signals
from socket import create_server
from typing import Any
from urllib.parse import urljoin

import httpx
import pytest

from tests.conftest import OpenOldPages, StartMeeting, Steer
from tests.example_meeting import EXAMPLE
from tests.invented_plugins import PLAYBACK, outputs_of
from tests.invented_setup import Json
from tests.old_pages import (
    OLD_REPOSITORY,
    OldPages,
    adapter,
    steered_setup,
    write_settings,
)
from tests.patience import PATIENCE
from tests.relay import Relay

LINK = re.compile(r"""(?:href|src|from|import|url)\s*[=(\s]\s*["']([\w./-]+)["']""")


def files_of(old_pages: OldPages, page: str) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    addresses = [page]
    while addresses:
        address = addresses.pop()
        if address not in files:
            answer = old_pages.browser.get(address).raise_for_status()
            files[address] = answer.content
            if answer.headers["content-type"].startswith("text/"):
                addresses += [
                    urljoin(address, link) for link in LINK.findall(answer.text)
                ]
    return files


@pytest.mark.parametrize(
    ("page", "folder"),
    [
        ("/meet-dev/", "meet_dev"),
        ("/chat/", "meeting_chat"),
        ("/room/", "room_display"),
    ],
)
def test_each_old_page_opens_with_its_unchanged_files_except_the_texts(
    start_meeting: StartMeeting,
    open_old_pages: OpenOldPages,
    page: str,
    folder: str,
) -> None:
    old_pages = open_old_pages(start_meeting(EXAMPLE).address)
    without_slash = old_pages.browser.get(page.removesuffix("/"), follow_redirects=True)
    assert without_slash.url.path == page
    files = files_of(old_pages, page)
    assert {f"{page}app.js", f"{page}texts.js", f"{page}style.css"} < set(files)
    assert any(address.endswith(".woff2") for address in files)
    changed = [
        address
        for address, content in files.items()
        if content != old_file(folder, address.removeprefix(page) or "index.html")
    ]
    assert changed == [f"{page}texts.js"]


def old_file(folder: str, name: str) -> bytes:
    return (OLD_REPOSITORY / "surfaces" / folder / name).read_bytes()


def texts_in(file: Path, content: bytes) -> dict[str, Any]:
    file.write_bytes(content)
    show = "const { TEXT } = await import(process.argv[1]);"
    command = ["node", "-e", f"{show} console.log(JSON.stringify(TEXT))", str(file)]
    return json.loads(subprocess.check_output(command, text=True))


@pytest.mark.parametrize(
    ("page", "folder"), [("/meet-dev/", "meet_dev"), ("/chat/", "meeting_chat")]
)
def test_the_chat_says_not_working_right_now_where_a_question_is_unavailable(
    start_meeting: StartMeeting,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
    page: str,
    folder: str,
) -> None:
    old_pages = open_old_pages(start_meeting(EXAMPLE).address)
    served = old_pages.browser.get(f"{page}texts.js").raise_for_status().content
    new = texts_in(tmp_path / "new.mjs", served)
    old = texts_in(tmp_path / "old.mjs", old_file(folder, "texts.js"))
    assert new["status"].pop("unavailable") == "Not working right now"
    del old["status"]["unavailable"]
    assert new == old


def test_the_room_display_says_not_built_yet_where_a_feature_is_missing(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages, tmp_path: Path
) -> None:
    old_pages = open_old_pages(start_meeting(EXAMPLE).address)
    served = old_pages.browser.get("/room/texts.js").raise_for_status().content
    new = texts_in(tmp_path / "new.mjs", served)
    old = texts_in(tmp_path / "old.mjs", old_file("room_display", "texts.js"))
    parts = new.pop("empty")
    assert parts.keys() == old.pop("empty").keys()
    assert new == old
    assert parts == {
        "live": "Nothing said yet.",
        "topics": "Not built yet",
        "results": "Not built yet",
        "queue": "Not built yet",
        "share": "Not built yet",
        "memory": "Not built yet",
        "results-decisions": "Not built yet",
        "results-tasks": "Not built yet",
        "results-questions": "Not built yet",
        "left-agenda": "Not built yet",
        "left-speaker": "Not built yet",
        "left-queue": "Not built yet",
    }


def test_open_pages_get_each_change_as_an_event(
    start_meeting: StartMeeting,
    steer: Steer,
    open_old_pages: OpenOldPages,
    tmp_path: Path,
) -> None:
    speech = steer(outputs=outputs_of(PLAYBACK))
    old_pages = open_old_pages(start_meeting(steered_setup(tmp_path, speech)).address)
    with old_pages.events() as meet_dev, old_pages.events() as room:
        speech.say("u-1", "final", text="Good morning.", t_start=1.0, t_end=2.0)
        for events in (meet_dev, room):
            lines = next(
                event["lines"]
                for event in events
                if event["kind"] == "transcript:recent"
            )
            assert [line["text"] for line in lines] == ["Good morning."]


def test_each_browser_acts_as_its_own_person(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages
) -> None:
    old_pages = open_old_pages(start_meeting(EXAMPLE).address)
    question = {"kind": "message", "intent_id": "chat:room", "text": "Who comes?"}

    def ask(person: str | None = None) -> httpx.Response:
        cookies = {"Cookie": f"cothinker_pid={person}"} if person else {}
        address = f"{old_pages.address}/actions"
        return httpx.post(
            address, json=question, headers=cookies, timeout=PATIENCE, trust_env=False
        )

    first, second = ask(), ask()
    assert (first.status_code, second.status_code) == (202, 202)
    persons = [answer.cookies["cothinker_pid"] for answer in (first, second)]
    assert persons[0] != persons[1]
    assert "cothinker_pid" not in ask(persons[0]).cookies


@pytest.mark.parametrize("signal", [SIGINT, SIGTERM, SIGKILL])
def test_nothing_stays_behind_when_the_adapter_ends_while_a_page_is_open(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages, signal: Signals
) -> None:
    before = changes_in_the_old_repository()
    old_pages = open_old_pages(start_meeting(EXAMPLE).address)
    with old_pages.events():
        old_pages.adapter.send_signal(signal)
        errors = old_pages.wait_until_all_processes_are_gone()
    assert "Traceback" not in errors
    assert changes_in_the_old_repository() == before


def changes_in_the_old_repository() -> str:
    command = ["git", "status", "--porcelain", "--ignored"]
    return subprocess.check_output(command, cwd=OLD_REPOSITORY, text=True)


def reason_for_the_end(settings: Path) -> str:
    ended = subprocess.run(
        adapter(settings), capture_output=True, text=True, timeout=30, check=False
    )
    assert ended.returncode == 1
    return ended.stderr


@pytest.mark.parametrize("setting", ["transcript_node", "chat_node"])
def test_ends_with_the_reason_when_the_setup_has_no_such_node(
    start_meeting: StartMeeting, tmp_path: Path, setting: str
) -> None:
    meeting = start_meeting(EXAMPLE)
    settings = write_settings(tmp_path, kernel=meeting.address, **{setting: "ghost"})
    reason = "The kernel refused the adapter: the setup has no plugin node ghost"
    assert reason_for_the_end(settings).splitlines()[-1] == reason


def test_ends_when_the_kernel_comes_back_with_another_meeting(
    start_meeting: StartMeeting, open_old_pages: OpenOldPages
) -> None:
    meeting, other = start_meeting(EXAMPLE), start_meeting(EXAMPLE)
    with closing(Relay(meeting.address)) as relay:
        old_pages = open_old_pages(relay.address)
        relay.cut()
        relay.restore(other.address)
        errors = old_pages.wait_until_all_processes_are_gone()
    assert errors.splitlines()[-1] == (
        f"The kernel runs another meeting now: {other.id}. "
        "Start the adapter again to show it."
    )


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"kernel": "127.0.0.1:4700"}, "The settings are wrong: "),
        ({"colour": "red"}, "The settings are wrong: "),
        ({"old_repository": "nowhere"}, "The old repository is not in "),
    ],
)
def test_refuses_wrong_settings(tmp_path: Path, changes: Json, reason: str) -> None:
    assert reason_for_the_end(write_settings(tmp_path, **changes)).startswith(reason)


def test_does_not_start_when_the_port_is_taken(tmp_path: Path) -> None:
    with create_server(("127.0.0.1", 0)) as taken:
        port = taken.getsockname()[1]
        reason = reason_for_the_end(write_settings(tmp_path, port=port))
    assert reason.startswith(f"Port {port} can't be used: ")


def test_ends_when_the_old_contract_server_can_not_run(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    for folder in ("contract", "meet_dev", "meeting_chat", "room_display"):
        (tmp_path / "old" / "surfaces" / folder).mkdir(parents=True)
    meeting = start_meeting(EXAMPLE)
    settings = write_settings(tmp_path, kernel=meeting.address, old_repository="old")
    reason = "The old contract server ended with exit code 1"
    assert reason_for_the_end(settings).splitlines()[-1] == reason
