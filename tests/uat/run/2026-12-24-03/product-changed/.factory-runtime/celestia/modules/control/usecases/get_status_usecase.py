import logging
from datetime import UTC, datetime

from celestia.modules.control.models.presenters.status_presenter import (
    AgentStatusView,
    EndedStep,
    StatusPresenter,
)
from celestia.modules.control.models.requests.get_status_request import GetStatusRequest
from celestia.modules.control.usecases.control_file import read_control
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import Shutdown, ShutdownMode, ShutdownPhase
from celestia.shared.domain.enums.agent_state import AgentState
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.display_names import display_name_index
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, escalations_from
from celestia.shared.domain.rules.status_summary import agent_state, summarize
from celestia.utils.factory_error import FactoryError

BUDGET = "budget.json"
LABS_LOG = "labs.jsonl"

logger = logging.getLogger(__name__)


class GetStatusUseCase:
    """`control.status`: the Factory in plain words, from the registry, `control.json`, `budget.json` and the
    health file, and nothing that can block.

    The stop record decides first: `stopped` once every session of a stop ended, so `celestia stop` polls
    this answer and boots the launchd job out after the shutdown, not during it.
    """

    def __init__(
        self,
        health: HealthProblemRepository,
        stop: StopRepository,
        registry: RegistryRepository,
        snapshots: SnapshotRepository,
        records: RecordRepository,
        config: ConfigRepository,
        runtime_sha: str | None,
    ) -> None:
        self._health = health
        self._stop = stop
        self._registry = registry
        self._snapshots = snapshots
        self._records = records
        self._config = config
        self._runtime_sha = runtime_sha

    def execute(self, request: GetStatusRequest) -> StatusPresenter:
        problems = self._health.problems()
        control = read_control(self._snapshots)
        budget = self._budget()
        sessions = self._registry.sessions()
        shutdown = self._stop.read()
        ended = _ended_steps(shutdown)
        names = self._display_names()
        agents = _agent_views(sessions, control.holds, names) + _ended_views(
            ended, sessions, control.holds, names
        )
        state, word = _state(shutdown, control.paused)
        open_escalations = self._open_escalations()
        share = budget.spend_share() if budget is not None else 0.0
        guard = budget.guard if budget is not None else BudgetGuard.NORMAL
        summary = summarize(
            word,
            [agent.state for agent in agents],
            [agent.display_name for agent in agents if agent.state is AgentState.BLOCKED],
            share,
            guard,
            len(problems),
            open_escalations,
            control.pause_reason,
        )
        return StatusPresenter(
            state=state,
            summary=summary,
            agents=agents,
            budget_used=round(share, 4),
            open_escalations=open_escalations,
            guard=guard,
            health_problems=tuple(problem.message for problem in problems),
            runtime_sha=self._runtime_sha,
            ended=ended,
        )

    def _display_names(self) -> dict[str, str]:
        """Fixed id to display name for an ended Agent; an unreadable Term Set leaves the id alone."""
        try:
            term_set = self._config.load().term_set
            labs = self._records.records(LABS_LOG)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("the ended Agents' display names did not read: %r", error)
            return {}
        return {fixed_id: name for name, fixed_id in display_name_index(term_set, labs).items()}

    def _open_escalations(self) -> int:
        """How many Escalations wait for the User; a log that cannot read counts none."""
        try:
            records = self._records.records(ESCALATION_LOG)
        except (FactoryError, OSError) as error:
            logger.warning("%s did not read, the status counts no question: %r", ESCALATION_LOG, error)
            return 0
        return sum(1 for escalation in escalations_from(records) if escalation.is_open)

    def _budget(self) -> Budget | None:
        """Today's budget; a missing or unreadable file reads as nothing spent and no guard."""
        try:
            return Budget.from_document(self._snapshots.read(BUDGET))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the status shows nothing spent: %r", BUDGET, error)
            return None


def _state(shutdown: Shutdown | None, paused: bool) -> tuple[str, str]:
    """The design's `state` and the word the summary starts with: a stop outranks a pause."""
    if shutdown is not None and shutdown.mode is not ShutdownMode.STOP:
        # One session ends or restarts, for a Lab destroy: the Factory is neither stopping nor stopped.
        shutdown = None
    if shutdown is not None and shutdown.stopping:
        return "running", "stopping"
    if shutdown is not None:
        return "stopped", "stopped"
    if paused:
        return "paused", "paused"
    return "running", "running"


def _ended_steps(shutdown: Shutdown | None) -> tuple[EndedStep, ...]:
    """Each Agent a Factory stop terminated, in the order its step was written (C30).

    A restart or a Lab destroy ends sessions too, but it stops nothing, so only a `stop` record answers
    here. A `DONE` step the stop never signalled has no `term_at` and is left out; an unreadable record
    answers nothing and never an error.
    """
    if shutdown is None or shutdown.mode is not ShutdownMode.STOP:
        return ()
    return tuple(
        EndedStep(step.agent_id, step.end_reason, _date(step.term_at))
        for step in shutdown.sessions
        if step.phase is ShutdownPhase.DONE and step.term_at is not None
    )


def _ended_views(
    ended: tuple[EndedStep, ...],
    sessions: list[Session],
    holds: frozenset[str],
    names: dict[str, str],
) -> tuple[AgentStatusView, ...]:
    """A `down` row per ended Agent, so the CLI can print its display name from the same answer.

    An ended Agent a hold already names keeps that one row; a second row would duplicate the id and hide
    which name is real.
    """
    live = {session.agent_id for session in sessions}
    return tuple(
        AgentStatusView(
            step.agent_id, names.get(step.agent_id, step.agent_id), "down", False, AgentState.DOWN
        )
        for step in ended
        if step.agent_id not in live and step.agent_id not in holds
    )


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _agent_views(
    sessions: list[Session], holds: frozenset[str], names: dict[str, str]
) -> tuple[AgentStatusView, ...]:
    """One entry per registered Agent, then a hold whose Agent has no session (a stopped Factory keeps it)."""
    views = []
    for session in sessions:
        held = session.agent_id in holds
        views.append(
            AgentStatusView(
                agent_id=session.agent_id,
                display_name=session.display_name,
                status=str(session.status),
                hold=held,
                state=agent_state(session.status, held),
            )
        )
    known = {session.agent_id for session in sessions}
    views.extend(
        AgentStatusView(agent_id, names.get(agent_id, agent_id), "down", True, AgentState.HELD)
        for agent_id in sorted(holds - known)
    )
    return tuple(views)
