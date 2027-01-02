from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from pydantic import ConfigDict, TypeAdapter, ValidationError, with_config


@with_config(ConfigDict(extra="forbid", strict=True))
class Utterance(TypedDict):
    t_start: float
    t_end: float
    text: str
    language: NotRequired[Literal["de", "en"]]
    continues: NotRequired[int]


utterance = TypeAdapter(Utterance)


class TextFileError(Exception):
    pass


def read_text_file(path: Path) -> list[Utterance]:
    try:
        with path.open(encoding="utf-8") as file:
            contents = list(file)
    except (OSError, UnicodeDecodeError) as error:
        raise TextFileError(f"{path} can't be read: {error}") from error
    return [
        read_line(path, number, content)
        for number, content in enumerate(contents, start=1)
    ]


def read_line(path: Path, number: int, content: str) -> Utterance:
    try:
        return utterance.validate_json(content)
    except ValidationError as error:
        raise TextFileError(
            f"line {number} of {path} is not an utterance: {error}"
        ) from error
