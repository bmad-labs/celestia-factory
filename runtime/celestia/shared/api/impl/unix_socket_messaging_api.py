import json
import socket
from datetime import timedelta

from celestia.shared.domain.constants.timings import MESSAGING_SOCKET_TIMEOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class UnixSocketMessagingApi:
    """Writes the doorbell as one JSON line to a session's inbox socket (AD-12).

    The body is Claude Code's own: `{"type":"user","message":{"role":"user","content":"…"}}`. On the same
    connection the `auth` line goes first, with the token the session reported: on 2.1.308 a message
    without it is dropped in silence (Story 1.18 smoke test).
    """

    def __init__(self, timeout: timedelta = MESSAGING_SOCKET_TIMEOUT) -> None:
        self._timeout = timeout

    def send_line(self, socket_path: str, line: str, token: str | None = None) -> None:
        """One JSON line, after the `auth` line the session asks for.

        Measured on 2.1.308 (Story 1.18 smoke test): a line without the auth line is dropped in
        silence, so a session that reported `CLAUDE_CODE_MESSAGING_TOKEN` needs both lines on one
        connection (Story 1.18, `deferred-work.md`).
        """
        try:
            connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        except OSError as error:
            raise FactoryError(
                ErrorCode.UNKNOWN, f"the inbox socket {socket_path} did not open: {error}"
            ) from None
        try:
            connection.settimeout(self._timeout.total_seconds())
            connection.connect(socket_path)
            body = f"{_auth_line(token)}{line}\n"
            connection.sendall(body.encode("utf-8"))
        except OSError as error:
            raise FactoryError(
                ErrorCode.UNKNOWN, f"the inbox socket {socket_path} did not take the wake: {error}"
            ) from None
        finally:
            connection.close()


def _auth_line(token: str | None) -> str:
    """The `auth` line the socket takes before the message, one JSON object per line."""
    return json.dumps({"type": "auth", "token": token}) + "\n" if token else ""
