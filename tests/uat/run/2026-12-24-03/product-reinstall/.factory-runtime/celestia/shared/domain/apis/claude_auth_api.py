from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol

from celestia.shared.domain.types.auth_status import AuthStatus


class LoginChild(Protocol):
    """The supervised `claude auth login` process: its stdin and its end (AD-25)."""

    def write(self, text: str) -> None:
        """Write one line to the child's stdin; the code is never echoed."""
        ...

    def wait_for_end(self, timeout: timedelta) -> bool:
        """Wait up to `timeout` for the child to end; True when it did.

        The child saves the credential before it ends, so its end is the fact a caller waits on
        before it reads the login state (AD-25).
        """
        ...

    def is_running(self) -> bool:
        """True while the child has not ended."""
        ...

    def output(self) -> str:
        """What the child printed that nobody has read yet; empty when it printed nothing.

        The text can hold the URL, the echoed code or a token, so a caller never logs or stores it.
        """
        ...

    def stop(self) -> None:
        """End the child and release its terminal; a child that is already gone is not an error."""
        ...


@dataclass(frozen=True)
class LoginAttempt:
    """One login that waits for the User's code: the authorize URL and the child to feed."""

    url: str
    child: LoginChild


class ClaudeAuthApi(Protocol):
    """`claude auth status` and the supervised `claude auth login` of the Factory config folder (AD-25)."""

    def status(self, pin: str) -> AuthStatus:
        """The answer of `claude auth status --json`.

        Raises `FactoryError` `CF999` when the command fails or does not answer.
        """
        ...

    def start_login(self, pin: str, timeout: timedelta) -> LoginAttempt:
        """Run `claude auth login` with a PTY and return its first authorize URL.

        The child stays alive, waiting for the code. Raises `FactoryError` `CF999` when it prints no URL
        in time or cannot start.
        """
        ...

    def submit_code(self, attempt: LoginAttempt, code: str) -> None:
        """Write the code to the waiting child's stdin, without echoing it anywhere."""
        ...

    def stop(self, attempt: LoginAttempt) -> None:
        """Stop the child and free its terminal."""
        ...
