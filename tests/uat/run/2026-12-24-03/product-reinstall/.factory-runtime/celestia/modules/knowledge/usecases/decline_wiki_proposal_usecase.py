from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.knowledge.models.presenters.decline_presenter import DeclinePresenter
from celestia.modules.knowledge.models.requests.decline_wiki_proposal_request import (
    DeclineWikiProposalRequest,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.wiki import (
    CLOSED,
    PROPOSAL_INDEX,
    close_problem,
    close_request_id,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DECLINED = "declined"


class DeclineWikiProposalUseCase:
    """`agent.wiki.decline`: one `wiki.proposal-closed {result: declined}` with its reason (FR-22).

    The record is keyed `<agent>:wiki-close:<proposal id>`, the key the design and the merged close share,
    so one proposal closes once whatever its answer. A retry with the same reason answers that first
    record; the same key with another reason is refused `CF104`, and a proposal a merged close names, or
    that another key closed, is refused `CF101`. The request's own `request_id` is the caller's retry
    token: the close record keeps the derived key, so nothing reads it back.
    """

    def __init__(
        self,
        records: RecordRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: DeclineWikiProposalRequest) -> DeclinePresenter:
        key = close_request_id(request.agent_id, request.proposal_id)
        first = self._records.find_by_request_id(PROPOSAL_INDEX, key)
        if first is not None:
            return self._answer(first, request, key)
        problem = close_problem(self._records.records(PROPOSAL_INDEX), request.proposal_id)
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, problem)
        record = Record.create(
            request.agent_id,
            CLOSED,
            key,
            {
                "proposal_id": request.proposal_id,
                "result": DECLINED,
                "reason": request.reason,
            },
            self._now(),
        )
        written = self._records.append(PROPOSAL_INDEX, record)
        return DeclinePresenter(written.id)

    def _answer(self, first: Record, request: DeclineWikiProposalRequest, key: str) -> DeclinePresenter:
        """The first close under this key: the same decline, or a refusal when it says something else."""
        if first.fields.get("result") == DECLINED and first.fields.get("reason") == request.reason:
            return DeclinePresenter(first.id)
        if first.fields.get("result") == DECLINED:
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                "reason: this proposal was declined with another reason; use a new request id",
            )
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            f"proposal_id: {request.proposal_id} is closed already as "
            f"{first.fields.get('result')} by `{key}`; a Wiki Proposal closes once",
        )
