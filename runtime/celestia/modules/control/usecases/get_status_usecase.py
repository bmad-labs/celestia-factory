import logging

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
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, escalations_from
from celestia.shared.domain.rules.status_summary import agent_state, summarize
from celestia.utils.factory_error import FactoryError

BUDGET = "budget.json"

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
        runtime_sha: str | None,
    ) -> None:
        self._health = health
        self._stop = stop
        self._registry = registry
        self._snapshots = snapshots
        self._records = records
        self._runtime_sha = runtime_sha

    def execute(self, request: GetStatusRequest) -> StatusPresenter:
        problems = self._health.problems()
        control = read_control(self._snapshots)
        budget = self._budget()
        agents = _agent_views(self._registry.sessions(), control.holds)
        shutdown = self._stop.read()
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
            ended=_ended_steps(shutdown),
        )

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
    """Each Agent a Factory stop ended, in the order its step was written (G2).

    A restart or a Lab destroy ends sessions too, but it stops nothing, so only a `stop` record answers
    here. An unreadable record answers nothing and never an error.
    """
    if shutdown is None or shutdown.mode is not ShutdownMode.STOP:
        return ()
    return tuple(
        EndedStep(step.agent_id, step.end_reason, step.final_save)
        for step in shutdown.sessions
        if step.phase is ShutdownPhase.DONE
    )


def _agent_views(sessions: list[Session], holds: frozenset[str]) -> tuple[AgentStatusView, ...]:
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
        AgentStatusView(agent_id, agent_id, "down", True, AgentState.HELD)
        for agent_id in sorted(holds - known)
    )
    return tuple(views)
