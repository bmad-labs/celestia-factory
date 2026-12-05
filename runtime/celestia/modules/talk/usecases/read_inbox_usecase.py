import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.talk.models.presenters.inbox_presenter import InboxItem, InboxPresenter
from celestia.modules.talk.models.requests.read_inbox_request import ReadInboxRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.inbox import (
    ACKED,
    inbox_log,
    is_stale_shutdown,
    latest_session_start,
    unacked,
)
from celestia.shared.domain.rules.record_files import record_source
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class ReadInboxUseCase:
    """`agent.inbox`: hand the caller its unacked items and ack them in the same log (D10).

    A shutdown notice written before the caller's latest `session.started` is acked with the returned
    items and not shown, so a resumed session never re-reads the stop that ended its last run (AD-1, RD-4).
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
        visible = self._visible(request, waiting)
        if waiting:
            self._records.append(path, self._ack(request.agent_id, waiting))
        return InboxPresenter(tuple(InboxItem.of(record) for record in visible))

    def _visible(self, request: ReadInboxRequest, waiting: list[Record]) -> list[Record]:
        """The items this run of the session sees; a stale shutdown notice waits for the ack only."""
        if request.session_id is None:
            return waiting
        path = record_source("sessions", agent_id=request.agent_id)
        if path is None:
            return waiting
        try:
            records = self._records.records(path)
        except (FactoryError, OSError, KeyError, TypeError, ValueError) as error:
            # A log that cannot prove a notice is old must not hide it, and must not stop the read.
            logger.warning(
                "%s: the session log did not read, so every notice is shown: %s", request.agent_id, error
            )
            return waiting
        latest = latest_session_start(records, request.session_id)
        if latest is None:
            return waiting
        return [item for item in waiting if not is_stale_shutdown(item, request.session_id, latest)]

    def _ack(self, agent_id: str, waiting: list[Record]) -> Record:
        """The ack of one read, a hidden shutdown notice included: its id names the first item and count.

        A retried read of the same set is idempotent; a set that grew while the first ack was lost
        gets its own id, so the second write is not refused with `CF104`.
        """
        item_ids = [item.id for item in waiting]
        request_id = f"{agent_id}:inbox-ack:{item_ids[0]}:{len(item_ids)}"
        return Record.create(agent_id, ACKED, request_id, {"items": item_ids}, self._now())
