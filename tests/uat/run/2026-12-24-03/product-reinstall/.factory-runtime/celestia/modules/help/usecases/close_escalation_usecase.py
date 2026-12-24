from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.help.models.presenters.escalation_presenter import EscalationPresenter
from celestia.modules.help.models.requests.close_escalation_request import CloseEscalationRequest
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_status import EscalationStatus
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.escalation import (
    CLOSED,
    ESCALATION_LOG,
    RUNNER,
    closed_record,
    escalations_from,
    may_escalate,
    place_url,
)
from celestia.shared.domain.rules.github_writes import comment_once
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

CLOSABLE = (EscalationStatus.ANSWERED, EscalationStatus.DEFAULT_USED)


class CloseEscalationUseCase:
    """`agent.escalation.open` with `close`: the opener acted on the answer, so the question closes (FR-17).

    A question on a PR closes its record only: the PR is the User's work and stays as it is. An issue closes
    first and the record follows it, the order every GitHub write uses: closing twice is harmless, so a
    retry that heals a missing record closes nothing new.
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
        if not _may_close(escalation.opener, request):
            raise FactoryError(
                ErrorCode.NOT_OWNER, f"Escalation {request.escalation_id} is not yours to close"
            )
        if escalation.on_pr and not escalation.is_watched:
            # The watch closes the record when the PR merges or closes, often before the opener gets here.
            return EscalationPresenter(escalation.id, escalation.issue, place_url(self._repo, escalation))
        if escalation.status not in CLOSABLE:
            raise FactoryError(
                ErrorCode.STATE_MOVE_INVALID,
                f"Escalation {request.escalation_id} is {escalation.status}; only an answered or "
                "default-used Escalation closes",
            )
        self._close_place(escalation)
        self._records.append(
            ESCALATION_LOG,
            closed_record(escalation, request.agent_id, request.outcome, request.request_id, self._now()),
        )
        return EscalationPresenter(escalation.id, escalation.issue, place_url(self._repo, escalation))

    def close_resolved(
        self, opened_request_id: str, request_id: str, outcome: str
    ) -> EscalationPresenter | None:
        """Close the Escalation the runner opened when its cause cleared.

        The question may be unanswered, so this path does not reuse `CLOSABLE`: it is the runner's own
        Escalation, and the cause is a fact the runner saw, not the User's answer. The comment comes
        before the close and carries the request id, so a retry writes neither one twice.
        """
        earlier = self._records.find_by_request_id(ESCALATION_LOG, request_id)
        if earlier is not None:
            return self._closed_again(earlier, opened_request_id, request_id, outcome)
        opened = self._records.find_by_request_id(ESCALATION_LOG, opened_request_id)
        if opened is None:
            return None
        escalation = Escalation.of(opened)
        if escalation.opener != RUNNER:
            raise FactoryError(
                ErrorCode.NOT_OWNER, f"Escalation {escalation.id} is not the runner's to close"
            )
        comment_once(
            self._github,
            escalation.issue,
            "pr" if escalation.on_pr else "issue",
            outcome,
            RUNNER,
            Role.OPERATIONS_DIRECTOR,
            RUNNER,
            request_id,
        )
        self._close_place(escalation)
        self._records.append(
            ESCALATION_LOG, closed_record(escalation, RUNNER, outcome, request_id, self._now())
        )
        return EscalationPresenter(escalation.id, escalation.issue, place_url(self._repo, escalation))

    def _close_place(self, escalation: Escalation) -> None:
        """Close the Escalation's own issue; `gh issue close` with a PR number would close the PR."""
        if not escalation.on_pr:
            self._github.close_issue(escalation.issue)

    def _closed_again(
        self, earlier: Record, opened_request_id: str, request_id: str, outcome: str
    ) -> EscalationPresenter:
        """The first close of a retried call; a reused request id with other input is `CF104`."""
        opened = self._records.find_by_request_id(ESCALATION_LOG, opened_request_id)
        if (
            earlier.kind != CLOSED
            or earlier.agent != RUNNER
            or opened is None
            or earlier.fields.get("escalation_id") != opened.id
            or earlier.fields.get("outcome") != outcome
        ):
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{ESCALATION_LOG}: request id {request_id} was used with different input",
            )
        escalation = Escalation.of(opened)
        return EscalationPresenter(escalation.id, escalation.issue, place_url(self._repo, escalation))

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
        return EscalationPresenter(escalation.id, escalation.issue, place_url(self._repo, escalation))


def _may_close(opener: str, request: CloseEscalationRequest) -> bool:
    """The opener closes its own Escalation; the Operations Director also closes one the runner opened.

    The runner is not an Agent and acts on no answer, and the User's reply to its Escalation reaches the
    Operations Director, which owns Factory health. Another Agent's Escalation stays its own: closing it
    early could drop the work that Agent still owes on the answer (AD-11).
    """
    if opener == request.agent_id:
        return True
    return opener == RUNNER and request.role is Role.OPERATIONS_DIRECTOR
