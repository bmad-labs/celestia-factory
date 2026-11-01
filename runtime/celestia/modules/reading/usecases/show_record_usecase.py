from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.reading.models.presenters.records_presenter import DONE, RecordsPresenter
from celestia.modules.reading.models.requests.record_call import no_file
from celestia.modules.reading.models.requests.show_record_request import ShowRecordRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.repositories.compaction_state_repository import CompactionStateRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules import compaction
from celestia.shared.domain.rules.record_files import (
    RECORD_BY_NAME,
    is_snapshot_path,
    record_globs,
)
from celestia.shared.domain.rules.record_read import OUTPUT_TOKEN_CAP, fit_text
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SNAPSHOT_ONLY = "a snapshot path is a .json or .md file inside .factory/, outside archive/"


def _message(path: str, kept: int, cut: bool) -> str:
    """The answer's message: the cap's cut is named, so the Agent knows the file goes on."""
    if not cut:
        return DONE
    return (
        f"Stopped at the {OUTPUT_TOKEN_CAP:,}-token cap: returned the first {kept:,} characters "
        f"of {path}; the rest is cut"
    )


class ShowRecordUseCase:
    """`agent.records.show`: one record by id, or the start of one snapshot file.

    An id is unique across the store, and `agent.records.show` carries no `agent_id`, `channel` or
    `story_id`; so the id is looked for in every file of that record name, which is how a Handover Note
    is read back without knowing which Agent wrote it (Story 2.4). Serving the checkpoint of a session
    that is restoring its state ends that step (D23): the runner sees the read, because this call came
    through its socket.
    """

    def __init__(
        self,
        records: RecordRepository,
        factory_root: Path,
        states: CompactionStateRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._factory_root = factory_root
        self._states = states
        self._now = now

    def execute(self, request: ShowRecordRequest, caller: Caller | None = None) -> RecordsPresenter:
        if request.path is not None:
            if not is_snapshot_path(request.path):
                raise FactoryError(ErrorCode.INPUT_INVALID, f"{request.path}: {SNAPSHOT_ONLY}")
            return self._snapshot(request.path)
        record = self._by_id(str(request.record), str(request.id))
        if caller is not None:
            self._note_restore_read(record, caller)
        return RecordsPresenter.of_record(record)

    def _snapshot(self, path: str) -> RecordsPresenter:
        try:
            text = (self._factory_root / path).read_text(encoding="utf-8")
        except FileNotFoundError, IsADirectoryError, NotADirectoryError:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, f"{path}: no such file") from None
        kept, cut = fit_text(text)
        return RecordsPresenter.of_snapshot(path, kept, _message(path, len(kept), cut))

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

    def _note_restore_read(self, record: Record, caller: Caller) -> None:
        """The checkpoint read of a restoring session: its phase goes back to `normal` (D23)."""
        if record.kind != compaction.KIND or not caller.session_id:
            return
        state = self._states.read(caller.session_id)
        if state is None or state.phase is not CompactionPhase.RESTORE_SENT:
            return
        if state.last_checkpoint_id != record.id:
            return
        self._states.save(
            replace(state, phase=CompactionPhase.NORMAL, checkpoint_due=False, written_at=self._now())
        )
