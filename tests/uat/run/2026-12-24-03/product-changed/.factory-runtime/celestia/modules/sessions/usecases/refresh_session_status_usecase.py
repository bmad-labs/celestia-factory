import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.models.requests.refresh_sessions_request import RefreshSessionsRequest
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.modules.sessions.usecases.relaunch import relaunch_command
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import (
    AGENTS_FAILURES_BEFORE_PROBLEM,
    LAUNCH_CRASH_WINDOW,
)
from celestia.shared.domain.entities.meter import moment_of
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import Shutdown, ShutdownMode
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.claude_config_repository import ClaudeConfigRepository
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.inbox import inbox_log, notice, summary
from celestia.shared.domain.rules.pane_end_line import closes_pane, pane_end_line
from celestia.shared.domain.rules.record_files import agent_dir
from celestia.shared.domain.rules.session_end import (
    recorded_end_reason,
    session_end_fields,
    session_end_request_id,
)
from celestia.shared.domain.rules.session_health import is_early_crash, verdict_for
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.session_verdict import EndReason
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

RUNNER = "runner"
# One key for both causes: the Agent list failing, and a session the runner stopped resuming (AD-1).
AGENTS_PROBLEM = "claude-agents"
# The Delivery Manager hears about every crash: it decides whether the Agent gets another launch.
DELIVERY_MANAGER = "delivery-manager"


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
        # The last tail read for each Agent: the health problem that opens a tick later still shows it.
        self._tails: dict[str, str] = {}
        self._stop = stop
        self._now = now
        self._agents_failures = 0
        # Early-crash retries of this runner process, per Agent: the state dies with the runner (AD-1).
        self._crashes: dict[str, int] = {}

    def execute(self, request: RefreshSessionsRequest) -> TickResponse:
        shutdown = self._stop.read()
        if _holds_the_tick(shutdown):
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
        tails: dict[str, str] = {}
        for entry in entries:
            try:
                step = shutdown.session(entry.agent_id) if shutdown is not None else None
                if shutdown is not None and shutdown.stopping and step is not None:
                    # The session stop's step records this end: a closed window here would write the
                    # reason first, and the step's own reason and save would never be kept (AD-1).
                    continue
                verdict = verdict_for(entry, agents, windows, self._crashes.get(entry.agent_id, 0))
                if verdict.kind == "live":
                    if self._follow(entry, verdict.status, now):
                        blocked.append(entry.agent_id)
                elif verdict.kind == "keep" and verdict.end_reason is not None:
                    # The retry budget is spent: record the end, and resume it never.
                    record, fresh = self._end(entry, verdict.end_reason, now)
                    if fresh:
                        ended.append(entry.agent_id)
                    stopped.append(entry.agent_id)
                    if verdict.end_reason == "crash" and fresh:
                        tails[entry.agent_id] = self._report_crash(entry, record, now)
                    self._end_pane(entry, record)
                elif verdict.end_reason is not None:
                    record, fresh = self._end(entry, verdict.end_reason, now)
                    if not fresh:
                        # An Agent's own process wrote this end (`story-end`): its pane still takes the line.
                        self._end_pane(entry, record)
                        continue
                    ended.append(entry.agent_id)
                    if verdict.end_reason == "crash":
                        # Read the lines and tell the DM before the pane takes its end line.
                        tails[entry.agent_id] = self._report_crash(entry, record, now)
                    self._end_pane(entry, record)
                    if entry.role is Role.DEV:
                        # Its worktree is one Story's and the registry holds no `cwd`: only a new
                        # session brings it back, and the reconcile dispatches that one (AD-1, D5).
                        continue
                    if self._resume(entry, now):
                        resumed.append(entry.agent_id)
            except (FactoryError, OSError) as error:
                # One entry never stops the rest of the tick; the next tick tries it again.
                logger.warning("%s: the tick left this session alone: %s", entry.agent_id, error)
        self._record_health(stopped, tails, now)
        return TickResponse(len(entries), tuple(blocked), tuple(ended), tuple(resumed))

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
            # The session runs again: its last crash's tail is no longer news.
            self._tails.pop(entry.agent_id, None)
        if status is None or status == entry.status:
            return False
        self._registry.save(replace(entry, status=status))
        return status == SessionStatus.BLOCKED

    def _end(self, entry: Session, end_reason: EndReason, now: datetime) -> tuple[Record, bool]:
        """Append `session.ended` once per launch; the flag is False when an earlier tick wrote it.

        Its marker in the request id makes later ticks idempotent, and only the first one tells the DM.
        """
        fields = session_end_fields(entry, end_reason, final_save=False)
        request_id = session_end_request_id(entry)
        path = f"{agent_dir(entry.agent_id)}/sessions.jsonl"
        existing = self._records.find_by_request_id(path, request_id)
        if existing is not None:
            # A later tick can name another reason for the same launch: the first record stands.
            return existing, False
        try:
            return self._records.append(
                path, Record.create(RUNNER, "session.ended", request_id, fields, now)
            ), True
        except FactoryError as error:
            if error.error_code is not ErrorCode.REQUEST_ID_REUSED:
                raise
            first = self._records.find_by_request_id(path, request_id)
            if first is None:
                raise
            return first, False

    def _end_pane(self, entry: Session, record: Record) -> None:
        """Close a finished session's pane; keep any other with its end line, from the record (RD-5)."""
        reason = recorded_end_reason(record)
        try:
            if closes_pane(reason):
                self._tmux.close_session_pane(entry.window_id, entry.session_id, entry.pid)
                return
            line = pane_end_line(reason, moment_of(record.time) or self._now())
            if not self._tmux.print_pane_end(entry.window_id, entry.session_id, line, entry.pid):
                logger.debug("%s: window %s was already gone", entry.agent_id, entry.window_id)
        except (FactoryError, OSError) as error:
            logger.warning("%s: window %s was not kept or closed: %r", entry.agent_id, entry.window_id, error)

    def _report_crash(self, entry: Session, record: Record, now: datetime) -> str:
        """Keep the pane's last lines and tell the Delivery Manager; a gone pane keeps nothing.

        The tail goes into the health problem message only: no record kind holds a pane's output, and the
        inbox is committed (`04-egress-api/tmux.md`, `pane_tail`).
        """
        try:
            tail = self._tmux.pane_tail(entry.window_id)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the pane tail did not read: %r", entry.agent_id, error)
            tail = ""
        self._tails[entry.agent_id] = tail
        self._notice_crash(entry, record, tail, now)
        return tail

    def _notice_crash(self, entry: Session, record: Record, tail: str, now: datetime) -> None:
        """One `notice` points at the ended record and rings the Delivery Manager (D10, AD-12).

        The summary is fixed text: the state commit pushes this inbox file to the product repo, and a
        pane's last lines can hold anything the session printed.
        """
        text = (
            f"{entry.agent_id} crashed; its pane's last lines are kept by the runner"
            if tail.strip()
            else f"{entry.agent_id} crashed"
        )
        try:
            self._records.append(
                inbox_log(DELIVERY_MANAGER),
                notice(
                    DELIVERY_MANAGER,
                    f"runner:notice:crash:{entry.session_id}:{entry.marker}",
                    record.id,
                    summary(text),
                    now,
                ),
            )
            self._bus.execute(WakeAgentCommand(DELIVERY_MANAGER, "notice"))
        except (FactoryError, OSError) as error:
            # The end is recorded already; the DM reads it on the next wake or `celestia status`.
            logger.warning("the crash notice to the Delivery Manager failed: %r", error)

    def _resume(self, entry: Session, now: datetime) -> bool:
        """Send the launch command of the session; a refusal is logged and the next tick retries it.

        A session with no transcript starts fresh (04-egress-api/claude-cli.md): `--resume` of it would fail.
        """
        command = relaunch_command(
            entry.agent_id,
            entry.role,
            entry.session_id,
            self._home,
            self._claude_config,
            entry.holdout_read,
        )
        if command is None:
            return False
        early = is_early_crash(entry.started_at, now, LAUNCH_CRASH_WINDOW)
        try:
            self._bus.execute(command)
        except FactoryError as error:
            if early:
                # The launch gave up: spend the budget now, so the next tick records the end and opens
                # the health problem instead of retrying a launch that cannot start.
                self._crashes[entry.agent_id] = self._crashes.get(entry.agent_id, 0) + 1
                logger.warning(
                    "%s: the resume was refused; the retry budget is spent: %s",
                    entry.agent_id,
                    error.message,
                )
                return False
            logger.warning(
                "%s: the resume was refused, the next tick retries it: %s", entry.agent_id, error.message
            )
            return False
        # The retry budget belongs to the Agent: a start without a transcript gets a new session id.
        if early:
            self._crashes[entry.agent_id] = self._crashes.get(entry.agent_id, 0) + 1
        return True

    def _record_health(self, stopped: list[str], tails: dict[str, str], now: datetime) -> None:
        """Hold the problem open while a session stays stopped; the first good tick without one closes it."""
        if not stopped:
            self._write(lambda: self._health.remove(AGENTS_PROBLEM))
            return
        window = int(LAUNCH_CRASH_WINDOW.total_seconds())
        message = (
            f"{', '.join(stopped)} ended within {window} s of its start twice; the runner does not resume it"
        )
        # The pane's last lines are the only account of a crash; no record kind carries them.
        kept = {**self._tails, **tails}
        last_lines = "; ".join(
            f"{agent_id}: {kept[agent_id].strip()}" for agent_id in stopped if kept.get(agent_id, "").strip()
        )
        if last_lines:
            message = f"{message}. Last lines: {last_lines}"
        else:
            # The tail is read on the tick that ended the session; a later tick keeps what that one wrote.
            open_problem = next(
                (problem for problem in self._health.problems() if problem.key == AGENTS_PROBLEM), None
            )
            if open_problem is not None and "Last lines:" in open_problem.message:
                message = open_problem.message
        self._write(lambda: self._health.add(AGENTS_PROBLEM, message, now))

    def _write(self, write: Callable[[], None]) -> None:
        """A broken health file never stops the tick, as with the timers."""
        try:
            write()
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)


def _holds_the_tick(shutdown: Shutdown | None) -> bool:
    """True when every session is in the record's hands: a factory stop or a restart (AD-1, Story 1.17)."""
    return shutdown is not None and shutdown.stopping and shutdown.mode is not ShutdownMode.SESSION
