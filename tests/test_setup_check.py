import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest

from tests.conftest import StartMeeting
from tests.example_meeting import EXAMPLE
from tests.invented_setup import (
    NOTHING,
    Json,
    fields,
    input_,
    node,
    output,
    plugin,
    setup,
    wire,
    write_plugin,
    write_setup,
)
from tests.kernel import cothinker


def start(file: Path) -> subprocess.CompletedProcess[str]:
    with TemporaryDirectory() as data:
        return cothinker("start", file, "--data", data, "--port", "0")


def refusal(file: Path) -> str:
    result = start(file)
    assert (result.returncode, result.stdout) == (1, "")
    label = "The setup is refused: "
    assert result.stderr.startswith(label)
    return result.stderr.removeprefix(label).strip()


def assert_accepted(file: Path) -> None:
    assert start(file).stderr.startswith(
        "The meeting did not start: the speech layer could not be started: "
    )


def test_accepts_the_example_setup(start_meeting: StartMeeting) -> None:
    assert start_meeting(EXAMPLE).id


def test_accepts_an_invented_setup(tmp_path: Path) -> None:
    assert_accepted(write_setup(tmp_path, setup()))


def test_refuses_a_missing_setup_file(tmp_path: Path) -> None:
    file = tmp_path / "missing.json"
    assert (
        refusal(file) == f"{file} can't be read: No such file or directory (os error 2)"
    )


def test_refuses_a_file_that_is_not_json(tmp_path: Path) -> None:
    file = tmp_path / "setup.json"
    file.write_text("title: Invented setup")
    assert refusal(file).startswith(f"{file} is not a valid setup file: ")


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"format": "cothinker-meeting"}, "the format is not cothinker-setup"),
        ({"version": 2}, "version 2 is not supported, only version 1"),
        ({"colour": "red"}, "unknown field `colour`"),
    ],
)
def test_refuses_another_file_format(
    tmp_path: Path, changes: Json, reason: str
) -> None:
    file = write_setup(tmp_path, setup(**changes))
    assert refusal(file).startswith(f"{file} is not a valid setup file: {reason}")


def test_refuses_a_folder_without_a_plugin(tmp_path: Path) -> None:
    file = write_setup(tmp_path, setup(nodes=[node(plugin="missing")]))
    assert refusal(file) == (
        f"plugin node notes: {tmp_path}/missing/plugin.json can't be read: "
        "No such file or directory (os error 2)"
    )


def test_refuses_a_speech_layer_without_a_plugin(tmp_path: Path) -> None:
    speech: Json = {"plugin": "missing", "configuration": {}}
    file = write_setup(tmp_path, setup(speech=speech))
    assert refusal(file).startswith(f"speech layer: {tmp_path}/missing/plugin.json ")


def test_accepts_the_same_name_for_an_input_an_output_and_a_function(
    tmp_path: Path,
) -> None:
    ask = {"name": "utterance", "argument": NOTHING}
    notes = plugin(inputs=[input_()], outputs=[output()], functions=[ask])
    assert_accepted(write_setup(tmp_path, setup(), notes=notes))


def test_finds_plugins_relative_to_the_setup_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_plugin(tmp_path / "elsewhere" / "far-notes", plugin(inputs=[input_()]))
    nodes = [node(plugin="../elsewhere/far-notes")]
    write_setup(tmp_path / "mine", setup(nodes=nodes))
    monkeypatch.chdir(tmp_path / "mine")
    assert_accepted(Path("setup.json"))
    monkeypatch.chdir(tmp_path / "elsewhere")
    assert_accepted(Path("../mine/setup.json"))


def test_refuses_a_plugin_with_another_protocol_number(tmp_path: Path) -> None:
    notes = plugin(protocol=2, shape_of_a_later_protocol=[])
    file = write_setup(tmp_path, setup(), notes=notes)
    assert refusal(file) == (
        "plugin node notes: the plugin speaks protocol 2, but the kernel speaks protocol 1"
    )


def test_refuses_a_plugin_that_asks_for_permissions(tmp_path: Path) -> None:
    network = {"kind": "network", "hosts": ["example.org"]}
    notes = plugin(inputs=[input_()], permissions=[network])
    file = write_setup(tmp_path, setup(), notes=notes)
    assert refusal(file) == (
        "plugin node notes: the plugin asks for permissions, and the kernel can't grant any yet"
    )


@pytest.mark.parametrize(
    ("notes", "reason"),
    [
        (plugin(colour="red"), "unknown field `colour`"),
        (
            plugin(display={"de": {"name": "N", "description": "D"}}),
            "missing field `en`",
        ),
        (plugin(protocol="1"), 'invalid type: string "1"'),
        (
            plugin(state={"type": "object", "required": ["text"]}),
            "the type requires the field text, but does not describe it",
        ),
        (
            plugin(inputs=[input_({"type": "boolean"})]),
            "input utterance: unknown variant `boolean`",
        ),
        (
            plugin(
                outputs=[output(fields({"text": {"type": "string", "pattern": "a"}}))]
            ),
            "output utterance: unknown field `pattern`",
        ),
        (plugin(command=[]), "the command is empty"),
        (
            plugin(inputs=[input_(), input_(name="question"), input_()]),
            "two inputs have the name utterance",
        ),
        (
            plugin(outputs=[output(), output(NOTHING)]),
            "two outputs have the name utterance",
        ),
        (
            plugin(functions=[{"name": "ask", "argument": NOTHING}] * 2),
            "two functions have the name ask",
        ),
        (
            plugin(functions=[{"name": "ask", "argument": {}}]),
            "function ask: missing field `type`",
        ),
    ],
)
def test_refuses_a_plugin_definition_with_a_mistake(
    tmp_path: Path, notes: Json, reason: str
) -> None:
    file = write_setup(tmp_path, setup(), notes=notes)
    path = tmp_path / "notes" / "plugin.json"
    assert refusal(file).startswith(
        f"plugin node notes: {path} is not a valid plugin definition: {reason}"
    )


@pytest.mark.parametrize("id_", ["notes", "speech"])
def test_refuses_the_same_id_twice(tmp_path: Path, id_: str) -> None:
    file = write_setup(tmp_path, setup(nodes=[node(), node(id_)]))
    assert refusal(file) == f"the ID {id_} is given more than once"


@pytest.mark.parametrize(
    ("connection", "reason"),
    [
        (
            wire(from_=("ghost", "utterance")),
            (
                "a wire starts at output utterance of the plugin node ghost, "
                "but the setup has no plugin node ghost"
            ),
        ),
        (
            wire(to=("ghost", "utterance")),
            (
                "a wire ends at input utterance of the plugin node ghost, "
                "but the setup has no plugin node ghost"
            ),
        ),
        (
            wire(from_=("speech", "answer")),
            (
                "a wire starts at output answer of the speech layer, "
                "which has no such output"
            ),
        ),
        (
            wire(to=("notes", "question")),
            (
                "a wire ends at input question of the plugin node notes, "
                "which has no such input"
            ),
        ),
    ],
)
def test_refuses_a_wire_to_something_unknown(
    tmp_path: Path, connection: Json, reason: str
) -> None:
    file = write_setup(tmp_path, setup(wires=[wire(), connection]))
    assert refusal(file) == reason


def test_refuses_a_mandatory_input_without_a_wire(tmp_path: Path) -> None:
    notes = plugin(inputs=[input_(), input_(name="question")])
    file = write_setup(tmp_path, setup(), notes=notes)
    assert refusal(file) == (
        "input question of the plugin node notes is mandatory, but no wire ends there"
    )


def test_accepts_an_optional_input_without_a_wire(tmp_path: Path) -> None:
    notes = plugin(inputs=[input_(), input_(name="question", mandatory=False)])
    assert_accepted(write_setup(tmp_path, setup(), notes=notes))


STRING = {"type": "string"}
NUMBER = {"type": "number"}
INTEGER = {"type": "integer"}
GERMAN_OR_ENGLISH = {"type": "string", "enum": ["de", "en"]}
THREE_LANGUAGES = {"type": "string", "enum": ["de", "en", "fr"]}


def list_of(elements: Json) -> Json:
    return {"type": "array", "items": elements}


def wired(tmp_path: Path, sent: Json, asked_for: Json) -> Path:
    return write_setup(
        tmp_path,
        setup(),
        speech=plugin(outputs=[output(sent)]),
        notes=plugin(inputs=[input_(asked_for)]),
    )


@pytest.mark.parametrize(
    ("sent", "asked_for"),
    [
        (STRING, STRING),
        (NUMBER, NUMBER),
        (INTEGER, INTEGER),
        (INTEGER, NUMBER),
        (GERMAN_OR_ENGLISH, STRING),
        (GERMAN_OR_ENGLISH, GERMAN_OR_ENGLISH),
        (GERMAN_OR_ENGLISH, THREE_LANGUAGES),
        (list_of(INTEGER), list_of(NUMBER)),
        (fields({"text": STRING}), fields({"text": STRING})),
        (fields({"text": STRING, "pace": NUMBER}), fields({"text": STRING})),
        (fields({"text": STRING}), fields({}, {"text": STRING})),
        (fields({"text": STRING}), fields({"text": STRING}, {"pace": NUMBER})),
        (fields({}, {"pace": INTEGER}), fields({}, {"pace": NUMBER})),
        (
            fields({"voice": fields({"id": STRING, "pace": NUMBER})}),
            fields({"voice": fields({"id": STRING})}),
        ),
    ],
)
def test_accepts_a_wire_that_fits(tmp_path: Path, sent: Json, asked_for: Json) -> None:
    assert_accepted(wired(tmp_path, sent, asked_for))


@pytest.mark.parametrize(
    ("sent", "asked_for", "reason"),
    [
        (STRING, NUMBER, "content is a string, but the input asks for a number"),
        (
            NUMBER,
            INTEGER,
            "content is a number, but the input asks for an integer",
        ),
        (
            STRING,
            GERMAN_OR_ENGLISH,
            "content is a string, but the input asks for one of de, en",
        ),
        (
            THREE_LANGUAGES,
            GERMAN_OR_ENGLISH,
            "content is one of de, en, fr, but the input asks for one of de, en",
        ),
        (
            list_of(STRING),
            list_of(NUMBER),
            "content[] is a string, but the input asks for a number",
        ),
        (
            fields({"words": list_of(fields({"text": STRING}))}),
            fields({"words": list_of(fields({"text": INTEGER}))}),
            "content.words[].text is a string, but the input asks for an integer",
        ),
        (
            fields({"text": STRING}),
            list_of(STRING),
            "content is an object, but the input asks for a list",
        ),
        (
            fields({"text": STRING}),
            fields({"text": STRING, "pace": NUMBER}),
            "content.pace is missing, but the input requires it",
        ),
        (
            fields({"text": STRING}, {"pace": NUMBER}),
            fields({"text": STRING, "pace": NUMBER}),
            "content.pace is not always sent, but the input requires it",
        ),
        (
            fields({"text": STRING}, {"pace": STRING}),
            fields({"text": STRING}, {"pace": NUMBER}),
            "content.pace is a string, but the input asks for a number",
        ),
        (
            fields({"voice": fields({}, {"id": STRING})}),
            fields({"voice": fields({"id": STRING})}),
            "content.voice.id is not always sent, but the input requires it",
        ),
    ],
)
def test_refuses_a_wire_when_the_types_do_not_surely_fit(
    tmp_path: Path, sent: Json, asked_for: Json, reason: str
) -> None:
    assert refusal(wired(tmp_path, sent, asked_for)) == (
        "the wire from output utterance of the speech layer "
        f"to input utterance of the plugin node notes does not fit: {reason}"
    )


SETTINGS = fields(
    {
        "file": STRING,
        "terms": list_of(STRING),
        "voice": fields({"volume": INTEGER}),
        "greeting": {"type": "string", "default": "Hello"},
    },
    {
        "pace": NUMBER,
        "language": GERMAN_OR_ENGLISH,
        "rooms": list_of(fields({"seats": {"type": "integer", "default": 4}})),
    },
)
GOOD_SETTINGS: Json = {"file": "a.txt", "terms": ["lamp"], "voice": {"volume": 3}}


def configured(tmp_path: Path, configuration: Any) -> Path:
    return write_setup(
        tmp_path,
        setup(nodes=[node(configuration=configuration)]),
        notes=plugin(inputs=[input_()], configuration=SETTINGS),
    )


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"greeting": "Good morning"},
        {"pace": 1.5, "language": "de"},
        {"pace": 2, "terms": []},
        {"rooms": [{"seats": 6}, {}]},
    ],
)
def test_accepts_a_configuration_that_matches(tmp_path: Path, settings: Json) -> None:
    assert_accepted(configured(tmp_path, {**GOOD_SETTINGS, **settings}))


@pytest.mark.parametrize(
    ("configuration", "reason"),
    [
        ({}, "configuration.file is missing"),
        ([], "configuration must be an object"),
        ({**GOOD_SETTINGS, "files": "a"}, "configuration.files is not a known field"),
        ({**GOOD_SETTINGS, "file": 1}, "configuration.file must be a string"),
        ({**GOOD_SETTINGS, "file": None}, "configuration.file must be a string"),
        ({**GOOD_SETTINGS, "pace": "1"}, "configuration.pace must be a number"),
        ({**GOOD_SETTINGS, "greeting": 1}, "configuration.greeting must be a string"),
        (
            {**GOOD_SETTINGS, "language": "fr"},
            "configuration.language must be one of de, en",
        ),
        (
            {**GOOD_SETTINGS, "terms": ["lamp", 7]},
            "configuration.terms[1] must be a string",
        ),
        (
            {**GOOD_SETTINGS, "voice": {"volume": 2.5}},
            "configuration.voice.volume must be an integer",
        ),
    ],
)
def test_refuses_a_bad_configuration(
    tmp_path: Path, configuration: Any, reason: str
) -> None:
    assert (
        refusal(configured(tmp_path, configuration)) == f"plugin node notes: {reason}"
    )


def test_refuses_a_bad_configuration_of_the_speech_layer(tmp_path: Path) -> None:
    speech = plugin(outputs=[output()], configuration=fields({"file": STRING}))
    file = write_setup(tmp_path, setup(), speech=speech)
    assert refusal(file) == "speech layer: configuration.file is missing"


@pytest.mark.parametrize("id_", ["", "../notes", "notes:1", "my notes"])
def test_refuses_a_node_id_that_can_not_name_a_file(tmp_path: Path, id_: str) -> None:
    file = write_setup(tmp_path, setup(nodes=[node(id_)], wires=[]))
    assert (
        refusal(file) == f'a plugin node has the ID "{id_}",'
        " but an ID is made of letters, digits, - and _"
    )
