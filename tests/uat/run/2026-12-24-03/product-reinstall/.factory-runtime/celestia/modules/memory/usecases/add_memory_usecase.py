from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.memory.models.presenters.record_written_presenter import RecordWrittenPresenter
from celestia.modules.memory.models.requests.add_memory_request import AddMemoryRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.agent_memory import ADDED
from celestia.shared.domain.rules.record_files import record_source

MEMORY = "memory"


class AddMemoryUseCase:
    """`agent.memory.add`: append one `memory.added` note to the caller's own Memory (FR-36)."""

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: AddMemoryRequest) -> RecordWrittenPresenter:
        path = record_source(MEMORY, agent_id=request.agent_id)
        assert path is not None
        record = Record.create(request.agent_id, ADDED, request.request_id, _fields(request), self._now())
        return RecordWrittenPresenter(self._records.append(path, record).id)


def _fields(request: AddMemoryRequest) -> dict[str, Any]:
    fields: dict[str, Any] = {"topic": request.topic, "text": request.text}
    if request.evidence:
        fields["evidence"] = list(request.evidence)
    return fields
