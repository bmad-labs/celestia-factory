from pathlib import Path

from celestia.modules.github_writes.models.presenters.pull_request_presenter import PullRequestPresenter
from celestia.modules.github_writes.models.requests.agent_call import display_name_of
from celestia.modules.github_writes.models.requests.open_pull_request_request import (
    OpenPullRequestRequest,
)
from celestia.modules.github_writes.usecases.own_branch import own_worktree_for_branch
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.github_writes import (
    body_for,
    may_open_kind,
    outside_action_key,
    pr_base,
)
from celestia.shared.domain.types.github_objects import NewPullRequest
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class OpenPrUseCase:
    """`agent.pr.open`: one PR of the caller's kind, its base from AD-23, and the key found before it writes.

    The lookup is the open PR whose head is the caller's own branch, so a retried call returns the PR that
    the first one opened and GitHub is asked nothing new (AD-16).
    """

    def __init__(
        self,
        github: GitHubApi,
        sessions: RegistryRepository,
        git: GitApi,
        work: Path,
    ) -> None:
        self._github = github
        self._sessions = sessions
        self._git = git
        self._work = work

    def execute(self, request: OpenPullRequestRequest) -> PullRequestPresenter:
        if not may_open_kind(request.role, request.kind):
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED, f"Your Role cannot open a {request.kind} PR (AD-23)"
            )
        own_worktree_for_branch(self._git, self._work, request.agent_id, request.role, request.branch)
        base = pr_base(request.kind)
        existing = self._github.find_pr(request.branch)
        if existing is not None:
            return PullRequestPresenter(existing.number, existing.url, base)
        key = outside_action_key("pr", request.story_id or request.branch, request.request_id)
        display_name = display_name_of(request.agent_id, self._sessions.sessions())
        body = body_for(
            f"{request.summary}\n\n{request.body}",
            display_name,
            request.role,
            request.agent_id,
            key,
        )
        pr = self._github.open_pr(
            NewPullRequest(branch=request.branch, base=base, title=request.title, body=body)
        )
        return PullRequestPresenter(pr.number, pr.url, base)
