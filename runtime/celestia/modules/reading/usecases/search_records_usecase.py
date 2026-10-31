from celestia.modules.reading.models.presenters.records_presenter import (
    DONE,
    NO_MATCH,
    RecordsPresenter,
)
from celestia.modules.reading.models.requests.record_call import no_file
from celestia.modules.reading.models.requests.search_records_request import SearchRecordsRequest
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.record_read import OUTPUT_TOKEN_CAP, fit, matches
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class SearchRecordsUseCase:
    """`agent.records.search`: the newest records of one file whose text holds the query (AD-5)."""

    def __init__(self, records: RecordRepository) -> None:
        self._records = records

    def execute(self, request: SearchRecordsRequest) -> RecordsPresenter:
        path = record_source(
            request.record,
            agent_id=request.agent_id,
            channel=request.channel,
            story_id=request.story_id,
        )
        if path is None:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, no_file(request.record))
        found = [record for record in self._records.records(path) if matches(record, request.query)]
        if not found:
            return RecordsPresenter.of_records([], NO_MATCH)
        newest_first = list(reversed(found))[: request.limit]
        kept, stopped = fit(newest_first)
        return RecordsPresenter.of_records(kept, _message(len(kept), len(found), stopped))


def _message(kept: int, found: int, stopped: bool) -> str:
    """`message` names any cut, so an Agent knows the page is not every match."""
    if kept == found:
        return DONE
    if stopped:
        return (
            f"Stopped at the {OUTPUT_TOKEN_CAP:,}-token cap: {kept} of {found} matches, newest first; "
            "pass a smaller limit"
        )
    return f"{kept} of {found} matches, newest first; pass a larger limit for more"
