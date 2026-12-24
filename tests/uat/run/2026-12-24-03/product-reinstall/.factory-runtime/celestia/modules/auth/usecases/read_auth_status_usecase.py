from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.auth.models.presenters.login_presenter import LoginPresenter
from celestia.shared.domain.apis.claude_auth_api import ClaudeAuthApi
from celestia.shared.domain.rules.login_state import login_state


class ReadAuthStatusUseCase:
    """`auth.status`: the sign-in state without a runner (FR-44).

    It reads `claude auth status --json` through the pin it was given, because a machine that has
    never run `celestia start` has no Factory config to load. It reads no `registry/login.json`,
    starts no login child, and returns no `url`: the authorize URL exists only while a runner holds
    a waiting login.
    """

    def __init__(
        self,
        auth: ClaudeAuthApi,
        pin: str,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._auth = auth
        self._pin = pin
        self._now = now

    def execute(self) -> LoginPresenter:
        status = self._auth.status(self._pin)
        return LoginPresenter(login_state(status.logged_in, None, self._now()))
