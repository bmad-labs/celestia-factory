from pathlib import Path

from celestia.modules.github_writes.models.presenters.push_presenter import PushPresenter
from celestia.modules.github_writes.models.requests.push_branch_request import PushBranchRequest
from celestia.modules.github_writes.usecases.own_branch import own_worktree_for_branch
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class PushOwnBranchUseCase:
    """`agent.push`: the caller's own worktree pushes `HEAD:refs/heads/<own branch>` (AD-8, AD-14).

    The token travels with the git call only; GitHub never sees the Agent's account. `git` maps a
    non-fast-forward answer to `CF503`, and the Agent fetches and rebases before its next attempt.
    """

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        work: Path,
        snapshots: SnapshotRepository | None = None,
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._work = work
        self._snapshots = snapshots

    def execute(self, request: PushBranchRequest) -> PushPresenter:
        worktree = own_worktree_for_branch(
            self._git, self._work, request.agent_id, request.role, request.branch, self._snapshots
        )
        with_token(self._app_token, lambda token: self._git.push(worktree, request.branch, token))
        sha = self._git.ref_sha(worktree, "HEAD")
        if sha is None:
            raise FactoryError(
                ErrorCode.GITHUB_UNAVAILABLE, "The worktree has no commit to push; commit your work first"
            )
        return PushPresenter(request.branch, sha)
