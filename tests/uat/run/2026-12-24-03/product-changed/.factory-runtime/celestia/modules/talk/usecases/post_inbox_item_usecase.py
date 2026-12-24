from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.talk.models.presenters.record_written_presenter import RecordWrittenPresenter
from celestia.modules.talk.models.requests.post_inbox_item_request import PostInboxItemRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.inbox import inbox_log

ITEM = "inbox.item"


class PostInboxItemUseCase:
    """Write one `inbox.item` for another Agent (D10); the sender names its own request id.

    The record store refuses a bad item with `CF101`, and a reused request id with other fields with
    `CF104`; a repeat with the same fields returns the first record.
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: PostInboxItemRequest) -> RecordWrittenPresenter:
        record = Record.create(request.sender, ITEM, request.request_id, request.fields(), self._now())
        appended = self._records.append(inbox_log(request.to), record)
        return RecordWrittenPresenter(appended.id)
