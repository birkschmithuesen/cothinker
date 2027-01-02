import json
import sys
from pathlib import Path

from tests.invented_setup import Json, fields, input_, output, plugin
from tests.kernel import ROOT

REPEATER = ROOT / "plugins" / "repeater-python"
PLAYBACK = ROOT / "speech" / "playback"
PROGRAMS = ROOT / "tests" / "programs"


def program(name: str, *arguments: str) -> list[str]:
    return [sys.executable, str(PROGRAMS / f"{name}.py"), *arguments]


def outputs_of(plugin: Path) -> list[Json]:
    return json.loads((plugin / "plugin.json").read_text())["outputs"]


def playback_of(folder: Path, *utterances: Json, plugin: str = str(PLAYBACK)) -> Json:
    text = "\n".join(json.dumps(utterance) for utterance in utterances)
    (folder / "text.jsonl").write_text(text)
    return {"plugin": plugin, "configuration": {"file": "text.jsonl"}}


def playback_of_two(
    folder: Path, *, second_ends_at: float, plugin: str = str(PLAYBACK)
) -> Json:
    first = {"t_start": 0, "t_end": 1, "text": "This comes at once."}
    second = {"t_start": 2, "t_end": second_ends_at, "text": "This comes later."}
    return playback_of(folder, first, second, plugin=plugin)


def playback_of_sentences(folder: Path, count: int, words: int = 1) -> Json:
    sentences = (
        {"t_start": 0, "t_end": 1, "text": f"Sentence {number}" + " again" * words}
        for number in range(1, count + 1)
    )
    return playback_of(folder, *sentences)


def speech_saying(*contents: Json, type_: Json, status: str = "final") -> Json:
    arguments = [status, *(json.dumps(content) for content in contents)]
    return plugin(
        command=program("speech_from_arguments", *arguments), outputs=[output(type_)]
    )


def reader(
    *,
    done_after: int = 0,
    done_up_to: int = 0,
    needs_time: bool = True,
    wired: bool = True,
) -> Json:
    return plugin(
        command=program("reader", str(done_after), str(done_up_to)),
        inputs=[input_(mandatory=wired)],
        state=fields({"received": {"type": "integer"}, "time": {"type": "number"}}),
        needs_time=needs_time,
    )


def repeater_of(type_: Json) -> Json:
    return plugin(
        command=[sys.executable, "-m", "repeater_python"],
        inputs=[input_(type_)],
        outputs=[output(type_)],
        state=fields({"passed_on": {"type": "integer"}}),
    )
