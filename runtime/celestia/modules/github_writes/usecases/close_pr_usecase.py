from celestia.modules.github_writes.models.presenters.closed_pull_request_presenter import (
    ClosedPullRequestPresenter,
)
from celestia.modules.github_writes.models.requests.agent_call import refuse_mention
from celestia.modules.github_writes.models.requests.close_pull_request_request import (
    ClosePullRequestRequest,
)
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import SETUP_BRANCH_PREFIX
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.escalation import ESCALATION_LOG, escalations_from
from celestia.shared.domain.rules.github_writes import (
    comment_once,
    display_name_of,
    pr_owner,
    question_waits,
)
from celestia.shared.domain.rules.story_worktree import STORY_BRANCH_PREFIX
from celestia.shared.domain.rules.user_message import closed_fence
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

OPEN = "OPEN"
MERGED = "MERGED"
DEV_PREFIXES = (STORY_BRANCH_PREFIX, SETUP_BRANCH_PREFIX)


class ClosePrUseCase:
    """`agent.pr.close`: the Agent that opened a PR ends it without a merge, and says why on the PR.

    The comment comes first and carries the request's key, so a retry after a cut writes no second one. A PR
    that is closed already answers the same and gets no write.
    """

    def __init__(
        self,
        github: GitHubApi,
        sessions: RegistryRepository,
        records: RecordRepository,
        config: ConfigRepository,
    ) -> None:
        self._github = github
        self._sessions = sessions
        self._records = records
        self._config = config

    def execute(self, request: ClosePullRequestRequest) -> ClosedPullRequestPresenter:
        login = self._config.load().factory.user_github_login
        refuse_mention(login, reason=request.reason)
        state = self._github.read_pr(request.number)
        if not _may_close(state, request):
            raise FactoryError(
                ErrorCode.NOT_OWNER,
                f"PR {request.number} is not yours to close; ask the Agent that opened it",
            )
        if state.state.upper() == MERGED:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"number: PR {request.number} is merged; there is nothing to close"
            )
        if state.state.upper() == OPEN:
            self._close(request, login)
        return ClosedPullRequestPresenter(state.number, state.url)

    def _close(self, request: ClosePullRequestRequest, login: str) -> None:
        escalations = escalations_from(self._records.records(ESCALATION_LOG))
        if question_waits(self._github, request.number, login, escalations):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"number: PR {request.number} asks the User a question that has no answer yet; "
                "wait for the answer, then close the PR",
            )
        comment_once(
            self._github,
            request.number,
            "pr",
            _closing_words(request),
            display_name_of(request.agent_id, self._sessions.sessions()),
            request.role,
            request.agent_id,
            request.request_id,
        )
        self._github.close_pr(request.number)


def _may_close(state: PullRequestState, request: ClosePullRequestRequest) -> bool:
    """The Agent that opened the PR; for a Story or Setup PR also the DM, because a Dev session ends before its PR."""
    if not state.by_factory:
        return False
    if request.role is Role.DELIVERY_MANAGER and state.head_branch.startswith(DEV_PREFIXES):
        return True
    return pr_owner(state.body) == request.agent_id


def _closing_words(request: ClosePullRequestRequest) -> str:
    words = f"I close this pull request without a merge.\n\n{closed_fence(request.reason)}"
    if request.replaced_by is None:
        return words
    return f"{words}\n\nThe work goes on in #{request.replaced_by}."
