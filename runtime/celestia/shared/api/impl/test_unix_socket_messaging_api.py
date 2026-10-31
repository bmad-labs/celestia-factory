import json
import socket
import threading

import pytest

from celestia.shared.api.impl.unix_socket_messaging_api import UnixSocketMessagingApi
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

WAKE = json.dumps({"type": "user", "message": {"role": "user", "content": "[factory-wake id=w-1]"}})


def _listener(path):
    """A Unix socket at `path`, accepted once by a thread that collects the lines it receives."""
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(path)
    listener.listen(1)
    received = []

    def serve():
        connection, _ = listener.accept()
        with connection:
            data = b""
            while b"\n" not in data:
                chunk = connection.recv(65536)
                if not chunk:
                    return
                data += chunk
            received.append(data.split(b"\n", 1)[0])

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    return listener, thread, received


def test_should_write_the_line_and_its_newline_when_the_socket_accepts(tmp_path, monkeypatch):
    # Arrange
    # A short relative path: macOS caps a Unix socket path at 104 bytes.
    monkeypatch.chdir(tmp_path)
    listener, thread, received = _listener("inbox.sock")
    target = UnixSocketMessagingApi()

    # Act
    target.send_line("inbox.sock", WAKE)
    thread.join(5)
    listener.close()

    # Assert
    assert received == [WAKE.encode("utf-8")]


def test_should_send_the_auth_line_first_when_the_session_gave_a_token(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    listener, thread, received = _listener("inbox.sock")
    target = UnixSocketMessagingApi()

    # Act
    target.send_line("inbox.sock", WAKE, "tok-1")
    thread.join(5)
    listener.close()

    # Assert
    assert received == [json.dumps({"type": "auth", "token": "tok-1"}).encode("utf-8")]


def test_should_raise_cf999_when_the_socket_path_does_not_answer(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = UnixSocketMessagingApi()

    # Act
    act = lambda: target.send_line("no-such-socket", WAKE)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert "no-such-socket did not take the wake" in raised.value.message
