from collections.abc import Sequence
from pathlib import Path

from celestia.modules.github_writes.models.presenters.pull_request_presenter import PullRequestPresenter
from celestia.modules.github_writes.models.requests.open_pull_request_request import (
    OpenPullRequestRequest,
)
from celestia.modules.github_writes.usecases.own_branch import own_worktree_for_branch
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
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
from celestia.shared.domain.rules.plan_pr_only import PLAN_INDEX, plan_pr_only
from celestia.shared.domain.rules.proposal import cost_proposal, proposal_problem
from celestia.shared.domain.rules.read_back import read_back
from celestia.shared.domain.rules.story_spec import QUICK_FLOW
from celestia.shared.domain.types.github_objects import NewPullRequest
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN = "plan"
PROPOSAL = "proposal"
HEAD = "HEAD"


class OpenPrUseCase:
    """`agent.pr.open`: one PR of the caller's kind, its base from AD-23, and the key found before it writes.

    The lookup is the open PR whose head is the caller's own branch, so a retried call returns the PR that
    the first one opened and GitHub is asked nothing new (AD-16). A Plan PR's body is the read-back FR-5
    asks for: the Agent writes what it understood and the gaps, the runner names the spec each added quick
    unit writes and where `bmad-spec` came from, and the always-review areas come from the config, so the
    User always sees the list the grade will use. A Plan PR whose unit `path` the PR cannot carry answers
    `CF101` before the lookup, so a retry corrects the plan instead of opening a head that moves (FR-42). A
    Story PR names its Factory Story id first in the title and links the Story's issue, which the board
    cache is the only source of (D6). A Proposal PR is checked before GitHub: its body must carry the parts
    FR-25 asks for, and a change to what a Story costs must carry the cost section.
    """

    def __init__(
        self,
        github: GitHubApi,
        sessions: RegistryRepository,
        git: GitApi,
        work: Path,
        config: ConfigRepository,
        snapshots: SnapshotRepository,
        plan: PlanRepository,
    ) -> None:
        self._github = github
        self._sessions = sessions
        self._git = git
        self._work = work
        self._config = config
        self._snapshots = snapshots
        self._plan = plan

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
        spec_paths: tuple[str, ...] = ()
        bmad_installed = False
        if request.kind == PLAN:
            units = self._affected_units(worktree)
            self._refuse_unwritable_paths(worktree, units)
            spec_paths = tuple(unit.path for unit in units if unit.flow == QUICK_FLOW)
            bmad_installed = self._bmad_installed(worktree)
        existing = self._github.find_pr(request.branch)
        if existing is not None:
            return PullRequestPresenter(existing.number, existing.url, base)
        key = outside_action_key("pr", request.story_id or request.branch, request.request_id)
        display_name = display_name_of(request.agent_id, self._sessions.sessions())
        body = body_for(
            self._text(request, spec_paths, bmad_installed),
            display_name,
            request.role,
            request.agent_id,
            key,
        )
        pr = self._github.open_pr(
            NewPullRequest(branch=request.branch, base=base, title=self._title(request), body=body)
        )
        return PullRequestPresenter(pr.number, pr.url, base)

    def _affected_units(self, worktree: Path) -> list[WorkUnit]:
        """The units this branch adds or changes, compared with `origin/staging` by `(id, path)`.

        Comparison by `(id, path)` keeps a stale `origin/staging` from naming a unit an earlier PR merged.
        """
        base = {(unit.id, unit.path) for unit in self._units_at(worktree, REMOTE_STAGING_BRANCH)}
        return [unit for unit in self._units_at(worktree, HEAD) if (unit.id, unit.path) not in base]

    def _units_at(self, worktree: Path, ref: str) -> list[WorkUnit]:
        """The plan units one commit holds; a commit with no plan file holds none."""
        return self._plan.entries(self._git.file_at(worktree, ref, PLAN_INDEX) or "")[0]

    def _refuse_unwritable_paths(self, worktree: Path, units: Sequence[WorkUnit]) -> None:
        """`CF101` naming the path, before the wrong head opens, when the unit names one this PR cannot carry."""
        head = self._git.ls_tree(worktree, HEAD)
        for unit in units:
            if plan_pr_only((unit.path,)) is not None:
                raise FactoryError(
                    ErrorCode.INPUT_INVALID,
                    f"`{unit.path}` is not a Plan path, and work unit {unit.id} names it; a Plan PR carries "
                    "only `.ai-aftifacts/specs/**`, `epics.md`, the plan index, `sprint-status.yaml` and an "
                    "epic context. Correct the plan and open the PR again",
                )
            if unit.path not in head:
                raise FactoryError(
                    ErrorCode.INPUT_INVALID,
                    f"`{unit.path}` is the path work unit {unit.id} names, and the branch does not hold it; "
                    "commit that file before `celestia pr open`, or correct the plan",
                )

    def _bmad_installed(self, worktree: Path) -> bool:
        """Whether the product repo holds the `bmad-spec` skill, so the read-back names where it comes from."""
        return (worktree / ".claude" / "skills" / "bmad-spec" / "SKILL.md").exists()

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

    def _text(self, request: OpenPullRequestRequest, spec_paths: Sequence[str], bmad_installed: bool) -> str:
        """The Agent's own words, the Plan read-back around them, then the Story's issue link."""
        if request.kind == PLAN:
            areas = self._config.load().factory.always_review
            text = read_back(request.summary, request.body, areas, spec_paths, bmad_installed)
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
