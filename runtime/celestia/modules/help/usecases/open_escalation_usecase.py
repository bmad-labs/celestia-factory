from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.help.models.presenters.escalation_presenter import EscalationPresenter
from celestia.modules.help.models.requests.open_escalation_request import OpenEscalationRequest
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.escalation import (
    CHANGE,
    ESCALATION_LABEL,
    ESCALATION_LOG,
    ON_PR,
    PROBLEM,
    RUNNER,
    EscalationAsk,
    escalations_from,
    may_escalate,
    opened_record,
    place_url,
    pull_url,
    same_ask,
)
from celestia.shared.domain.rules.github_writes import (
    QuestionOpen,
    ask_once,
    body_for,
    display_name_of,
    outside_action_key,
)
from celestia.shared.domain.types.github_objects import Issue, NewIssue
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class OpenEscalationUseCase:
    """`agent.escalation.open`: one question on GitHub, then one `escalation.opened` (FR-17).

    A question about a PR is a comment on that PR, and every other question is an issue. The question is
    written first and its record after it, so a record never names a place that does not exist. A retry
    with the same request id returns the first answer; when only the question landed, the lookup by key
    finds it and the record is written now, so the deadline clock sees it (AD-16).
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
        place = (
            self._ask_on_pr(request, ask, request.pr)
            if request.pr is not None
            else self._ask_issue(request, ask)
        )
        record = self._records.append(
            ESCALATION_LOG,
            opened_record(
                ask,
                request.agent_id,
                request.request_id,
                place.number,
                now,
                request.escalation_kind,
                request.links(),
            ),
        )
        deadline = str(record.fields["deadline"])
        return EscalationPresenter(record.id, place.number, place.url, deadline)

    def _ask_issue(self, request: OpenEscalationRequest, ask: EscalationAsk) -> Issue:
        """The one `gh issue create`: the question as the title, the shared layout, and the User assigned."""
        key = outside_action_key("escalation", request.agent_id, request.request_id)
        existing = self._github.find_issue(key)
        if existing is not None:
            return existing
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

    def _ask_on_pr(self, request: OpenEscalationRequest, ask: EscalationAsk, pr: int) -> Issue:
        """The question as the one open question comment of its PR, with the User assigned.

        A merged or closed PR waits for no answer, and `ask_once` refuses an Agent while another
        Escalation there still waits for the User.
        """
        state = self._github.read_pr(pr)
        if state.state.upper() != "OPEN":
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"pr: PR {pr} is {state.state.lower()}, so it waits for no answer; leave `pr` out to ask in an "
                "issue",
            )
        approval = request.escalation_kind is EscalationKind.SILVER_REVIEW
        try:
            ask_once(
                self._github,
                pr,
                "pr",
                ask.body(request.facts(), ON_PR, CHANGE if approval else PROBLEM),
                display_name_of(request.agent_id, self._sessions.sessions()),
                request.role,
                request.agent_id,
                request.request_id,
                self._config.load().factory.user_github_login,
                escalations_from(self._records.records(ESCALATION_LOG)),
            )
        except QuestionOpen as waiting:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"pr: {waiting}") from None
        return Issue(pr, pull_url(self._repo, pr))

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
        first = Escalation.of(earlier)
        return EscalationPresenter(
            first.id,
            first.issue,
            place_url(self._repo, first),
            str(earlier.fields.get("deadline", "")) or None,
        )
