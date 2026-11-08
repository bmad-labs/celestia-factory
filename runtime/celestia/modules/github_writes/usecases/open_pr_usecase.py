from pathlib import Path

from celestia.modules.github_writes.models.presenters.pull_request_presenter import PullRequestPresenter
from celestia.modules.github_writes.models.requests.open_pull_request_request import (
    OpenPullRequestRequest,
)
from celestia.modules.github_writes.usecases.own_branch import own_worktree_for_branch
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.board import BOARD, story_issue
from celestia.shared.domain.rules.github_writes import (
    body_for,
    display_name_of,
    may_open_kind,
    outside_action_key,
    pr_base,
)
from celestia.shared.domain.rules.proposal import cost_proposal, proposal_problem
from celestia.shared.domain.rules.read_back import read_back
from celestia.shared.domain.types.github_objects import NewPullRequest
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN = "plan"
PROPOSAL = "proposal"


class OpenPrUseCase:
    """`agent.pr.open`: one PR of the caller's kind, its base from AD-23, and the key found before it writes.

    The lookup is the open PR whose head is the caller's own branch, so a retried call returns the PR that
    the first one opened and GitHub is asked nothing new (AD-16). A Plan PR's body is the read-back FR-5
    asks for: the Agent writes what it understood and the gaps, and the always-review areas come from the
    config, so the User always sees the list the grade will use. A Story PR names its Factory Story id
    first in the title and links the Story's issue, which the board cache is the only source of (D6).
    A Proposal PR is checked before GitHub: its body must carry the parts FR-25 asks for, and a change to
    what a Story costs must carry the cost section.
    """

    def __init__(
        self,
        github: GitHubApi,
        sessions: RegistryRepository,
        git: GitApi,
        work: Path,
        config: ConfigRepository,
        snapshots: SnapshotRepository,
    ) -> None:
        self._github = github
        self._sessions = sessions
        self._git = git
        self._work = work
        self._config = config
        self._snapshots = snapshots

    def execute(self, request: OpenPullRequestRequest) -> PullRequestPresenter:
        if not may_open_kind(request.role, request.kind):
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED, f"Your Role cannot open a {request.kind} PR (AD-23)"
            )
        worktree = own_worktree_for_branch(
            self._git, self._work, request.agent_id, request.role, request.branch
        )
        base = pr_base(request.kind)
        if request.kind == PROPOSAL:
            self._refuse_thin_proposal(worktree, base, request)
        existing = self._github.find_pr(request.branch)
        if existing is not None:
            return PullRequestPresenter(existing.number, existing.url, base)
        key = outside_action_key("pr", request.story_id or request.branch, request.request_id)
        display_name = display_name_of(request.agent_id, self._sessions.sessions())
        body = body_for(
            self._text(request),
            display_name,
            request.role,
            request.agent_id,
            key,
        )
        pr = self._github.open_pr(
            NewPullRequest(branch=request.branch, base=base, title=self._title(request), body=body)
        )
        return PullRequestPresenter(pr.number, pr.url, base)

    def _refuse_thin_proposal(self, worktree: Path, base: str, request: OpenPullRequestRequest) -> None:
        """`CF101` before the GitHub call when the body misses a part the User must read (FR-25)."""
        body = f"{request.summary}\n\n{request.body}"
        files = self._git.changed_paths(worktree, f"origin/{base}", "HEAD")
        problem = proposal_problem(body, cost=cost_proposal(files, body))
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, problem)

    def _title(self, request: OpenPullRequestRequest) -> str:
        """`<Story id>: <title>`: a Story and a Setup PR start with the Factory Story id (`github.md:55`)."""
        if request.story_id is None or request.title.startswith(request.story_id):
            return request.title
        return f"{request.story_id}: {request.title}"

    def _text(self, request: OpenPullRequestRequest) -> str:
        """The Agent's own words, the Plan read-back around them, then the Story's issue link."""
        if request.kind == PLAN:
            areas = self._config.load().factory.always_review
            text = read_back(request.summary, request.body, areas)
        else:
            text = f"{request.summary}\n\n{request.body}"
        issue = self._issue(request)
        return text if issue is None else f"{text}\n\nCloses #{issue}"

    def _issue(self, request: OpenPullRequestRequest) -> int | None:
        """The Story's issue from the board cache: the one Story → issue map the Factory holds (D6)."""
        if request.story_id is None:
            return None
        settings = self._config.load().factory
        return story_issue(
            self._snapshots.read(BOARD),
            settings.user_github_login,
            settings.board_project_number,
            request.story_id,
        )
