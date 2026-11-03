from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.talk.models.presenters.channel_written_presenter import ChannelWrittenPresenter
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.channel import CREATED, MESSAGE, header_of
from celestia.shared.domain.rules.record_files import channel_file
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

GENERAL = "general"
OWNER = Role.DELIVERY_MANAGER.value
PRIVATE = "private"
RUNNER = "runner"


class EnsureLabChannelUseCase:
    """`lab-create`: the Lab's `general` Channel holds its Dev Agent, its App Validator and the DM (D24).

    The first create writes the header; a retried one finds it and writes nothing, so one name still
    points at one file. The DM owns it, and D24 makes it the one shared Agent a Lab Channel may carry.
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, lab_id: str) -> ChannelWrittenPresenter:
        name = f"{lab_id}-{GENERAL}"
        path = channel_file(name)
        records = self._records.records(path)
        header = header_of(records)
        if header is not None:
            return ChannelWrittenPresenter(header.id)
        if any(record.kind == MESSAGE for record in records):
            # A message before its header is another writer's file: the runner does not rewrite it.
            raise FactoryError(ErrorCode.INPUT_INVALID, f"{path}: the Channel has messages and no header")
        fields = {
            "channel": name,
            "owner": OWNER,
            "visibility": PRIVATE,
            "members": [f"{lab_id}-dev", f"{lab_id}-validator", OWNER],
        }
        record = Record.create(RUNNER, CREATED, f"runner:channel:{name}", fields, self._now())
        return ChannelWrittenPresenter(self._records.append(path, record).id)
