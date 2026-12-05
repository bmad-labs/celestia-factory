import logging
import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.set_hold_request import SetHoldRequest
from celestia.modules.control.usecases.control_file import read_control, write_control
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import SHARED_ROLES
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.inbox import RUNNER, inbox_log
from celestia.shared.domain.rules.prompt_draft import prompt_line_text
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DRAFT_CLEARED = "hold.draft-cleared"
DRAFT_TEXT_LIMIT = 4000
EMPTY_DRAFT = "(empty prompt line)"

LAB_MEMBER_ID = re.compile(r"lab-[1-9]\d*-(dev|validator)")
SHARED_IDS = frozenset(str(role) for role in SHARED_ROLES)

logger = logging.getLogger(__name__)


class SetHoldUseCase:
    """`control.hold`: set or clear one Agent's `hold` flag in `control.json` (AD-12).

    The User names a fixed id or a display name; the registry and the active Term Set resolve it, so a
    `send-keys` wake is never typed into a pane the User is using.
    """

    def __init__(
        self,
        snapshots: SnapshotRepository,
        registry: RegistryRepository,
        config: ConfigRepository,
        health: HealthProblemRepository,
        tmux: TmuxApi,
        records: RecordRepository,
        stop: StopRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._snapshots = snapshots
        self._registry = registry
        self._config = config
        self._health = health
        self._tmux = tmux
        self._records = records
        self._stop = stop
        self._now = now

    def execute(self, request: SetHoldRequest) -> FactoryStatusPresenter:
        now = self._now()
        sessions = self._registry.sessions()
        names, config_error = self._names()
        agent_id = _resolve(request.agent_id, sessions, names)
        if agent_id is None:
            if config_error is not None:
                raise config_error
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                f"control.hold: no Agent {request.agent_id!r}; use a fixed id or a display name",
            )
        state = read_control(self._snapshots)
        holds = state.holds
        if request.hold is not None:
            holds = holds | {agent_id} if request.hold else holds - {agent_id}
        name = _display_name(agent_id, sessions, names)
        cleared = False
        if request.clear_draft:
            self._clear_draft(agent_id, sessions, now)
            cleared = True
        if holds != state.holds:
            write_control(self._snapshots, replace(state, holds=frozenset(holds)), now)
        summary = _summary(name, request.hold, cleared)
        return FactoryStatusPresenter.of(
            "paused" if state.paused else "running", summary, self._health.problems()
        )

    def _clear_draft(self, agent_id: str, sessions: list[Session], now: datetime) -> None:
        """Record an idle Agent's draft, then clear it; a refused record sends no key (RD-2).

        The record is the safety artifact, so it comes before `Escape` and `C-u`: a failed append leaves
        the line untouched. A scrolled pane or an unreadable prompt line is refused `CF302`, because
        either could clear text the record would not hold. `Escape` and `C-u` clear the whole draft,
        including any head the record marks `earlier lines omitted`. A repeat in the same second returns
        the first record and presses no key; a changed text under that request id is the same outcome,
        not `CF104` after a clear.
        """
        entry = next((session for session in sessions if session.agent_id == agent_id), None)
        if entry is None:
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                f"control.hold: no Agent {agent_id!r}; use a fixed id or a display name",
            )
        shutdown = self._stop.read()
        if entry.status is not SessionStatus.IDLE or (shutdown is not None and shutdown.stopping):
            raise FactoryError(
                ErrorCode.STATE_MOVE_INVALID,
                f"control.hold: {agent_id} is not idle, so its draft is not cleared",
            )
        if self._tmux.pane_in_mode(entry.window_id):
            raise FactoryError(
                ErrorCode.STATE_MOVE_INVALID,
                f"control.hold: {agent_id}'s pane is scrolled, so its draft cannot be read",
            )
        text = prompt_line_text(self._tmux.prompt_text(entry.window_id))
        if text is None:
            raise FactoryError(
                ErrorCode.STATE_MOVE_INVALID,
                f"control.hold: {agent_id}'s prompt line could not be read, so its draft is not cleared",
            )
        record = Record.create(
            RUNNER,
            DRAFT_CLEARED,
            f"{RUNNER}:hold:draft-cleared:{agent_id}:{now:%Y-%m-%dT%H:%M:%S}",
            {
                "agent_id": agent_id,
                "session_id": entry.session_id,
                "text": text[:DRAFT_TEXT_LIMIT] or EMPTY_DRAFT,
            },
            now,
        )
        try:
            saved = self._records.append(inbox_log(agent_id), record)
        except FactoryError as error:
            if error.error_code is not ErrorCode.REQUEST_ID_REUSED:
                raise
            return
        if saved.id != record.id:
            return
        self._tmux.press_key(entry.window_id, "Escape")
        self._tmux.clear_line(entry.window_id)

    def _names(self) -> tuple[dict[str, str], FactoryError | None]:
        """Fixed id to display name from the active Term Set, and the refusal that stopped it.

        A bad config still lets a fixed id, a shared id or a session's display name resolve. Only a name
        the Term Set would have resolved raises the config refusal, never a `CF102` that hides it.
        """
        try:
            return dict(self._config.load().term_set.display_names), None
        except (FactoryError, OSError, ValueError) as error:
            logger.warning(
                "the Term Set did not read, so a display name comes from a session only: %s", error
            )
            return {}, error if isinstance(error, FactoryError) else None


def _resolve(given: str, sessions: list[Session], names: dict[str, str]) -> str | None:
    """The fixed id the User named: a session's display name, a fixed id, or a Term Set name."""
    for session in sessions:
        if session.display_name == given:
            return session.agent_id
    if given in SHARED_IDS or LAB_MEMBER_ID.fullmatch(given):
        return given
    return next((fixed_id for fixed_id, name in names.items() if name == given), None)


def _display_name(agent_id: str, sessions: list[Session], names: dict[str, str]) -> str:
    for session in sessions:
        if session.agent_id == agent_id:
            return session.display_name
    return names.get(agent_id, agent_id)


def _summary(name: str, hold: bool | None, cleared: bool) -> str:
    """What the User hears: the draft text is in the record, and the flag moved only when asked."""
    if cleared and hold is None:
        return f"{name}'s draft was cleared; the hold flag did not change."
    if cleared:
        return f"{name}'s draft was cleared and {name} is {'on hold' if hold else 'released'}."
    return f"{name} is on hold." if hold else f"{name} is released."
