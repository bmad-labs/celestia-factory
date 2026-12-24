from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.memory.models.presenters.record_written_presenter import RecordWrittenPresenter
from celestia.modules.memory.models.requests.add_diary_entry_request import AddDiaryEntryRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import record_source

DIARY = "diary"


class AddDiaryEntryUseCase:
    """`agent.diary.add`: append one `diary.*` record to the caller's own Diary (AD-2, FR-21).

    The store refuses a record whose fields break its schema, and a request id reused with other fields
    with `CF104`; a repeat with the same fields returns the first record.
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: AddDiaryEntryRequest) -> RecordWrittenPresenter:
        path = record_source(DIARY, agent_id=request.agent_id)
        assert path is not None
        record = Record.create(
            request.agent_id, request.kind, request.request_id, _fields(request), self._now()
        )
        return RecordWrittenPresenter(self._records.append(path, record).id)


def _fields(request: AddDiaryEntryRequest) -> dict[str, Any]:
    fields: dict[str, Any] = {"text": request.text}
    if request.reason:
        fields["reason"] = request.reason
    if request.story_id:
        fields["story_id"] = request.story_id
    if request.refs:
        fields["refs"] = list(request.refs)
    return fields
