from contextlib import suppress
from select import select
from socket import SHUT_RDWR, create_connection, socket
from socketserver import BaseRequestHandler, ThreadingTCPServer
from threading import Event, Thread
from typing import Literal
from urllib.parse import urlsplit

type Side = Literal["client", "kernel"]


class Relay:
    def __init__(self, target: str) -> None:
        self._lost_from: Side | None = None
        self.something_is_lost = Event()
        self._target: str | None = target
        self._connections: set[socket] = set()
        pass_on = self._pass_on

        class Connection(BaseRequestHandler):
            def handle(self) -> None:
                pass_on(self.request)

        self._server = ThreadingTCPServer(("127.0.0.1", 0), Connection)
        self._thread = Thread(
            target=self._server.serve_forever, args=[0.01], daemon=True
        )
        self._thread.start()
        self.address = f"http://127.0.0.1:{self._server.server_address[1]}"

    def cut(self) -> None:
        self._target = None
        for connection in list(self._connections):
            with suppress(OSError):
                connection.shutdown(SHUT_RDWR)

    def lose_messages_from(self, side: Side) -> None:
        self._lost_from = side

    def restore(self, target: str) -> None:
        self._target = target
        self._lost_from = None

    def close(self) -> None:
        self.cut()
        self._server.shutdown()
        self._thread.join()
        self._server.server_close()

    def _pass_on(self, client: socket) -> None:
        self._connections.add(client)
        if self._target:
            address = urlsplit(self._target)
            with (
                suppress(ConnectionError),
                create_connection((address.hostname, address.port)) as kernel,
            ):
                self._pass_on_both_ways(client, kernel)
        self._connections.remove(client)

    def _pass_on_both_ways(self, client: socket, kernel: socket) -> None:
        ways: dict[socket, tuple[Side, socket]] = {
            client: ("client", kernel),
            kernel: ("kernel", client),
        }
        while True:
            for source in select(list(ways), [], [])[0]:
                data = source.recv(65_536)
                if not data:
                    return
                side, other = ways[source]
                if side == self._lost_from:
                    self.something_is_lost.set()
                else:
                    other.sendall(data)
