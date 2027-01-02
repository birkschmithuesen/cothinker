import json
import os
import signal
from pathlib import Path

from tests.invented_plugins import program
from tests.invented_setup import write_plugin
from tests.patience import look_until


class Killable:
    def __init__(self, plugin: Path, folder: Path) -> None:
        self.folder = folder
        self._pids = folder / "pids"
        self._kills = 0
        definition = json.loads((plugin / "plugin.json").read_text())
        noted = program("note_pid", str(self._pids), str(plugin))
        write_plugin(
            folder, {**definition, "command": [*noted, *definition["command"]]}
        )

    def kill(self) -> None:
        started = look_until(self._started, lambda pids: len(pids) > self._kills)
        os.kill(started[self._kills], signal.SIGKILL)
        self._kills += 1

    def _started(self) -> list[int]:
        if not self._pids.exists():
            return []
        return [int(line) for line in self._pids.read_text().splitlines()]
