import socket
from datetime import timedelta

from celestia.shared.domain.constants.timings import MESSAGING_SOCKET_TIMEOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class UnixSocketMessagingApi:
    """Writes the doorbell as one JSON line to a session's inbox socket (AD-12, R64).

    The body is Claude Code's own: `{"type":"user","message":{"role":"user","content":"…"}}`. No auth
    line goes first; on macOS it is optional, and `crossSessionInbound: accept` keeps the message.
    """

    def __init__(self, timeout: timedelta = MESSAGING_SOCKET_TIMEOUT) -> None:
        self._timeout = timeout

    def send_line(self, socket_path: str, line: str) -> None:
        try:
            connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        except OSError as error:
            raise FactoryError(
                ErrorCode.UNKNOWN, f"the inbox socket {socket_path} did not open: {error}"
            ) from None
        try:
            connection.settimeout(self._timeout.total_seconds())
            connection.connect(socket_path)
            connection.sendall((line + "\n").encode("utf-8"))
        except OSError as error:
            raise FactoryError(
                ErrorCode.UNKNOWN, f"the inbox socket {socket_path} did not take the wake: {error}"
            ) from None
        finally:
            connection.close()
