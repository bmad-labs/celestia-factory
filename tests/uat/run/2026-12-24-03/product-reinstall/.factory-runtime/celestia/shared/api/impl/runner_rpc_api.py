import json
import socket
from datetime import timedelta
from pathlib import Path
from typing import Any

from celestia.shared.domain.constants.timings import RUNNER_ANSWER_TIMEOUT, RUNNER_CONNECT_TIMEOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

RUNNER_NOT_RUNNING = "The Factory runner is not running; run the command again in a minute"
# A runner answer is one response object; 1 MiB leaves room for any `data`.
MAX_ANSWER_BYTES = 1024 * 1024
_NOT_LISTENING = (FileNotFoundError, ConnectionRefusedError, TimeoutError)


class RunnerRpcApi:
    """One JSON-RPC 2.0 call per connection to the runner socket (03-ingress-api/runner-socket.md)."""

    def __init__(
        self,
        socket_path: Path,
        connect_timeout: timedelta = RUNNER_CONNECT_TIMEOUT,
        answer_timeout: timedelta = RUNNER_ANSWER_TIMEOUT,
    ) -> None:
        self._socket_path = socket_path
        self._connect_timeout = connect_timeout
        self._answer_timeout = answer_timeout

    def is_running(self) -> bool:
        """True when the runner accepts a connection."""
        try:
            self._connect().close()
        except OSError:
            return False
        return True

    def call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        try:
            connection = self._connect()
        except _NOT_LISTENING:
            raise FactoryError(ErrorCode.RUNNER_UNAVAILABLE, RUNNER_NOT_RUNNING) from None
        except OSError as error:
            raise _unavailable(f"cannot reach the socket {self._socket_path}: {error}") from None
        with connection:
            connection.settimeout(self._answer_timeout.total_seconds())
            try:
                connection.sendall((json.dumps(request) + "\n").encode("utf-8"))
                line = _read_line(connection)
            except TimeoutError:
                seconds = int(self._answer_timeout.total_seconds())
                raise _unavailable(f"it did not answer within {seconds} s") from None
            except OSError as error:
                raise _unavailable(f"it dropped the call: {error}") from None
        return _result(line)

    def _connect(self) -> socket.socket:
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.settimeout(self._connect_timeout.total_seconds())
        try:
            connection.connect(str(self._socket_path))
        except BaseException:
            connection.close()
            raise
        return connection


def _unavailable(reason: str) -> FactoryError:
    return FactoryError(
        ErrorCode.RUNNER_UNAVAILABLE,
        f"The Factory runner did not answer: {reason}; run the command again in a minute",
    )


def _read_line(connection: socket.socket) -> bytes:
    """The answer line without its newline. Raises a CF601 error when the answer is cut or too long."""
    data = b""
    while b"\n" not in data:
        if len(data) > MAX_ANSWER_BYTES:
            raise _unavailable(f"its answer is longer than {MAX_ANSWER_BYTES} bytes")
        chunk = connection.recv(65536)
        if not chunk:
            raise _unavailable("it closed the call without a whole answer")
        data += chunk
    return data.split(b"\n", 1)[0]


def _result(line: bytes) -> dict[str, Any]:
    try:
        reply = json.loads(line)
    except ValueError, RecursionError:
        raise _unavailable("its answer is not JSON") from None
    if isinstance(reply, dict) and isinstance(reply.get("error"), dict):
        error = reply["error"]
        raise FactoryError(
            ErrorCode.UNKNOWN, f"The runner refused the call ({error.get('code')}): {error.get('message')}"
        )
    if not isinstance(reply, dict) or not isinstance(reply.get("result"), dict):
        raise _unavailable("its answer has no result")
    return reply["result"]
