from celestia.modules.reading.models.presenters.records_presenter import (
    DONE,
    NO_RECORDS,
    RecordsPresenter,
)
from celestia.modules.reading.models.requests.record_call import no_file
from celestia.modules.reading.models.requests.tail_records_request import TailRecordsRequest
from celestia.modules.reading.usecases.restore_read import RestoreRead
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.record_read import OUTPUT_TOKEN_CAP, fit
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class TailRecordsUseCase:
    """`agent.records.tail`: the newest `n` records of one file, across its archives (AD-5)."""

    def __init__(self, records: RecordRepository, restore_read: RestoreRead) -> None:
        self._records = records
        self._restore_read = restore_read

    def execute(self, request: TailRecordsRequest, caller: Caller | None = None) -> RecordsPresenter:
        path = record_source(
            request.record,
            agent_id=request.agent_id,
            channel=request.channel,
            story_id=request.story_id,
        )
        if path is None:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, no_file(request.record))
        newest_first = list(reversed(self._records.tail(path, request.n)))
        kept, stopped = fit(newest_first)
        if not kept:
            return RecordsPresenter.of_records([], NO_RECORDS)
        if caller is not None:
            self._restore_read.note(kept, caller)
        # The answer reads in time order, as the log does; the cap cuts the oldest records of the page.
        return RecordsPresenter.of_records(reversed(kept), _message(len(kept), len(newest_first), stopped))


def _message(kept: int, requested: int, stopped: bool) -> str:
    if not stopped:
        return DONE
    return (
        f"Stopped at the {OUTPUT_TOKEN_CAP:,}-token cap: returned the newest {kept} of {requested} "
        "records; pass a smaller n"
    )
