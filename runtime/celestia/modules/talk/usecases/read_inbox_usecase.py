from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.talk.models.presenters.inbox_presenter import InboxItem, InboxPresenter
from celestia.modules.talk.models.requests.read_inbox_request import ReadInboxRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.inbox import ACKED, inbox_log, unacked


class ReadInboxUseCase:
    """`agent.inbox`: hand the caller its unacked items and ack them in the same log (D10).

    A second read after a lost ack reuses the request id, so the log keeps one `inbox.acked`.
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: ReadInboxRequest) -> InboxPresenter:
        path = inbox_log(request.agent_id)
        waiting = unacked(self._records.records(path))
        if waiting:
            self._records.append(path, self._ack(request.agent_id, waiting))
        return InboxPresenter(tuple(InboxItem.of(record) for record in waiting))

    def _ack(self, agent_id: str, waiting: list[Record]) -> Record:
        """The ack of one read: its request id names the first item and the count.

        A retried read of the same set is idempotent; a set that grew while the first ack was lost
        gets its own id, so the second write is not refused with `CF104`.
        """
        item_ids = [item.id for item in waiting]
        request_id = f"{agent_id}:inbox-ack:{item_ids[0]}:{len(item_ids)}"
        return Record.create(agent_id, ACKED, request_id, {"items": item_ids}, self._now())
