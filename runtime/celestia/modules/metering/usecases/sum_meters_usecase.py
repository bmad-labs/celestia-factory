import logging
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.control.commands.resume_factory_command import ResumeFactoryCommand
from celestia.modules.help.usecases.close_escalation_usecase import CloseEscalationUseCase
from celestia.modules.metering.models.requests.sum_meters_request import SumMetersRequest
from celestia.modules.metering.models.responses.meter_response import MeterResponse
from celestia.modules.metering.usecases.cost_inputs import newest_starts, session_starts
from celestia.modules.metering.usecases.handle_rate_limit_usecase import (
    DIGEST,
    NOTICE,
    NOTICE_LOGIN,
    OUTAGE_KEY,
    REASON_LOGIN,
    SCOPE,
    SCOPE_LOGIN,
)
from celestia.modules.metering.usecases.handle_rate_limit_usecase import REASON as RATE_LIMIT_REASON
from celestia.modules.metering.usecases.notices import send_notice
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.claude_auth_api import ClaudeAuthApi
from celestia.shared.domain.constants.limits import (
    CLAIM_STOP_SHARE,
    COST_HISTORY_DAYS,
    METER_READING_MAX_AGE,
)
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.control import (
    BUDGET_PAUSE_REASON,
    LOGIN_RESUMED,
    LOGIN_RUNNING,
    LOGIN_STAYS_PAUSED,
    ControlState,
    ResumeDecision,
)
from celestia.shared.domain.entities.meter import MeterBaseline, MeterReading, MeterState, RateWindow
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.enums.budget_guard_reason import BudgetGuardReason
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.meter_repository import MeterRepository
from celestia.shared.domain.repositories.meter_state_repository import MeterStateRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.budget_guard import spend_guard, spend_guard_reason
from celestia.shared.domain.rules.escalation import CLOSED, ESCALATION_LOG, OPENED
from celestia.shared.domain.rules.health_digest import CLAUDE_LOGIN
from celestia.shared.domain.types.auth_status import AuthStatus
from celestia.utils.factory_error import FactoryError

# `.factory/` names, as `06-data-modeling/` writes them.
CONTROL = "control.json"
BUDGET = "budget.json"
FINISH_STEP = "Today's budget is spent: finish your current step and wait for the next day or the User."
DELIVERY_MANAGER = "delivery-manager"
GUARD_NOTICE = (
    "The budget guard is on: ask the User once today to raise the budget, or to wait (safe default)."
)
BUDGET_SCOPE = "budget"
BUDGET_NOTICE = "The daily budget is spent: finish your current step, then wait for the next day or the User."

logger = logging.getLogger(__name__)


class SumMetersUseCase:
    """The meter pass (AD-13): sum every reading into `budget.json`, then act on the guard.

    The spend of the day is each session's cumulative reading minus its baseline: a session first seen
    with a reading of today starts at $0, one first seen with an earlier reading starts at that reading
    (RD-3), a new local day starts every baseline at its current reading, and a reading that dropped
    starts a new baseline and is logged. Only a reading younger than
    `METER_READING_MAX_AGE` moves a plan window; the spend counts every reading of the day, because
    money spent is spent even when its session is gone. A write happens only when the document
    changes, because every snapshot version of `budget.json` is kept in `.factory/archive/`.
    """

    def __init__(
        self,
        meters: MeterRepository,
        baselines: MeterStateRepository,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        registry: RegistryRepository,
        records: RecordRepository,
        bus: CommandBus,
        auth: ClaudeAuthApi,
        health: HealthProblemRepository,
        close_escalation: CloseEscalationUseCase,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._meters = meters
        self._baselines = baselines
        self._snapshots = snapshots
        self._config = config
        self._registry = registry
        self._records = records
        self._bus = bus
        self._auth = auth
        self._health = health
        self._close_escalation = close_escalation
        self._now = now

    def execute(self, request: SumMetersRequest) -> MeterResponse:
        now = self._now()
        today = now.astimezone().date().isoformat()
        stored = self._stored()
        line = self._line(stored, today)
        if line is None:
            return MeterResponse()
        readings = {reading.session_id: reading for reading in self._meters.readings()}
        previous = self._baselines.read()
        state, spent_usd, by_role = self._day(previous, readings, today)
        self._save_state(previous, state)
        budget = Budget(
            day=today,
            budget_usd=line,
            spent_usd=spent_usd,
            by_role=by_role,
            guard=BudgetGuard.NORMAL,
            updated_at=now,
            five_hour=self._window(
                readings, now, stored.five_hour if stored else None, lambda reading: reading.five_hour
            ),
            seven_day=self._window(
                readings, now, stored.seven_day if stored else None, lambda reading: reading.seven_day
            ),
            history=self._history(stored, today, by_role),
        )
        guard, reason, until = self._guard(budget, stored, now)
        budget = replace(budget, guard=guard, guard_reason=reason, rate_limited_until=until)
        self._write(stored, budget)
        noticed = self._notice_finish_step(budget, now, today)
        self._notice_guard(budget, now, today)
        login_known, login_status = self._login_state()
        resumed = self._release_rate_limit(budget, stored, login_known, login_status)
        resumed = self._release_claude_login(budget, now, login_known, login_status, resumed) or resumed
        return MeterResponse(spent_usd, str(guard), noticed, resumed)

    def _line(self, stored: Budget | None, today: str) -> float | None:
        """Today's budget: the one copied at day start, or `budget_usd_per_day` when the User raised it.

        A raise counts at once, because the User answers a stopped day with it; a lower value waits for the
        next day. A config that does not load on a new day writes no `budget.json`: the runner already
        reports it as a health problem, and a line of 0 would refuse every claim for a reason the User
        cannot see.
        """
        copied = stored.budget_usd if stored is not None and stored.day == today else None
        try:
            configured = float(self._config.load().factory.budget_usd_per_day)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("the daily budget did not read: %r", error)
            return copied
        return configured if copied is None else max(copied, configured)

    def _stored(self) -> Budget | None:
        try:
            return Budget.from_document(self._snapshots.read(BUDGET))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the day starts again: %r", BUDGET, error)
            return None

    def _history(
        self, stored: Budget | None, today: str, by_role: Mapping[str, float]
    ) -> dict[str, dict[str, float]]:
        """Today's spend per Role replaces its day; a day older than the retention is dropped (AD-13).

        A Story merges a day or more after its first move, so the day totals it splits stay for a month.
        """
        kept = {day: dict(roles) for day, roles in (stored.history.items() if stored else ())}
        oldest = (date.fromisoformat(today) - timedelta(days=COST_HISTORY_DAYS - 1)).isoformat()
        history = {day: roles for day, roles in kept.items() if day >= oldest}
        history[today] = dict(sorted(by_role.items()))
        return dict(sorted(history.items()))

    def _day(
        self, state: MeterState | None, readings: Mapping[str, MeterReading], today: str
    ) -> tuple[MeterState, float, dict[str, float]]:
        previous = state.sessions if state is not None else {}
        registered = (
            {session.session_id: str(session.role) for session in self._registry.sessions()}
            if readings
            else {}
        )
        started = self._started_roles() if any(name not in registered for name in readings) else {}
        sessions: dict[str, MeterBaseline] = {}
        by_role: dict[str, float] = {}
        spent_usd = 0.0
        for session_id, reading in readings.items():
            baseline = self._baseline(
                session_id, reading, previous.get(session_id), today, registered, started
            )
            sessions[session_id] = baseline
            spend = baseline.spend_usd()
            spent_usd += spend
            if baseline.role is not None:
                by_role[baseline.role] = round(by_role.get(baseline.role, 0.0) + spend, 4)
        return MeterState(today, sessions), round(spent_usd, 4), by_role

    def _baseline(
        self,
        session_id: str,
        reading: MeterReading,
        old: MeterBaseline | None,
        today: str,
        registered: Mapping[str, str],
        started: Mapping[str, str],
    ) -> MeterBaseline:
        role = self._role(session_id, old, registered, started)
        if old is None:
            # A reading written before today is money already spent: it starts at itself, adding $0.
            written = reading.written_at.astimezone().date().isoformat()
            baseline = reading.cost_usd if written < today else 0.0
            return MeterBaseline(reading.cost_usd, baseline, today, role)
        if old.day != today:
            # The first reading of a new day: today's spend starts here (at most one refresh late).
            return MeterBaseline(reading.cost_usd, reading.cost_usd, today, role)
        if reading.cost_usd < old.cost_usd:
            logger.warning(
                "%s: the meter reading dropped from $%.2f to $%.2f; a new baseline starts",
                session_id,
                old.cost_usd,
                reading.cost_usd,
            )
            return MeterBaseline(reading.cost_usd, reading.cost_usd, today, role)
        return MeterBaseline(reading.cost_usd, old.baseline_usd, today, role)

    def _role(
        self,
        session_id: str,
        old: MeterBaseline | None,
        registered: Mapping[str, str],
        started: Mapping[str, str],
    ) -> str | None:
        """The Role of the session now; one no longer registered keeps the Role of its own start line."""
        role = registered.get(session_id) or started.get(session_id)
        if role is not None:
            return role
        return old.role if old is not None else None

    def _started_roles(self) -> dict[str, str]:
        """The Role of every session the `sessions.jsonl` lines name, newest start per id."""
        return {
            start.session_id: str(start.role)
            for start in newest_starts(session_starts(self._records))
            if start.role is not None
        }

    def _save_state(self, previous: MeterState | None, state: MeterState) -> None:
        if previous == state:
            return
        try:
            self._baselines.save(state)
        except (FactoryError, OSError) as error:
            logger.warning("the meter baselines were not saved: %r", error)

    def _window(
        self,
        readings: Mapping[str, MeterReading],
        now: datetime,
        stored: RateWindow | None,
        pick: Callable[[MeterReading], RateWindow | None],
    ) -> RateWindow | None:
        """The highest plan window every fresh reading reports, else the last one the runner saw.

        A window whose reset has passed is no window: its `used_pct` counted the window before this one.
        """
        fresh = [
            window
            for reading in readings.values()
            if reading.is_fresh(now, METER_READING_MAX_AGE)
            if (window := pick(reading)) is not None
        ]
        window = max(fresh, key=lambda reported: reported.used_pct) if fresh else stored
        return window if window is not None and window.resets_at > now else None

    def _guard(
        self, budget: Budget, stored: Budget | None, now: datetime
    ) -> tuple[BudgetGuard, BudgetGuardReason | None, datetime | None]:
        """The guard on: a plan-limit wait first, then the spend the rule decides."""
        if stored is not None and stored.guard is BudgetGuard.RATE_LIMITED:
            until = stored.rate_limited_until
            if until is not None:
                if now < until:
                    return BudgetGuard.RATE_LIMITED, BudgetGuardReason.PLAN, until
            elif not self._windows_recovered(budget):
                return BudgetGuard.RATE_LIMITED, BudgetGuardReason.PLAN, None
        return spend_guard(budget), spend_guard_reason(budget), None

    def _windows_recovered(self, budget: Budget) -> bool:
        """True when a plan window is back under the claim share.

        A wait with no known reset ends on that evidence only: no window at all is not evidence of a
        reset, so the pause holds until the status line reports one, or the User resumes.
        """
        windows = [window for window in (budget.five_hour, budget.seven_day) if window is not None]
        return bool(windows) and all(window.used_pct < CLAIM_STOP_SHARE * 100 for window in windows)

    def _write(self, stored: Budget | None, budget: Budget) -> None:
        document = budget.to_document()
        if stored is not None:
            previous = stored.to_document()
            previous.pop("updated_at")
            document.pop("updated_at")
            if previous == document:
                return
        try:
            self._snapshots.replace(BUDGET, budget.to_document())
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("%s was not written: %r", BUDGET, error)

    def _notice_finish_step(self, budget: Budget, now: datetime, today: str) -> tuple[str, ...]:
        """At 100 %, every Agent is told once for the day to finish its step and wait (AD-13)."""
        if budget.guard is not BudgetGuard.STEPS_STOPPED:
            return ()
        noticed = []
        for session in self._registry.sessions():
            try:
                sent = send_notice(
                    self._records,
                    self._bus,
                    session.agent_id,
                    f"runner:notice:finish-step:{session.agent_id}:{today}",
                    FINISH_STEP,
                    now,
                )
            except Exception as error:  # noqa: BLE001 -- one Agent never stops the meter pass
                logger.warning("%s: the finish-step notice failed: %r", session.agent_id, error)
                continue
            if sent:
                noticed.append(session.agent_id)
        return tuple(noticed)

    def _notice_guard(self, budget: Budget, now: datetime, today: str) -> None:
        """One notice per day tells the Delivery Manager to ask the User, raise or wait (FR-16, NFR-3).

        The words name neither the guard nor the numbers: the item points at `budget.json`, and one
        sentence that never changes keeps the day's one notice from colliding on its request id.
        """
        if budget.guard is BudgetGuard.NORMAL:
            return
        try:
            send_notice(
                self._records,
                self._bus,
                DELIVERY_MANAGER,
                f"runner:notice:budget-guard:{today}",
                GUARD_NOTICE,
                now,
            )
        except Exception as error:  # noqa: BLE001 -- one notice never stops the meter pass
            logger.warning("the budget guard notice to the DM failed: %r", error)

    def _release_rate_limit(
        self,
        budget: Budget,
        stored: Budget | None,
        login_known: bool,
        login_status: AuthStatus | None,
    ) -> bool:
        """After the reset, the pause the rate limit took ends through `control.resume` (AD-13).

        A lost login holds it instead: the plan wait hands its pause to the login reason, and the
        Factory stays paused so a reset never wakes Agents into failing turns (N4).
        """
        if stored is None or stored.guard is not BudgetGuard.RATE_LIMITED:
            return False
        if budget.guard is BudgetGuard.RATE_LIMITED:
            return False
        state = self._paused_state()
        if state is None or not state.paused or state.pause_reason != RATE_LIMIT_REASON:
            return False
        if not login_known:
            login_status = self._auth_status()
        decision = state.resume_decision(RATE_LIMIT_REASON, budget.guard, login_status)
        if decision.relabel_login:
            self._bus.execute(
                PauseFactoryCommand(SCOPE_LOGIN, REASON_LOGIN, NOTICE_LOGIN, replace_existing=True)
            )
            return False
        if not decision.resume:
            return False
        try:
            self._bus.execute(ResumeFactoryCommand())
        except Exception as error:  # noqa: BLE001 -- the next tick tries again
            logger.warning("the Factory was not resumed after the rate limit: %r", error)
            return False
        return True

    def _release_claude_login(
        self,
        budget: Budget,
        now: datetime,
        login_known: bool,
        login_status: AuthStatus | None,
        resumed_before: bool,
    ) -> bool:
        """A login that is back ends the pause it took, closes its Escalation and removes its problem.

        The auth state is read once per tick, and only while an outage shows: the `claude-login`
        problem, the login pause, or an open login Escalation. The cleanup happens whatever ended the
        pause, so a manual resume still closes the Escalation. A guard that holds keeps the pause and
        takes its own reason, so the status names the guard. The close comment is chosen from the state
        the tick leaves, including a resume an earlier release made. A failed GitHub write is logged and
        never blocks the resume.
        """
        if not login_known or login_status is None or not login_status.logged_in:
            return False
        state = self._paused_state()
        decision = (
            state.resume_decision(REASON_LOGIN, budget.guard, login_status)
            if state is not None
            else ResumeDecision(False, True, False, None, LOGIN_STAYS_PAUSED)
        )
        if decision.relabel_reason is not None:
            scope = SCOPE if decision.relabel_reason != BUDGET_PAUSE_REASON else BUDGET_SCOPE
            notice = NOTICE if decision.relabel_reason != BUDGET_PAUSE_REASON else BUDGET_NOTICE
            self._bus.execute(
                PauseFactoryCommand(scope, decision.relabel_reason, notice, replace_existing=True)
            )
        if state is not None and not state.paused:
            outcome = LOGIN_RUNNING
        else:
            resumed = decision.resume or resumed_before
            outcome = LOGIN_RESUMED if resumed else decision.outcome
        if decision.cleanup:
            key = self._open_login_request_id() or f"{OUTAGE_KEY}{self._outage_start(now):{DIGEST}}"
            try:
                self._close_escalation.close_resolved(key, f"{key}:closed", outcome)
            except (FactoryError, OSError) as error:
                logger.warning("the login Escalation did not close; the Factory resumes anyway: %r", error)
            try:
                self._health.remove(CLAUDE_LOGIN)
            except (FactoryError, OSError) as error:
                logger.warning("the claude-login health problem was not removed: %r", error)
        if not decision.resume:
            return False
        try:
            self._bus.execute(ResumeFactoryCommand())
        except Exception as error:  # noqa: BLE001 -- the next tick tries again
            logger.warning("the Factory was not resumed after the login: %r", error)
            return False
        return True

    def _login_state(self) -> tuple[bool, AuthStatus | None]:
        """Whether a login outage shows, and the one auth read of this tick when it does."""
        if not self._login_outage_open():
            return False, None
        return True, self._auth_status()

    def _auth_status(self) -> AuthStatus | None:
        """One `claude auth status` read; None when it does not read, and the pause then stays."""
        try:
            return self._auth.status(self._config.load().factory.claude_code_version)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("the login state did not read; the pause stays: %r", error)
            return None

    def _login_outage_open(self) -> bool:
        """True while the login outage shows in the health file, the pause, or the Escalation log."""
        if any(problem.key == CLAUDE_LOGIN for problem in self._health.problems()):
            return True
        state = self._paused_state()
        if state is not None and state.paused and state.pause_reason == REASON_LOGIN:
            return True
        return self._open_login_request_id() is not None

    def _open_login_request_id(self) -> str | None:
        """The request id of the one open login Escalation the runner opened, if it did."""
        opened = {
            record.id: record
            for record in self._records.records(ESCALATION_LOG)
            if record.kind == OPENED and record.request_id.startswith(OUTAGE_KEY)
        }
        closed = {
            record.fields.get("escalation_id")
            for record in self._records.records(ESCALATION_LOG)
            if record.kind == CLOSED
        }
        return next((record.request_id for key, record in opened.items() if key not in closed), None)

    def _paused_state(self) -> ControlState | None:
        """`control.json` as a state, or None when it does not read."""
        try:
            return ControlState.from_document(self._snapshots.read(CONTROL))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read: %r", CONTROL, error)
            return None

    def _outage_start(self, now: datetime) -> datetime:
        """When the login outage began: the health problem's `since`, else the login pause, else `now`."""
        for problem in self._health.problems():
            if problem.key == CLAUDE_LOGIN:
                return problem.since
        state = self._paused_state()
        if state is not None and state.paused and state.pause_reason == REASON_LOGIN:
            return state.paused_at or now
        return now
