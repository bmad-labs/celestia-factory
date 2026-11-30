from datetime import timedelta

from celestia.shared.domain.apis.claude_auth_api import LoginAttempt
from celestia.shared.domain.types.auth_status import AuthStatus
from celestia.utils.factory_error import FactoryError


class FakeLoginChild:
    """The waiting `claude auth login` child: the codes it was given, its end and how often it was stopped."""

    def __init__(self, ends: bool = True) -> None:
        self.written: list[str] = []
        self.stops = 0
        self.ends = ends
        self.waited: list[timedelta] = []

    def write(self, text: str) -> None:
        self.written.append(text)

    def wait_for_end(self, timeout: timedelta) -> bool:
        self.waited.append(timeout)
        return self.ends

    def stop(self) -> None:
        self.stops += 1


class FakeAuth:
    """`claude auth` standing in for the pinned install: one status, one URL, one child."""

    def __init__(
        self,
        logged_in: bool = True,
        method: str = "oauth",
        url: str = "https://claude.com/cai/oauth/authorize?state=example",
        error: FactoryError | None = None,
    ) -> None:
        self.logged_in = logged_in
        self.method = method
        self.url = url
        self.error = error
        self.child: FakeLoginChild | None = None
        self.starts = 0
        self.statuses = 0
        self.pins: list[str] = []

    def status(self, pin: str) -> AuthStatus:
        self.statuses += 1
        self.pins.append(pin)
        if self.error is not None:
            raise self.error
        return AuthStatus(self.logged_in, self.method if self.logged_in else "none")

    def start_login(self, pin: str, timeout) -> LoginAttempt:
        self.starts += 1
        self.child = FakeLoginChild()
        return LoginAttempt(self.url, self.child)

    def submit_code(self, attempt: LoginAttempt, code: str) -> None:
        attempt.child.write(code)

    def stop(self, attempt: LoginAttempt) -> None:
        attempt.child.stop()


class FakeLoginGate:
    """The start and launch gate: lets a launch through, or refuses as the real coordinator does."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls = 0

    def require_login(self) -> None:
        self.calls += 1
        if self.error is not None:
            raise self.error
