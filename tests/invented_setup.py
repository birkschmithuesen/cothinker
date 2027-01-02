import json
from pathlib import Path
from typing import Any

type Json = dict[str, Any]


def fields(required: Json, optional: Json | None = None) -> Json:
    return {
        "type": "object",
        "properties": {**required, **(optional or {})},
        "required": list(required),
    }


TEXT = fields({"text": {"type": "string"}})
NOTHING = fields({})


def output(type_: Json = TEXT, name: str = "utterance") -> Json:
    return {"name": name, "type": type_}


def input_(
    type_: Json = TEXT, name: str = "utterance", *, mandatory: bool = True
) -> Json:
    return {"name": name, "mandatory": mandatory, "type": type_}


def plugin(**changes: Any) -> Json:
    return {
        "id": "example/plugin",
        "version": "1.0.0",
        "protocol": 1,
        "display": {"en": {"name": "Plugin", "description": "An invented plugin."}},
        "command": ["./plugin"],
        "inputs": [],
        "outputs": [],
        "functions": [],
        "state": NOTHING,
        "configuration": NOTHING,
        "needs_time": False,
        "permissions": [],
        **changes,
    }


def node(id_: str = "notes", **changes: Any) -> Json:
    return {
        "id": id_,
        "name": "Notes",
        "plugin": "notes",
        "configuration": {},
        **changes,
    }


def wire(
    from_: tuple[str, str] = ("speech", "utterance"),
    to: tuple[str, str] = ("notes", "utterance"),
) -> Json:
    return {
        "from": {"node": from_[0], "output": from_[1]},
        "to": {"node": to[0], "input": to[1]},
    }


def setup(**changes: Any) -> Json:
    return {
        "format": "cothinker-setup",
        "version": 1,
        "title": "Invented setup",
        "speech": {"plugin": "speech", "configuration": {}},
        "nodes": [node()],
        "wires": [wire()],
        **changes,
    }


def write_plugin(folder: Path, definition: Json) -> None:
    folder.mkdir(parents=True)
    (folder / "plugin.json").write_text(json.dumps(definition))


def write_setup(folder: Path, content: Json, **plugins: Json) -> Path:
    definitions = {
        "speech": plugin(outputs=[output()]),
        "notes": plugin(inputs=[input_()]),
        **plugins,
    }
    for name, definition in definitions.items():
        write_plugin(folder / name, definition)
    file = folder / "setup.json"
    file.write_text(json.dumps(content))
    return file
