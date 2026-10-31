from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.memory.models.presenters.record_written_presenter import RecordWrittenPresenter
from celestia.modules.memory.models.requests.retire_memory_request import RetireMemoryRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.agent_memory import RETIRED
from celestia.shared.domain.rules.record_files import record_globs, record_source
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

MEMORY = "memory"


class RetireMemoryUseCase:
    """`agent.memory.retire`: append a `memory.retired` record; the note itself stays in the log.

    An id this Agent never wrote is still recorded: the boot read ignores a retirement of a note it does
    not hold. An id another Agent wrote is refused (`CF303`), because only the owner retires its notes.
    """

    def __init__(
        self,
        records: RecordRepository,
        factory_root: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._factory_root = factory_root
        self._now = now

    def execute(self, request: RetireMemoryRequest) -> RecordWrittenPresenter:
        path = record_source(MEMORY, agent_id=request.agent_id)
        assert path is not None
        if self._another_agents_note(path, request.retires):
            raise FactoryError(ErrorCode.NOT_OWNER, f"{request.retires}: another Agent wrote that note")
        fields = {"retires": request.retires, "reason": request.reason}
        record = Record.create(request.agent_id, RETIRED, request.request_id, fields, self._now())
        return RecordWrittenPresenter(self._records.append(path, record).id)

    def _another_agents_note(self, own_path: str, note_id: str) -> bool:
        for pattern in record_globs(MEMORY):
            for file_path in sorted(self._factory_root.glob(pattern)):
                path = file_path.relative_to(self._factory_root).as_posix()
                if path != own_path and any(record.id == note_id for record in self._records.records(path)):
                    return True
        return False
