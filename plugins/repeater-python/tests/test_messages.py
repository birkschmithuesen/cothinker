import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from repeater_python.messages import from_plugin, to_plugin

SAMPLES = Path(__file__).parents[3] / "protocol" / "samples" / "plugin"


def samples(folder: str) -> list[Path]:
    return sorted((SAMPLES / folder).iterdir())


@pytest.mark.parametrize("sample", samples("to-plugin"), ids=lambda path: path.stem)
def test_rewrites_every_sample_to_a_plugin(sample: Path) -> None:
    text = sample.read_text()
    assert json.loads(to_plugin.dump_json(to_plugin.validate_json(text))) == json.loads(
        text
    )


@pytest.mark.parametrize("sample", samples("from-plugin"), ids=lambda path: path.stem)
def test_rewrites_every_sample_from_a_plugin(sample: Path) -> None:
    text = sample.read_text()
    assert json.loads(
        from_plugin.dump_json(from_plugin.validate_json(text))
    ) == json.loads(text)


@pytest.mark.parametrize("sample", samples("to-plugin"), ids=lambda path: path.stem)
def test_refuses_an_unknown_field_in_every_message_to_a_plugin(sample: Path) -> None:
    message = json.loads(sample.read_text())
    with pytest.raises(ValidationError, match="surprise"):
        to_plugin.validate_json(json.dumps({**message, "surprise": 1}))


@pytest.mark.parametrize("sample", samples("from-plugin"), ids=lambda path: path.stem)
def test_refuses_an_unknown_field_in_every_message_from_a_plugin(sample: Path) -> None:
    message = json.loads(sample.read_text())
    with pytest.raises(ValidationError, match="surprise"):
        from_plugin.validate_json(json.dumps({**message, "surprise": 1}))


def test_refuses_an_unknown_field_in_the_source_of_an_input() -> None:
    message = json.loads(
        (SAMPLES / "to-plugin" / "input-final-utterance.json").read_text()
    )
    message["from"]["surprise"] = 1
    with pytest.raises(ValidationError, match="surprise"):
        to_plugin.validate_json(json.dumps(message))
