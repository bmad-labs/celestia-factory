from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.help.models.presenters.escalation_presenter import EscalationPresenter
from celestia.modules.help.models.requests.open_escalation_request import OpenEscalationRequest
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.escalation import (
    ESCALATION_LABEL,
    ESCALATION_LOG,
    RUNNER,
    EscalationAsk,
    issue_url,
    may_escalate,
    opened_record,
    same_ask,
)
from celestia.shared.domain.rules.github_writes import (
    body_for,
    comment_once,
    display_name_of,
    outside_action_key,
)
from celestia.shared.domain.types.github_objects import Issue, NewIssue
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class OpenEscalationUseCase:
    """`agent.escalation.open`: one GitHub issue the User answers, then one `escalation.opened` (FR-17).

    The issue is written first and its record after it, so a record never names an issue that does not
    exist. A retry with the same request id returns the first answer; when only the issue landed, the
    lookup by key finds it and the record is written now, so the deadline clock sees it (AD-16).
    """

    def __init__(
        self,
        github: GitHubApi,
        records: RecordRepository,
        sessions: RegistryRepository,
        config: ConfigRepository,
        repo: GitHubRepo,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._github = github
        self._records = records
        self._sessions = sessions
        self._config = config
        self._repo = repo
        self._now = now

    def execute(self, request: OpenEscalationRequest) -> EscalationPresenter:
        now = self._now()
        ask = request.ask(now)
        earlier = self._records.find_by_request_id(ESCALATION_LOG, request.request_id)
        if earlier is not None:
            return self._answer_again(earlier, request, ask)
        if not may_escalate(request.role):
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED,
                "Only the Delivery Manager, the Review Lead and the Operations Director ask the User",
            )
        key = outside_action_key("escalation", request.agent_id, request.request_id)
        issue = (
            self._comment_issue(request, ask)
            if request.issue is not None
            else self._github.find_issue(key) or self._open_issue(request, ask, key)
        )
        record = self._records.append(
            ESCALATION_LOG,
            opened_record(
                ask,
                request.agent_id,
                request.request_id,
                issue.number,
                now,
                request.escalation_kind,
                request.links(),
            ),
        )
        deadline = str(record.fields["deadline"])
        return EscalationPresenter(record.id, issue.number, issue.url, deadline)

    def _open_issue(self, request: OpenEscalationRequest, ask: EscalationAsk, key: str) -> Issue:
        """The one `gh issue create`: the question as the title, the shared layout, and the User assigned."""
        display_name = display_name_of(request.agent_id, self._sessions.sessions())
        body = body_for(ask.body(request.facts()), display_name, request.role, request.agent_id, key)
        return self._github.open_issue(
            NewIssue(
                title=ask.title(),
                body=body,
                labels=(ESCALATION_LABEL,),
                assignee=self._config.load().factory.user_github_login,
            )
        )

    def _comment_issue(self, request: OpenEscalationRequest, ask: EscalationAsk) -> Issue:
        """The issue the command names, with the new question as one comment keyed by its request id (AC 2).

        One Silver PR asks one question: a new SHA comments the new context on the open Escalation's
        issue instead of opening another. `comment_once` finds the first comment of a retry, so a replay
        writes no second one.
        """
        display_name = display_name_of(request.agent_id, self._sessions.sessions())
        comment_once(
            self._github,
            request.issue,
            "issue",
            ask.body(request.facts()),
            display_name,
            request.role,
            request.agent_id,
            request.request_id,
        )
        return Issue(request.issue, issue_url(self._repo, request.issue))

    def _answer_again(
        self, earlier: Record, request: OpenEscalationRequest, ask: EscalationAsk
    ) -> EscalationPresenter:
        """The first answer of a retried call; a reused request id with other words is `CF104`.

        The runner derives its own ids from the fact it asks about, so its ask is the same one even when a
        new release words it differently while the question is open.
        """
        runners = request.request_id.startswith(f"{RUNNER}:")
        if not runners and not same_ask(
            earlier, ask, request.agent_id, request.escalation_kind, request.links()
        ):
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{ESCALATION_LOG}: request id {request.request_id} was used with different input",
            )
        issue = int(earlier.fields["issue"])
        return EscalationPresenter(
            earlier.id,
            issue,
            issue_url(self._repo, issue),
            str(earlier.fields.get("deadline", "")) or None,
        )
