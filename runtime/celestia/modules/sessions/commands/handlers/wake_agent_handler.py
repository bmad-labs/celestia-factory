import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import ClassVar

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.models.presenters.wake_presenter import WakePresenter
from celestia.shared.domain.apis.claude_cli_api import ClaudeCliApi
from celestia.shared.domain.apis.doorbell_api import DoorbellApi
from celestia.shared.domain.apis.messaging_api import MessagingApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import WAKE_PROOF_WINDOW
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.doorbell import carried_line
from celestia.shared.domain.rules.doorbell import line as doorbell_line
from celestia.shared.domain.rules.health_digest import DEAF_SESSION_KEY
from celestia.shared.domain.rules.inbox import inbox_log, unacked
from celestia.shared.domain.rules.send_keys_gate import may_type_keys
from celestia.shared.domain.rules.session_message import user_turn_line
from celestia.shared.domain.rules.wake_policy import may_wake
from celestia.utils.factory_error import FactoryError

SOCKET = "socket"
BELL = "bell"
KEYS = "keys"
RUNGS = (SOCKET, BELL, KEYS)
CONTROL = "control.json"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class WakeState:
    """One wake in flight: the rung that landed, the items it rang for, and when it landed."""

    wake_id: str
    rung: str
    item_ids: frozenset[str]
    sent_at: datetime
    # The first rung that landed for this wake and item set; the deaf clock runs from here.
    first_sent_at: datetime


class WakeAgentHandler:
    """`WakeAgentCommand`: ring one Agent, one rung per call, stopping at the first proven one (AD-12).

    The ladder is the inbox socket, then the file doorbell, then a gated `send-keys`. A call sends at
    most one rung and returns, so the runner's one worker stays free and `celestia inbox` runs between
    ticks: a rung is proven by the Agent going `busy` or by an item it rang for being acked. A call
    inside `WAKE_PROOF_WINDOW` after the rung landed sends nothing; a later call escalates. A wake that
    carries a `message` of its own — a compaction step (D23) — is sent through the same three rungs and
    returns at the first that lands; the caller decides when to repeat it, so no proof is needed.
    """

    command_type: ClassVar[type[WakeAgentCommand]] = WakeAgentCommand

    def __init__(
        self,
        config: ConfigRepository,
        claude: ClaudeCliApi,
        tmux: TmuxApi,
        registry: RegistryRepository,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        messaging: MessagingApi,
        doorbell: DoorbellApi,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        proof_window: timedelta | None = None,
    ) -> None:
        self._config = config
        self._claude = claude
        self._tmux = tmux
        self._registry = registry
        self._records = records
        self._snapshots = snapshots
        self._messaging = messaging
        self._doorbell = doorbell
        self._health = health
        self._now = now
        self._proof_window = proof_window if proof_window is not None else WAKE_PROOF_WINDOW
        # Wake ids are counted per Agent in runner memory: the MVP has no ledger (AD-12).
        self._wakes: dict[str, int] = {}
        # One wake in flight per Agent; the tick drives it, so nothing waits here.
        self._states: dict[str, WakeState] = {}
        # The deaf clock of a wake that went back to its first rung, born again with the same items.
        self._started: dict[str, tuple[frozenset[str], datetime]] = {}
        # The last wake the handler proved, and the one health write per deaf cycle (D31).
        self._last_proven: dict[str, str] = {}
        self._reported: set[str] = set()
        # A wake that reached no rung logs once per Agent and item set, not on every tick of its ladder.
        self._no_rung_logged: dict[str, frozenset[str]] = {}

    def execute(self, command: WakeAgentCommand) -> WakePresenter:
        entry = self._entry(command.agent_id)
        if entry is None:
            self._states.pop(command.agent_id, None)
            self._forget(command.agent_id)
            logger.info("%s: no session to wake", command.agent_id)
            return WakePresenter(command.agent_id)
        pin = self._pin()
        if pin is None:
            return WakePresenter(command.agent_id)
        state = self._states.get(entry.agent_id)
        status = self._status(entry, pin)
        if status == SessionStatus.BUSY:
            # The Agent works: the rung that landed reached it. A busy Agent that stops growing is the
            # health digest's `hung-session` row, so no extra rung is added here.
            return self._done(entry.agent_id, state)
        if command.message is not None:
            return self._send_carried(entry, command.message, status)
        waiting = unacked(self._records.records(inbox_log(entry.agent_id)))
        if state is not None and state.item_ids - {record.id for record in waiting}:
            # An item the wake rang for was acked.
            return self._done(entry.agent_id, state)
        if not waiting:
            self._states.pop(entry.agent_id, None)
            self._forget(entry.agent_id)
            return WakePresenter(entry.agent_id)
        if status != SessionStatus.IDLE:
            logger.debug("%s: status %s, no wake", entry.agent_id, status)
            if status is not None:
                # A known blocked or waiting session is not deaf; an unread status keeps the evidence.
                self._forget(entry.agent_id)
            return WakePresenter(entry.agent_id, state.wake_id if state is not None else None)
        control = self._control()
        kinds = self._kinds(waiting)
        if command.item:
            kinds.append(command.item)
        if not may_wake(control.paused, kinds):
            return WakePresenter(entry.agent_id, state.wake_id if state is not None else None)
        item_ids = frozenset(record.id for record in waiting)
        if state is not None and state.item_ids != item_ids:
            # Other work waits now, so this wake is about other items: start again.
            self._states.pop(entry.agent_id, None)
            self._forget(entry.agent_id)
            state = None
        now = self._now()
        started = self._started.get(entry.agent_id)
        if state is None and (started is None or started[0] != item_ids):
            # A new item set starts its deaf clock at the first attempt, even when no rung lands, and
            # may report again: the old cycle's one write does not silence the new one (D31).
            self._started[entry.agent_id] = (item_ids, now)
            self._reported.discard(entry.agent_id)
        first_sent_at = self._first_sent(entry.agent_id, state, item_ids, now)
        self._report_deaf(entry, first_sent_at, now)
        if state is not None and now - state.sent_at < self._proof_window:
            return WakePresenter(entry.agent_id, state.wake_id)
        wake_id = state.wake_id if state is not None else self._next_wake_id(entry.agent_id)
        start = RUNGS.index(state.rung) + 1 if state is not None else 0
        if start == len(RUNGS):
            self._started[entry.agent_id] = (state.item_ids, state.first_sent_at)
            self._states.pop(entry.agent_id)
            logger.warning(
                "%s: wake %s stayed unproven after its last rung; the next tick starts again",
                entry.agent_id,
                wake_id,
            )
            return WakePresenter(entry.agent_id, wake_id)
        line = doorbell_line(wake_id)
        for rung in RUNGS[start:]:
            if self._send(rung, entry, line, control):
                self._states[entry.agent_id] = WakeState(wake_id, rung, item_ids, now, first_sent_at)
                return WakePresenter(entry.agent_id, wake_id, rung)
        if self._no_rung_logged.get(entry.agent_id) != item_ids:
            self._no_rung_logged[entry.agent_id] = item_ids
            logger.warning("%s: wake %s reached no rung", entry.agent_id, wake_id)
        return WakePresenter(entry.agent_id, wake_id)

    def _first_sent(
        self,
        agent_id: str,
        state: WakeState | None,
        item_ids: frozenset[str],
        now: datetime,
    ) -> datetime:
        """When this wake's deaf clock started: its first landed rung, or now for a new item set."""
        if state is not None:
            return state.first_sent_at
        started = self._started.get(agent_id)
        return started[1] if started is not None and started[0] == item_ids else now

    def _report_deaf(self, entry: Session, first_sent_at: datetime, now: datetime) -> None:
        """One `deaf-session` problem per cycle: the session is idle and its wake stays unproven (D31).

        A key another runner part cleared while the same items still wait is rebuilt, so a recovery that
        was not the wake's own does not leave the session silent.
        """
        if entry.agent_id in self._reported:
            if self._problem_open(entry.agent_id):
                return
            self._reported.discard(entry.agent_id)
        if now - first_sent_at < timedelta(minutes=self._deaf_wake_min()):
            return
        minutes = int((now - first_sent_at).total_seconds() // 60)
        last = self._last_proven.get(entry.agent_id, "none")
        message = f"{entry.agent_id} is idle; its wake {last} is still unproven after {minutes} minutes"
        try:
            self._health.add(f"{DEAF_SESSION_KEY}{entry.agent_id}", message, now)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the deaf-session problem did not write: %r", entry.agent_id, error)
            return
        self._reported.add(entry.agent_id)

    def _problem_open(self, agent_id: str) -> bool:
        """True while the deaf key is still in `registry/health.json`; a read fault keeps the guard."""
        try:
            return any(problem.key == f"{DEAF_SESSION_KEY}{agent_id}" for problem in self._health.problems())
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("%s: the health problems did not read: %r", agent_id, error)
            return True

    def _deaf_wake_min(self) -> int:
        """`deaf_wake_min`; a config that does not read keeps the default, so a wake still reports."""
        try:
            return self._config.load().factory.timeouts.deaf_wake_min
        except (AttributeError, FactoryError, KeyError, OSError, TypeError, ValueError) as error:
            logger.warning("factory.toml did not read; the deaf wait keeps its default: %r", error)
            return TimeoutSettings().deaf_wake_min

    def _forget(self, agent_id: str) -> None:
        """A proven wake, no waiting item, or other work ends the deaf cycle and clears its problem."""
        self._started.pop(agent_id, None)
        self._reported.discard(agent_id)
        self._no_rung_logged.pop(agent_id, None)
        try:
            self._health.remove(f"{DEAF_SESSION_KEY}{agent_id}")
        except (FactoryError, OSError) as error:
            logger.warning("%s: the deaf-session problem did not clear: %r", agent_id, error)

    def _done(self, agent_id: str, state: WakeState | None) -> WakePresenter:
        """The rung that landed was proven: forget the wake, and this call sends nothing."""
        self._states.pop(agent_id, None)
        if state is not None:
            self._last_proven[agent_id] = state.wake_id
        self._forget(agent_id)
        return WakePresenter(agent_id, state.wake_id if state is not None else None)

    def _send(self, rung: str, entry: Session, line: str, control: ControlState) -> bool:
        """True when the rung landed; a rung that cannot be sent at all falls through to the next one."""
        if rung == SOCKET:
            return self._send_socket(entry, line)
        if rung == BELL:
            return self._ring(entry.agent_id, line)
        return self._type_keys(entry, line, control)

    def _send_carried(self, entry: Session, message: str, status: str | None) -> WakePresenter:
        """One line the caller owns: the same rungs, and no proof, because the caller repeats it itself."""
        if status != SessionStatus.IDLE:
            logger.debug("%s: status %s, no carried line", entry.agent_id, status)
            return WakePresenter(entry.agent_id)
        control = self._control()
        if not may_wake(control.paused, []):
            return WakePresenter(entry.agent_id)
        wake_id = self._next_wake_id(entry.agent_id)
        line = carried_line(wake_id, message)
        for rung in RUNGS:
            if self._send(rung, entry, line, control):
                return WakePresenter(entry.agent_id, wake_id, rung)
        logger.warning("%s: the carried line %s reached no rung", entry.agent_id, wake_id)
        return WakePresenter(entry.agent_id, wake_id)

    def _send_socket(self, entry: Session, line: str) -> bool:
        if not entry.messaging_socket:
            return False
        try:
            self._messaging.send_line(entry.messaging_socket, user_turn_line(line), entry.messaging_token)
        except FactoryError as error:
            logger.warning("the inbox socket refused the wake, the bell comes next: %s", error.message)
            return False
        return True

    def _ring(self, agent_id: str, line: str) -> bool:
        try:
            self._doorbell.ring(agent_id, line)
        except FactoryError as error:
            logger.warning("the bell was not rung, the keys come next: %s", error.message)
            return False
        return True

    def _type_keys(self, entry: Session, line: str, control: ControlState) -> bool:
        """The last rung: only when nothing shows the User at the keyboard, scrolled back or drafting.

        The line and the Enter are two tmux events: one `send-keys` call that carries both lets Claude
        Code keep the line as a draft, so the wake lands typed and never submits.
        """
        try:
            allowed = may_type_keys(
                control,
                entry.agent_id,
                self._now(),
                self._tmux.last_client_activity(),
                self._tmux.pane_in_mode(entry.window_id),
                self._tmux.prompt_text(entry.window_id),
            )
            if not allowed:
                return False
            self._tmux.type_text(entry.window_id, line)
            self._tmux.press_enter(entry.window_id)
        except (FactoryError, OSError) as error:
            # A tmux that cannot answer keeps the rung shut; the next tick tries it again.
            logger.warning("%s: the keys were not sent: %r", entry.agent_id, error)
            return False
        return True

    def _entry(self, agent_id: str) -> Session | None:
        return next((session for session in self._registry.sessions() if session.agent_id == agent_id), None)

    def _pin(self) -> str | None:
        try:
            return self._config.load().factory.claude_code_version
        except FactoryError as error:
            logger.warning("no wake without the Claude Code pin: %s", error.message)
            return None

    def _status(self, entry: Session, pin: str) -> str | None:
        """The Agent's `claude agents --json` status, matched by pid; None when the call or the pid fails."""
        try:
            agents = self._claude.agents(pin)
        except FactoryError as error:
            logger.warning("%s: claude agents --json failed, no wake: %s", entry.agent_id, error.message)
            return None
        return next(
            (agent.status for agent in agents if agent.is_live and agent.pid == entry.pid),
            None,
        )

    def _control(self) -> ControlState:
        """The User's switches; a `control.json` that does not read holds and pauses nothing."""
        try:
            return ControlState.from_document(self._snapshots.read(CONTROL))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the Factory counts as running: %r", CONTROL, error)
            return ControlState()

    def _kinds(self, waiting: Sequence[Record]) -> list[str]:
        """The item kinds waiting, as the pause rule reads them."""
        return [kind for record in waiting if isinstance(kind := record.fields.get("item"), str)]

    def _next_wake_id(self, agent_id: str) -> str:
        count = self._wakes.get(agent_id, 0) + 1
        self._wakes[agent_id] = count
        return f"w-{count}"
