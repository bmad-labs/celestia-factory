from pathlib import Path

from celestia.modules.reading.models.presenters.records_presenter import RecordsPresenter
from celestia.modules.reading.models.requests.record_call import no_file
from celestia.modules.reading.models.requests.show_record_request import ShowRecordRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import (
    RECORD_BY_NAME,
    is_snapshot_path,
    record_globs,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SNAPSHOT_ONLY = "a snapshot path is a .json or .md file inside .factory/, outside archive/"


class ShowRecordUseCase:
    """`agent.records.show`: one record by id, or one snapshot file whole.

    An id is unique across the store, and `agent.records.show` carries no `agent_id`, `channel` or
    `story_id`; so the id is looked for in every file of that record name, which is how a Handover Note
    is read back without knowing which Agent wrote it (Story 2.4).
    """

    def __init__(self, records: RecordRepository, factory_root: Path) -> None:
        self._records = records
        self._factory_root = factory_root

    def execute(self, request: ShowRecordRequest) -> RecordsPresenter:
        if request.path is not None:
            if not is_snapshot_path(request.path):
                raise FactoryError(ErrorCode.INPUT_INVALID, f"{request.path}: {SNAPSHOT_ONLY}")
            return self._snapshot(request.path)
        return RecordsPresenter.of_record(self._by_id(str(request.record), str(request.id)))

    def _snapshot(self, path: str) -> RecordsPresenter:
        try:
            text = (self._factory_root / path).read_text(encoding="utf-8")
        except FileNotFoundError, IsADirectoryError, NotADirectoryError:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, f"{path}: no such file") from None
        return RecordsPresenter.of_snapshot(path, text)

    def _by_id(self, name: str, record_id: str) -> Record:
        if name not in RECORD_BY_NAME:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, no_file(name))
        for pattern in record_globs(name):
            for file_path in sorted(self._factory_root.glob(pattern)):
                path = file_path.relative_to(self._factory_root).as_posix()
                for record in self._records.records(path):
                    if record.id == record_id:
                        return record
        raise FactoryError(ErrorCode.RECORD_UNKNOWN, f"{record_id}: not found in {name}")
