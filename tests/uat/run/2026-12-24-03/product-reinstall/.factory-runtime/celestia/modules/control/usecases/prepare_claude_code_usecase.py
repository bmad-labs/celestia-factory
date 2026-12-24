import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.control.models.requests.prepare_claude_code_request import (
    PrepareClaudeCodeRequest,
)
from celestia.shared.domain.apis.claude_install_api import ClaudeInstallApi
from celestia.shared.domain.apis.smoke_test_api import SmokeTestApi
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.rules.smoke_checks import failure_message
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

# The health problem of a pinned version that failed its smoke test; `celestia status` counts it.
SMOKE_PROBLEM = "claude-smoke"


class PrepareClaudeCodeUseCase:
    """The Factory-owned Claude Code of the pin: installed, apart from the User's, and proved (AD-22).

    A new pin installs beside the version a session still runs. A pin with no passing smoke run is tested
    before anything launches; a failed test refuses the start with `CF606` and leaves every running Agent
    on the version it runs.
    """

    def __init__(
        self,
        config: ConfigRepository,
        install: ClaudeInstallApi,
        smoke: SmokeTestApi,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._config = config
        self._install = install
        self._smoke = smoke
        self._health = health
        self._now = now

    def execute(self, request: PrepareClaudeCodeRequest) -> str:
        """Return the pin once its install answers it and its smoke test passed."""
        pin = self._config.load().factory.claude_code_version
        self._install_pin(pin)
        self._prove_pin(pin)
        # Only a proved pin lets an older install go: a failed smoke test keeps every version (AD-22).
        self._install.prune(pin)
        return pin

    def _install_pin(self, pin: str) -> None:
        """A missing or foreign install is replaced; a failed install is `CF605`, as a wrong version is."""
        if self._install.installed(pin):
            return
        logger.info("installing Claude Code %s at %s", pin, self._install.binary(pin))
        self._install.install(pin)
        if not self._install.installed(pin):
            raise FactoryError(
                ErrorCode.CLAUDE_VERSION_MISMATCH,
                f"{self._install.binary(pin)} did not answer the pinned {pin} after its install; "
                "check npm and start again",
            )

    def _prove_pin(self, pin: str) -> None:
        """Run the smoke test once per pin; a failure keeps the old version and opens a health problem."""
        if self._smoke.passed(pin):
            self._health.remove(SMOKE_PROBLEM)
            return
        report = self._smoke.run(pin)
        if report.passed:
            self._health.remove(SMOKE_PROBLEM)
            return
        failure = report.failure
        message = failure_message(pin, failure) if failure is not None else f"{pin} failed the smoke test"
        self._health.add(SMOKE_PROBLEM, message, self._now())
        raise FactoryError(ErrorCode.SMOKE_TEST_FAILED, message)
