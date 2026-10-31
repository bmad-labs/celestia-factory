from dataclasses import replace

from celestia.modules.sessions.models.presenters.compaction_presenter import CompactionPresenter
from celestia.modules.sessions.models.requests.count_compaction_request import CountCompactionRequest
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

AUTO = "auto"


class CountCompactionUseCase:
    """`hook.pre-compact`: count one compaction on the session's registry entry (AD-1, D23).

    Every report counts toward the Profile's `max_compactions` restart limit; an `auto` one also counts as
    unplanned, which the daily review reads. A report of a session the runner does not run is refused.
    """

    def __init__(self, registry: RegistryRepository) -> None:
        self._registry = registry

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
            compactions_unplanned=session.compactions_unplanned + (1 if request.trigger == AUTO else 0),
        )
        self._registry.save(counted)
        return CompactionPresenter(counted.compactions, counted.compactions_unplanned)
