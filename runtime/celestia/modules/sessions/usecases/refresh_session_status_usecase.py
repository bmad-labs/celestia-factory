import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.models.requests.refresh_sessions_request import RefreshSessionsRequest
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import (
    AGENTS_FAILURES_BEFORE_PROBLEM,
    LAUNCH_CRASH_WINDOW,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import SHARED_ROLES
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.claude_config_repository import ClaudeConfigRepository
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.first_prompt import first_prompt
from celestia.shared.domain.rules.session_health import is_early_crash, verdict_for
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.session_verdict import EndReason
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUNNER = "runner"
# One key for both causes: the Agent list failing, and a session the runner stopped resuming (AD-1).
AGENTS_PROBLEM = "claude-agents"


class RefreshSessionStatusUseCase:
    """`tick`: follow every registered session in `claude agents --json` and the tmux windows (AD-1, AD-12).

    A live session takes its Agent's status, and `waiting` becomes `blocked` with no wake. A session whose
    window is gone or whose pane is dead is recorded `session.ended` and resumed with the same launch
    command. It never wakes a session and never sends a key.
    """

    def __init__(
        self,
        config: ConfigRepository,
        claude: ClaudeCliApi,
        tmux: TmuxApi,
        registry: RegistryRepository,
        claude_config: ClaudeConfigRepository,
        records: RecordRepository,
        bus: CommandBus,
        health: HealthProblemRepository,
        home: FactoryHome,
        stop: StopRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._config = config
        self._claude = claude
        self._tmux = tmux
        self._registry = registry
        self._claude_config = claude_config
        self._records = records
        self._bus = bus
        self._health = health
        self._home = home
        self._stop = stop
        self._now = now
        self._agents_failures = 0
        # Early-crash retries of this runner process, per Agent: the state dies with the runner (AD-1).
        self._crashes: dict[str, int] = {}
        # Lab Roles this runner already warned about: their worktrees belong to Epic 4.
        self._lab_skipped: set[str] = set()

    def execute(self, request: RefreshSessionsRequest) -> TickResponse:
        if self._stopping():
            # A killed pane in a stop is not a crash: the stop's own tick records its end and removes
            # its registry entry, and nothing may resume it.
            return TickResponse(statuses_kept=True)
        pin = self._pin()
        if pin is None:
            return TickResponse(statuses_kept=True)
        try:
            entries = self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, every session status is kept: %s", error)
            return TickResponse(statuses_kept=True)
        try:
            agents = self._claude.agents(pin)
        except FactoryError as error:
            return self._agents_failed(entries, error)
        self._agents_failures = 0
        try:
            windows = self._tmux.windows()
        except (FactoryError, OSError) as error:
            logger.warning("the tmux windows did not read, every session status is kept: %s", error)
            return TickResponse(len(entries), statuses_kept=True)
        now = self._now()
        blocked: list[str] = []
        ended: list[str] = []
        resumed: list[str] = []
        stopped: list[str] = []
        for entry in entries:
            if entry.role not in SHARED_ROLES:
                self._skip_lab(entry)
                continue
            try:
                verdict = verdict_for(entry, agents, windows, self._crashes.get(entry.agent_id, 0))
                if verdict.kind == "live":
                    if self._follow(entry, verdict.status, now):
                        blocked.append(entry.agent_id)
                elif verdict.kind == "keep" and verdict.end_reason is not None:
                    # The retry budget is spent: record the end, and resume it never.
                    self._end(entry, verdict.end_reason, now)
                    ended.append(entry.agent_id)
                    stopped.append(entry.agent_id)
                elif verdict.end_reason is not None:
                    self._end(entry, verdict.end_reason, now)
                    ended.append(entry.agent_id)
                    if verdict.end_reason == "crash":
                        # A dead pane leaves its window behind: the runner would collect one per crash.
                        self._tmux.kill_window(entry.window_id)
                    if self._resume(entry, now):
                        resumed.append(entry.agent_id)
            except (FactoryError, OSError) as error:
                # One entry never stops the rest of the tick; the next tick tries it again.
                logger.warning("%s: the tick left this session alone: %s", entry.agent_id, error)
        self._record_health(stopped, now)
        return TickResponse(len(entries), tuple(blocked), tuple(ended), tuple(resumed))

    def _stopping(self) -> bool:
        shutdown = self._stop.read()
        return shutdown is not None and shutdown.stopping

    def _pin(self) -> str | None:
        """The pinned Claude Code version; a bad config has its own `config` problem and keeps the statuses."""
        try:
            return self._config.load().factory.claude_code_version
        except FactoryError as error:
            logger.warning("every session status is kept: %s", error.message)
            return None

    def _agents_failed(self, entries: list[Session], error: FactoryError) -> TickResponse:
        """Keep the last statuses; the second failure in a row opens health problem `claude-agents`."""
        self._agents_failures += 1
        if self._agents_failures >= AGENTS_FAILURES_BEFORE_PROBLEM:
            failures = self._agents_failures
            message = f"claude agents --json failed {failures} times in a row: {error.message}"
            self._write(lambda: self._health.add(AGENTS_PROBLEM, message, self._now()))
        logger.warning("claude agents --json failed, every session status is kept: %s", error.message)
        return TickResponse(len(entries), statuses_kept=True)

    def _follow(self, entry: Session, status: SessionStatus | None, now: datetime) -> bool:
        """Save the Agent's status when it changed; True when the entry is now newly `blocked`.

        A live session past the crash window proved its start worked, so its retry budget is clear.
        """
        if not is_early_crash(entry.started_at, now, LAUNCH_CRASH_WINDOW):
            self._crashes.pop(entry.agent_id, None)
        if status is None or status == entry.status:
            return False
        self._registry.save(replace(entry, status=status))
        return status == SessionStatus.BLOCKED

    def _skip_lab(self, entry: Session) -> None:
        """A Lab Role's worktree is not `work/<role>`, so Epic 4 owns its recovery; log each Agent once."""
        if entry.agent_id in self._lab_skipped:
            return
        self._lab_skipped.add(entry.agent_id)
        logger.warning(
            "%s: a %s session has no shared worktree; the tick leaves it alone",
            entry.agent_id,
            entry.role,
        )

    def _end(self, entry: Session, end_reason: EndReason, now: datetime) -> None:
        """Append `session.ended` once per launch: its marker in the request id makes later ticks idempotent."""
        fields = {
            "agent_id": entry.agent_id,
            "session_id": entry.session_id,
            "end_reason": end_reason,
            "compactions": entry.compactions,
            # A closed tab and a crash both run no final save (AD-1).
            "final_save": False,
        }
        request_id = f"runner:session:{entry.session_id}:end:{entry.marker}"
        record = Record.create(RUNNER, "session.ended", request_id, fields, now)
        self._records.append(f"agents/{entry.agent_id}/sessions.jsonl", record)

    def _resume(self, entry: Session, now: datetime) -> bool:
        """Send the launch command of the session; a refusal is logged and the next tick retries it.

        A session with no transcript starts fresh (04-egress-api/claude-cli.md): `--resume` of it would fail.
        """
        cwd = self._home.work / entry.role
        resume_session_id = (
            entry.session_id if self._claude_config.has_transcript(cwd, entry.session_id) else None
        )
        command = LaunchSessionCommand(
            agent_id=entry.agent_id,
            role=entry.role,
            cwd=cwd,
            first_prompt=first_prompt(entry.role),
            resume_session_id=resume_session_id,
        )
        early = is_early_crash(entry.started_at, now, LAUNCH_CRASH_WINDOW)
        try:
            self._bus.execute(command)
        except FactoryError as error:
            logger.warning(
                "%s: the resume was refused, the next tick retries it: %s", entry.agent_id, error.message
            )
            return False
        # The retry budget belongs to the Agent: a start without a transcript gets a new session id.
        if early:
            self._crashes[entry.agent_id] = self._crashes.get(entry.agent_id, 0) + 1
        return True

    def _record_health(self, stopped: list[str], now: datetime) -> None:
        """Hold the problem open while a session stays stopped; the first good tick without one closes it."""
        if not stopped:
            self._write(lambda: self._health.remove(AGENTS_PROBLEM))
            return
        window = int(LAUNCH_CRASH_WINDOW.total_seconds())
        message = (
            f"{', '.join(stopped)} ended within {window} s of its start twice; the runner does not resume it"
        )
        self._write(lambda: self._health.add(AGENTS_PROBLEM, message, now))

    def _write(self, write: Callable[[], None]) -> None:
        """A broken health file never stops the tick, as with the timers."""
        try:
            write()
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)
