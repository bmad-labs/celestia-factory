import contextlib
import json
import socket
import threading
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import pytest

from celestia.shared.api.impl.runner_rpc_api import MAX_ANSWER_BYTES, RunnerRpcApi
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# Relative to the test's working folder (tmp_path): macOS caps a socket path at 104 bytes.
SOCKET = Path("stub.sock")
OK = {"status": "ok", "code": "CF000", "message": "Done", "data": {}}


@contextmanager
def stub_runner(answer):
    """Accepts one call, reads its line, then sends `answer` (bytes) or, for None, waits until the test ends."""
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(SOCKET))
    listener.listen(1)
    done = threading.Event()

    def serve():
        connection, _ = listener.accept()
        with connection:
            connection.recv(65536)
            if answer is None:
                done.wait(5)
            else:
                # The client stops reading an over-long answer, so the rest may meet a closed socket.
                with contextlib.suppress(OSError):
                    connection.sendall(answer)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join(5)
        listener.close()


@pytest.fixture(autouse=True)
def short_working_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


def _call(answer_timeout=timedelta(seconds=5)):
    return lambda: RunnerRpcApi(SOCKET, answer_timeout=answer_timeout).call("control.status", {})


def test_should_return_result_when_runner_answers():
    # Arrange
    answer = (json.dumps({"jsonrpc": "2.0", "id": 1, "result": OK}) + "\n").encode()

    # Act
    with stub_runner(answer):
        result = _call()()

    # Assert
    assert result == OK


def test_should_raise_cf999_with_runner_reason_when_answer_is_a_protocol_error():
    # Arrange
    answer = b'{"jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "Method not found"}}\n'

    # Act
    with stub_runner(answer):
        act = _call()

        # Assert
        with pytest.raises(FactoryError) as raised:
            act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert "-32601" in raised.value.message


@pytest.mark.parametrize(
    ("answer", "answer_timeout", "reason"),
    [
        (None, timedelta(milliseconds=200), "did not answer within"),
        (b"", timedelta(seconds=5), "closed the call without a whole answer"),
        (b"x" * (MAX_ANSWER_BYTES + 70_000), timedelta(seconds=5), f"longer than {MAX_ANSWER_BYTES} bytes"),
        (b"not json\n", timedelta(seconds=5), "not JSON"),
        (b'{"jsonrpc": "2.0", "id": 1}\n', timedelta(seconds=5), "no result"),
    ],
)
def test_should_raise_cf601_with_reason_when_answer_is_unusable(answer, answer_timeout, reason):
    # Arrange
    act = _call(answer_timeout)

    # Act
    with stub_runner(answer), pytest.raises(FactoryError) as raised:
        act()

    # Assert
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert reason in raised.value.message


def test_should_raise_cf601_naming_the_socket_when_path_is_too_long_to_connect():
    # Arrange
    target = RunnerRpcApi(Path("x" * 200))

    # Act
    act = lambda: target.call("control.status", {})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert "cannot reach the socket" in raised.value.message
    assert target.is_running() is False
