from collections.abc import Iterator
from contextlib import ExitStack, closing
from pathlib import Path
from typing import Any, Protocol

import pytest

from tests.fake_plugins import LANGUAGES, example_in
from tests.meeting import Meeting
from tests.old_pages import OldPages
from tests.steered import Steered


class StartMeeting(Protocol):
    def __call__(
        self, setup: Path, *, speed: float = 600, port: int = 0
    ) -> Meeting: ...


@pytest.fixture
def start_meeting(tmp_path: Path) -> Iterator[StartMeeting]:
    with ExitStack() as opened:

        def start(setup: Path, *, speed: float = 600, port: int = 0) -> Meeting:
            command = "start", setup, "--speed", str(speed)
            return opened.enter_context(
                closing(Meeting(tmp_path / "meetings", *command, port=port))
            )

        yield start


class ReturnTo(Protocol):
    def __call__(self, meeting: Meeting) -> Meeting: ...


@pytest.fixture
def return_to() -> Iterator[ReturnTo]:
    with ExitStack() as opened:

        def start(meeting: Meeting) -> Meeting:
            data = meeting.folder.parent
            return opened.enter_context(closing(Meeting(data, "return", meeting.id)))

        yield start


@pytest.fixture(params=LANGUAGES)
def language(request: pytest.FixtureRequest) -> str:
    return request.param


@pytest.fixture
def example(tmp_path: Path, language: str) -> Path:
    return example_in(tmp_path, repeater=language, fake_answerer=language)


class Steer(Protocol):
    def __call__(self, **definition: Any) -> Steered: ...


@pytest.fixture
def steer() -> Iterator[Steer]:
    with ExitStack() as opened:

        def start(**definition: Any) -> Steered:
            return opened.enter_context(closing(Steered(**definition)))

        yield start


class OpenOldPages(Protocol):
    def __call__(self, kernel: str) -> OldPages: ...


@pytest.fixture
def open_old_pages(tmp_path: Path) -> Iterator[OpenOldPages]:
    with ExitStack() as opened:

        def start(kernel: str) -> OldPages:
            return opened.enter_context(closing(OldPages(tmp_path, kernel)))

        yield start
