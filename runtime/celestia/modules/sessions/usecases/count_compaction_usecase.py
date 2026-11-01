from dataclasses import replace

from celestia.modules.sessions.models.presenters.compaction_presenter import CompactionPresenter
from celestia.modules.sessions.models.requests.count_compaction_request import CountCompactionRequest
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.repositories.compaction_state_repository import CompactionStateRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

AUTO = "auto"


class CountCompactionUseCase:
    """`hook.pre-compact`: count one compaction on the session's registry entry (AD-1, D23).

    Every report counts toward the Profile's `max_compactions` restart limit. One is unplanned when Claude
    Code started it by itself (`auto`), or when the session was not at the step the runner sent with a
    checkpoint in hand: that is the one unplanned count the daily review and the status read.
    """

    def __init__(self, registry: RegistryRepository, states: CompactionStateRepository) -> None:
        self._registry = registry
        self._states = states

    def execute(self, request: CountCompactionRequest) -> CompactionPresenter:
        session = next(
            (entry for entry in self._registry.sessions() if entry.agent_id == request.agent_id), None
        )
        if session is None:
            raise FactoryError(
                ErrorCode.SESSION_NOT_FACTORY, f"{request.agent_id} runs no session to count a compaction on"
            )
        counted = replace(
            session,
            compactions=session.compactions + 1,
            compactions_unplanned=session.compactions_unplanned
            + (0 if self._planned(session, request) else 1),
        )
        self._registry.save(counted)
        return CompactionPresenter(counted.compactions, counted.compactions_unplanned)

    def _planned(self, session: Session, request: CountCompactionRequest) -> bool:
        """True when the runner sent `/compact` after a checkpoint and Claude Code obeyed it."""
        if request.trigger == AUTO:
            return False
        state = self._states.read(session.session_id)
        if state is None:
            return False
        return state.phase is CompactionPhase.COMPACT_SENT and state.last_checkpoint_id is not None
