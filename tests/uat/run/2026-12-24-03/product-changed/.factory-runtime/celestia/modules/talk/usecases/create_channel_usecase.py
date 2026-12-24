from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.talk.models.presenters.channel_written_presenter import ChannelWrittenPresenter
from celestia.modules.talk.models.requests.create_channel_request import CreateChannelRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.channel import CREATED, header_of
from celestia.shared.domain.rules.record_files import channel_file
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class CreateChannelUseCase:
    """`agent.channel.create`: write the Channel header, which is its first and only first line (T3).

    A retry with the same request id and fields returns the first header; a name another request id already
    opened is `CF302`, so a name still points at one file.
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: CreateChannelRequest) -> ChannelWrittenPresenter:
        path = channel_file(request.channel)
        header = header_of(self._records.records(path))
        if header is not None and header.request_id != request.request_id:
            raise FactoryError(
                ErrorCode.STATE_MOVE_INVALID,
                f"A Channel named {request.channel} exists; join it or choose another name",
            )
        record = Record.create(request.agent_id, CREATED, request.request_id, request.fields(), self._now())
        return ChannelWrittenPresenter(self._records.append(path, record).id)
