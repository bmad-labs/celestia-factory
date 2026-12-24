from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.talk.models.presenters.channel_written_presenter import ChannelWrittenPresenter
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import SHARED_ROLES, Role
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.channel import CREATED, header_of
from celestia.shared.domain.rules.record_files import channel_file

INTERVIEWS = "interviews"
OWNER = Role.OPERATIONS_DIRECTOR.value
REQUEST_ID = "runner:channel:interviews"
RUNNER = "runner"
PUBLIC = "public"


class EnsureInterviewsChannelUseCase:
    """`control.start`: the public `interviews` Channel exists with every shared Agent (FR-24).

    The first start writes the header; a later start finds it and writes nothing, so one name still points
    at one file. The Operations Director owns it: it asks the interview questions and reads the answers.
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self) -> ChannelWrittenPresenter:
        path = channel_file(INTERVIEWS)
        header = header_of(self._records.records(path))
        if header is not None:
            return ChannelWrittenPresenter(header.id)
        fields = {
            "channel": INTERVIEWS,
            "owner": OWNER,
            "visibility": PUBLIC,
            "members": [role.value for role in SHARED_ROLES],
        }
        record = Record.create(RUNNER, CREATED, REQUEST_ID, fields, self._now())
        return ChannelWrittenPresenter(self._records.append(path, record).id)
