from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.talk.models.presenters.channel_written_presenter import ChannelWrittenPresenter
from celestia.modules.talk.models.requests.add_channel_member_request import AddChannelMemberRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.channel import MEMBER_ADDED, header_of, owner_of, visibility_of
from celestia.shared.domain.rules.record_files import channel_file
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PUBLIC = "public"


class AddChannelMemberUseCase:
    """`agent.channel.add-member`: the owner adds anyone; any Agent adds itself to a public Channel (FR-19).

    Every other join is refused with `CF201`, the Story's code for an add the caller may not make.
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: AddChannelMemberRequest) -> ChannelWrittenPresenter:
        path = channel_file(request.channel)
        records = self._records.records(path)
        if header_of(records) is None:
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                f"No Channel named {request.channel}; create it first",
            )
        joining = request.member == request.agent_id and visibility_of(records) == PUBLIC
        if request.agent_id != owner_of(records) and not joining:
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED,
                "Only the Channel owner may add another Agent; an Agent may add itself to a public Channel",
            )
        record = Record.create(
            request.agent_id, MEMBER_ADDED, request.request_id, request.fields(), self._now()
        )
        return ChannelWrittenPresenter(self._records.append(path, record).id)
