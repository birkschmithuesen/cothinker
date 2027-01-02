import json
from pathlib import Path

from tests.example_meeting import EXAMPLE, TEXT_FILE
from tests.invented_plugins import PLAYBACK
from tests.kernel import ROOT

LANGUAGES = ["python", "typescript"]


def repeater_in(language: str) -> Path:
    return ROOT / "plugins" / f"repeater-{language}"


def fake_answerer_in(language: str) -> Path:
    return ROOT / "plugins" / f"fake-answerer-{language}"


def example_in(folder: Path, *, repeater: str, fake_answerer: str) -> Path:
    return example_with(
        folder,
        speech=PLAYBACK,
        transcript=repeater_in(repeater),
        chat=fake_answerer_in(fake_answerer),
    )


def example_with(folder: Path, *, speech: Path, **plugins: Path) -> Path:
    setup = json.loads(EXAMPLE.read_text())
    setup["speech"] = {
        "plugin": str(speech),
        "configuration": {"file": str(TEXT_FILE)},
    }
    for node in setup["nodes"]:
        node["plugin"] = str(plugins[node["id"]])
    file = folder / "example.json"
    file.write_text(json.dumps(setup))
    return file
