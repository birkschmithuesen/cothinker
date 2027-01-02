import asyncio
import signal
import sys
from pathlib import Path

from old_ui_adapter.adapter import run
from old_ui_adapter.reports import end
from old_ui_adapter.settings import read_settings


def main() -> None:
    if len(sys.argv) != 2:
        end("Usage: python -m old_ui_adapter <settings file>")
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    asyncio.run(run(read_settings(Path(sys.argv[1]))))


if __name__ == "__main__":
    main()
