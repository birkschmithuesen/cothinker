import importlib
import os
import sys
from pathlib import Path
from socket import socket
from threading import Thread

import uvicorn


def exit_with_the_adapter() -> None:
    os.read(sys.stdin.fileno(), 1)
    os._exit(0)


def main() -> None:
    listener, session, spool = sys.argv[1:]
    Thread(target=exit_with_the_adapter, daemon=True).start()
    old_server = importlib.import_module("surfaces.contract.__main__")
    app = old_server.build_live_app(Path(session), spool_dir=Path(spool))
    config = uvicorn.Config(app, log_level="warning", ws="none")
    uvicorn.Server(config).run(sockets=[socket(fileno=int(listener))])


if __name__ == "__main__":
    main()
