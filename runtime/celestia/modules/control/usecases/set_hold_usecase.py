import logging
import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.set_hold_request import SetHoldRequest
from celestia.modules.control.usecases.control_file import read_control, write_control
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import SHARED_ROLES
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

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
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._snapshots = snapshots
        self._registry = registry
        self._config = config
        self._health = health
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
        holds = state.holds | {agent_id} if request.hold else state.holds - {agent_id}
        write_control(self._snapshots, replace(state, holds=frozenset(holds)), now)
        name = _display_name(agent_id, sessions, names)
        summary = f"{name} is on hold." if request.hold else f"{name} is released."
        return FactoryStatusPresenter.of(
            "paused" if state.paused else "running", summary, self._health.problems()
        )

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
