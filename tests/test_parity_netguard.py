# tests/test_parity_netguard.py
"""N1, one test per clause: remote refused, unopened loopback port refused, opened port and AF_UNIX allowed."""
import socket

import pytest

from tools.parity.netguard import NetGuard


def _listener():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen()
    return s


def test_remote_address_is_refused():
    with NetGuard() as g:
        g.allow(80)                      # the port is allowed; only the host clause can refuse it
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("192.0.2.1", 80), timeout=0.5)
    assert g.refused == [("192.0.2.1", 80)]


def test_loopback_port_not_allowed_is_refused():
    srv = _listener()
    port = srv.getsockname()[1]
    try:
        with NetGuard() as g:
            with pytest.raises(ConnectionRefusedError):
                socket.create_connection(("127.0.0.1", port), timeout=0.5)
        assert g.refused == [("127.0.0.1", port)]
    finally:
        srv.close()


def test_allowed_loopback_port_connects():
    srv = _listener()
    port = srv.getsockname()[1]
    try:
        with NetGuard() as g:
            g.allow(port)
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
        assert g.refused == []
    finally:
        srv.close()


def test_unix_sockets_pass(tmp_path):
    path = str(tmp_path / "s")
    srv = socket.socket(socket.AF_UNIX)
    srv.bind(path)
    srv.listen()
    try:
        with NetGuard() as g:
            c = socket.socket(socket.AF_UNIX)
            c.connect(path)
            c.close()
        assert g.refused == []
    finally:
        srv.close()


def test_uninstall_restores_connect():
    before = socket.socket.connect
    with NetGuard():
        assert socket.socket.connect is not before
    assert socket.socket.connect is before
