# tools/parity/netguard.py
"""Refuse every outgoing connection of this process except loopback ports the run opened itself
(safety rule N1). Same technique as the reference rig's guard; the port target needs its own copy
because that one is private."""
from __future__ import annotations

import socket
import threading

_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


class NetGuard:
    def __init__(self) -> None:
        self.allowed: set[int] = set()
        self.refused: list[tuple[str, int]] = []
        self._lock = threading.Lock()
        self._orig = None

    def allow(self, port: int) -> None:
        self.allowed.add(int(port))

    def _check(self, sock: socket.socket, address) -> None:
        if sock.family == getattr(socket, "AF_UNIX", None):
            return
        host, port = address[0], int(address[1])
        if host in _LOOPBACK and port in self.allowed:
            return
        with self._lock:
            self.refused.append((host, port))
        raise ConnectionRefusedError(f"parity net guard: {host}:{port} refused")

    def install(self) -> "NetGuard":
        orig_connect, orig_connect_ex = socket.socket.connect, socket.socket.connect_ex
        guard = self

        def connect(sock, address):
            guard._check(sock, address)
            return orig_connect(sock, address)

        def connect_ex(sock, address):
            guard._check(sock, address)
            return orig_connect_ex(sock, address)

        self._orig = (orig_connect, orig_connect_ex)
        socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
        return self

    def uninstall(self) -> None:
        if self._orig is not None:
            socket.socket.connect, socket.socket.connect_ex = self._orig
            self._orig = None

    def __enter__(self) -> "NetGuard":
        return self.install()

    def __exit__(self, *exc) -> None:
        self.uninstall()
