from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.help.models.presenters.escalation_presenter import EscalationPresenter
from celestia.modules.help.models.requests.close_escalation_request import CloseEscalationRequest
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_status import EscalationStatus
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.escalation import (
    CLOSED,
    ESCALATION_LOG,
    closed_record,
    escalations_from,
    issue_url,
    may_escalate,
)
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

CLOSABLE = (EscalationStatus.ANSWERED, EscalationStatus.DEFAULT_USED)


class CloseEscalationUseCase:
    """`agent.escalation.open` with `close`: the opener acted on the answer, so the issue closes (FR-17).

    The issue closes first and the record follows it, the order every GitHub write uses: closing twice is
    harmless, so a retry that heals a missing record closes nothing new.
    """

    def __init__(
        self,
        github: GitHubApi,
        records: RecordRepository,
        repo: GitHubRepo,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._github = github
        self._records = records
        self._repo = repo
        self._now = now

    def execute(self, request: CloseEscalationRequest) -> EscalationPresenter:
        earlier = self._records.find_by_request_id(ESCALATION_LOG, request.request_id)
        if earlier is not None:
            return self._answer_again(earlier, request)
        if not may_escalate(request.role):
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED,
                "Only the Delivery Manager, the Review Lead and the Operations Director ask the User",
            )
        escalation = next(
            (
                candidate
                for candidate in escalations_from(self._records.records(ESCALATION_LOG))
                if candidate.id == request.escalation_id
            ),
            None,
        )
        if escalation is None:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, f"No Escalation {request.escalation_id}")
        if escalation.opener != request.agent_id:
            raise FactoryError(
                ErrorCode.NOT_OWNER, f"Escalation {request.escalation_id} is not yours to close"
            )
        if escalation.status not in CLOSABLE:
            raise FactoryError(
                ErrorCode.STATE_MOVE_INVALID,
                f"Escalation {request.escalation_id} is {escalation.status}; only an answered or "
                "default-used Escalation closes",
            )
        self._github.close_issue(escalation.issue)
        self._records.append(
            ESCALATION_LOG,
            closed_record(escalation, request.agent_id, request.outcome, request.request_id, self._now()),
        )
        return EscalationPresenter(escalation.id, escalation.issue, issue_url(self._repo, escalation.issue))

    def _answer_again(self, earlier: Record, request: CloseEscalationRequest) -> EscalationPresenter:
        """The first answer of a retried close; a reused request id with other input is `CF104`."""
        escalation_id = earlier.fields.get("escalation_id")
        if (
            earlier.kind != CLOSED
            or earlier.agent != request.agent_id
            or escalation_id != request.escalation_id
            or earlier.fields.get("outcome") != request.outcome
        ):
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{ESCALATION_LOG}: request id {request.request_id} was used with different input",
            )
        escalation = next(
            (
                candidate
                for candidate in escalations_from(self._records.records(ESCALATION_LOG))
                if candidate.id == escalation_id
            ),
            None,
        )
        if escalation is None:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, f"No Escalation {escalation_id}")
        return EscalationPresenter(escalation.id, escalation.issue, issue_url(self._repo, escalation.issue))
