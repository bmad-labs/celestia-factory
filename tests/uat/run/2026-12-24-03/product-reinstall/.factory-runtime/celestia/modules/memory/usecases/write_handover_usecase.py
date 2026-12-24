from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.memory.models.presenters.record_written_presenter import RecordWrittenPresenter
from celestia.modules.memory.models.requests.write_handover_request import WriteHandoverRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import record_source

HANDOVER = "handover"
KIND = "handover.written"


class WriteHandoverUseCase:
    """`agent.handover.write`: append one note to the caller's own Handover log (AD-2, FR-35).

    The store refuses a note whose fields break the handover schema -- an unknown `scope`, or an `epic`
    note with no `work_unit` -- and a request id reused with other fields with `CF104`; a repeat with the
    same fields returns the first record. The answer's `record_id` is what a checkpoint doorbell names.
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: WriteHandoverRequest) -> RecordWrittenPresenter:
        path = record_source(HANDOVER, agent_id=request.agent_id)
        assert path is not None
        record = Record.create(request.agent_id, KIND, request.request_id, _fields(request), self._now())
        return RecordWrittenPresenter(self._records.append(path, record).id)


def _fields(request: WriteHandoverRequest) -> dict[str, Any]:
    fields: dict[str, Any] = {"scope": request.scope, "text": request.text}
    if request.work_unit:
        fields["work_unit"] = request.work_unit
    if request.story_id:
        fields["story_id"] = request.story_id
    return fields
