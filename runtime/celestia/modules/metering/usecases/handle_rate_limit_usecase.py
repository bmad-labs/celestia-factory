import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.metering.models.requests.handle_rate_limit_request import HandleRateLimitRequest
from celestia.modules.metering.models.responses.meter_response import MeterResponse
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.claude_auth_api import ClaudeAuthApi
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.control import (
    DEFAULT_PAUSE_REASON,
    LOGIN_PAUSE_REASON,
    PLAN_PAUSE_REASON,
    ControlState,
)
from celestia.shared.domain.entities.meter import moment_of
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.enums.budget_guard_reason import BudgetGuardReason
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.meter_repository import MeterRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.escalation import KEEP_PAUSED_OPTION, RUNNER
from celestia.shared.domain.rules.health_digest import CLAUDE_LOGIN
from celestia.utils.factory_error import FactoryError

RATE_LIMIT = "rate_limit"
AUTHENTICATION_FAILED = "authentication_failed"
SCOPE = "rate-limit"
REASON = PLAN_PAUSE_REASON
NOTICE = "The plan rate limit is reached: finish your current step, then wait for the reset."
SCOPE_LOGIN = "claude-login"
REASON_LOGIN = LOGIN_PAUSE_REASON
NOTICE_LOGIN = "The Factory's Claude Code login is gone: finish your current step, then wait for the login."
LOGIN_WORK = (
    "The Factory builds your product with a team of AI Agents. Each Agent is a Claude Code session with one "
    "job, so the Factory needs its own login to Claude Code."
)
LOGIN_QUESTION = "Can you log the Factory in to Claude Code again?"
LOGIN_CONTEXT = (
    "The Factory's login to Claude Code is gone, so no Agent can work. The Factory is now paused: it starts "
    "no work until the login is back. Finished work is safe."
)
LOGIN_STEPS = ("The login was lost", "The Factory paused", "You log in again", "The work goes on")
LOGIN_CURRENT_STEP = 3
LOGIN_EFFECTS = (
    "The Factory sees the new login and starts the work again.",
    "No Agent works until you run `celestia resume`, even when the login is back.",
)
LOGIN_DETAILS = (
    "A turn ended with `authentication_failed`, and `claude auth status` answered `loggedIn: false`."
)
LOGIN_OPTION = "I ran `celestia login`"
LOGIN_KEEP = KEEP_PAUSED_OPTION
LOGIN_RECOMMENDATION = (
    "The work cannot go on without the login. In a terminal in your product folder, run `celestia login` and "
    "open the page it prints. If the page shows a code, run `celestia login --code <code>`."
)
LOGIN_DEFAULT = "The Factory stays paused."
OUTAGE_KEY = "runner:claude-login:"
DIGEST = "%Y-%m-%dT%H:%M"
BUDGET = "budget.json"
CONTROL = "control.json"

logger = logging.getLogger(__name__)


class HandleRateLimitUseCase:
    """`hook.stop-failure`: a plan limit is a wait, never a crash (AD-13, R10).

    On `rate_limit` the Factory pauses every Agent until the earliest `resets_at` it knows, from the
    hook or from the meter readings. The wait's end is recorded in `budget.json` so the meter pass can
    resume the Factory after it. On `authentication_failed` the login is read: a lost login pauses the
    Factory, writes one health problem and asks the User once (AD-13, AD-25). Any other failure is only
    logged: the runner never treats it as an exit and never touches the pause.
    """

    def __init__(
        self,
        bus: CommandBus,
        meters: MeterRepository,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        auth: ClaudeAuthApi,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._bus = bus
        self._meters = meters
        self._snapshots = snapshots
        self._config = config
        self._auth = auth
        self._health = health
        self._now = now

    def execute(self, request: HandleRateLimitRequest) -> MeterResponse:
        if request.error == AUTHENTICATION_FAILED:
            return self._login_lost(request.session_id)
        if request.error != RATE_LIMIT:
            logger.warning(
                "%s: the turn failed with %r; not a plan limit, so nothing pauses",
                request.session_id,
                request.error,
            )
            return MeterResponse()
        now = self._now()
        until = moment_of(request.resets_at) or self._earliest_reset(now)
        # The pause comes first: recording its end is the half that can be lost.
        self._bus.execute(PauseFactoryCommand(SCOPE, REASON, NOTICE))
        self._record(until, now)
        return MeterResponse(guard=str(BudgetGuard.RATE_LIMITED))

    def _login_lost(self, session_id: str) -> MeterResponse:
        """A failed turn reads the login: only a real logout pauses, and one outage asks once."""
        now = self._now()
        try:
            status = self._auth.status(self._config.load().factory.claude_code_version)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning(
                "%s: the turn failed with %r but the login state did not read; nothing pauses: %r",
                session_id,
                AUTHENTICATION_FAILED,
                error,
            )
            return MeterResponse()
        if status.logged_in:
            logger.warning(
                "%s: the turn failed with %r but the login is present; nothing pauses",
                session_id,
                AUTHENTICATION_FAILED,
            )
            return MeterResponse()
        started = self._outage_start(now)
        state = self._control()
        if state is None or not state.paused:
            self._bus.execute(PauseFactoryCommand(SCOPE_LOGIN, REASON_LOGIN, NOTICE_LOGIN))
        elif state.pause_reason not in (REASON_LOGIN, DEFAULT_PAUSE_REASON):
            # The login loss outranks a plan pause in the words; the User's own reason outranks both.
            self._bus.execute(
                PauseFactoryCommand(SCOPE_LOGIN, REASON_LOGIN, NOTICE_LOGIN, replace_existing=True)
            )
        self._health.add(CLAUDE_LOGIN, REASON_LOGIN, started)
        self._bus.execute(
            OpenEscalationCommand(
                agent_id=RUNNER,
                role=Role.OPERATIONS_DIRECTOR,
                request_id=f"{OUTAGE_KEY}{started:{DIGEST}}",
                escalation_kind=EscalationKind.RESCUE,
                question=LOGIN_QUESTION,
                context=LOGIN_CONTEXT,
                options=(LOGIN_OPTION, LOGIN_KEEP),
                recommendation=LOGIN_RECOMMENDATION,
                default=LOGIN_DEFAULT,
                default_safe=True,
                work=LOGIN_WORK,
                steps=LOGIN_STEPS,
                current_step=LOGIN_CURRENT_STEP,
                option_effects=LOGIN_EFFECTS,
                recommended_option=1,
                details=LOGIN_DETAILS,
            )
        )
        return MeterResponse()

    def _outage_start(self, now: datetime) -> datetime:
        """When this outage began: the health problem's `since`, the login pause, else `now`."""
        for problem in self._health.problems():
            if problem.key == CLAUDE_LOGIN:
                return problem.since
        state = self._control()
        if state is not None and state.paused and state.pause_reason == REASON_LOGIN:
            return state.paused_at or now
        return now

    def _control(self) -> ControlState | None:
        try:
            return ControlState.from_document(self._snapshots.read(CONTROL))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read: %r", CONTROL, error)
            return None

    def _earliest_reset(self, now: datetime) -> datetime | None:
        """The earliest plan window reset still ahead, across every reading the runner can see."""
        resets = [
            window.resets_at
            for reading in self._meters.readings()
            for window in (reading.five_hour, reading.seven_day)
            if window is not None and window.resets_at > now
        ]
        return min(resets) if resets else None

    def _record(self, until: datetime | None, now: datetime) -> None:
        """Put `rate_limited_until` in `budget.json`; a budget the pass will write needs no record."""
        try:
            budget = self._stored() or self._empty_budget(now)
            if budget is None:
                return
            waited = replace(
                budget,
                guard=BudgetGuard.RATE_LIMITED,
                guard_reason=BudgetGuardReason.PLAN,
                rate_limited_until=until,
                updated_at=now,
            )
            self._snapshots.replace(BUDGET, waited.to_document())
        except (FactoryError, OSError, ValueError) as error:
            logger.warning(
                "the rate-limit wait was not recorded in %s; it ends only when the User resumes: %r",
                BUDGET,
                error,
            )

    def _stored(self) -> Budget | None:
        try:
            return Budget.from_document(self._snapshots.read(BUDGET))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read: %r", BUDGET, error)
            return None

    def _empty_budget(self, now: datetime) -> Budget | None:
        try:
            line = float(self._config.load().factory.budget_usd_per_day)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("the daily budget did not read; the wait has no recorded end: %r", error)
            return None
        return Budget(
            day=now.astimezone().date().isoformat(),
            budget_usd=line,
            spent_usd=0.0,
            by_role={},
            guard=BudgetGuard.NORMAL,
            updated_at=now,
        )
