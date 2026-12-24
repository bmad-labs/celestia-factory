from typing import Protocol


class MessagingApi(Protocol):
    """A Claude Code session's inbox socket, `$CLAUDE_CODE_MESSAGING_SOCKET` (AD-12, R64)."""

    def send_line(self, socket_path: str, line: str, token: str | None = None) -> None:
        """Write one JSON line to the socket, after an `auth` line when the session gave a token.

        Raises `FactoryError` `CF999` when the connect or the write fails: no line landed, so the wake
        moves to its next step.
        """
        ...
