from celestia.modules.memory.models.presenters.memory_presenter import (
    NO_NOTES,
    MemoryPresenter,
)
from celestia.modules.memory.models.requests.list_memory_request import ListMemoryRequest
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.agent_memory import active_notes
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.record_read import OUTPUT_TOKEN_CAP, fit
from celestia.utils.error_codes import ErrorCode

MEMORY = "memory"


class ListMemoryUseCase:
    """`agent.memory.list`: the caller's active notes, newest first, under the 25,000-token cap.

    The API gives the call no page field, so the cap is the only bound: a long Memory answers its newest
    notes that fit and names the cut, the way a records page does (Story 2.3).
    """

    def __init__(self, records: RecordRepository) -> None:
        self._records = records

    def execute(self, request: ListMemoryRequest) -> MemoryPresenter:
        path = record_source(MEMORY, agent_id=request.agent_id)
        assert path is not None
        notes = active_notes(self._records.records(path))
        if not notes:
            return MemoryPresenter(message=NO_NOTES)
        kept, stopped = fit(notes)
        return MemoryPresenter(tuple(kept), _message(len(kept), len(notes), stopped))


def _message(kept: int, active: int, stopped: bool) -> str:
    if not stopped:
        return ErrorCode.OK.message
    return f"Stopped at the {OUTPUT_TOKEN_CAP:,}-token cap: returned the newest {kept} of {active} notes"
