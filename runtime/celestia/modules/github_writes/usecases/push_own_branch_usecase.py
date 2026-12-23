import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.github_writes.models.presenters.push_presenter import PushPresenter
from celestia.modules.github_writes.models.requests.push_branch_request import PushBranchRequest
from celestia.modules.github_writes.usecases.own_branch import own_worktree_for_branch
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import SETUP_BRANCH_PREFIX
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.protected_path import setup_pr_offenders
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.story_worktree import story_id_of
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PUSHES = "pushes"
BRANCH_PUSHED = "branch.pushed"

logger = logging.getLogger(__name__)


class PushOwnBranchUseCase:
    """`agent.push`: the caller's own worktree pushes `HEAD:refs/heads/<own branch>` (AD-8, AD-14).

    The token travels with the git call only; GitHub never sees the Agent's account. `git` maps a
    non-fast-forward answer to `CF503`, and the Agent fetches and rebases before its next attempt. A
    successful push appends one `branch.pushed`, keyed by the call's request id, so the obligation sweep
    can open the building row from the records (AD-26).
    """

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        work: Path,
        records: RecordRepository,
        snapshots: SnapshotRepository | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        *,
        main_branch: MainBranch,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._layout = layout
        self._git = git
        self._app_token = app_token
        self._work = work
        self._records = records
        self._snapshots = snapshots
        self._now = now
        self._main_branch = main_branch

    def execute(self, request: PushBranchRequest) -> PushPresenter:
        worktree = own_worktree_for_branch(
            self._git, self._work, request.agent_id, request.role, request.branch, self._snapshots
        )
        if request.branch.startswith(SETUP_BRANCH_PREFIX):
            self._refuse_ticket_tree_commit(worktree)
        with_token(self._app_token, lambda token: self._git.push(worktree, request.branch, token))
        sha = self._git.ref_sha(worktree, "HEAD")
        if sha is None:
            raise FactoryError(
                ErrorCode.GITHUB_UNAVAILABLE, "The worktree has no commit to push; commit your work first"
            )
        try:
            self._write_push(request, worktree, sha)
        except (FactoryError, OSError) as error:
            if isinstance(error, FactoryError) and error.error_code is ErrorCode.REQUEST_ID_REUSED:
                logger.warning(
                    "%s: the push of %s succeeded at %s; use a new request_id for a second push: %s",
                    request.agent_id,
                    request.branch,
                    sha,
                    error.message,
                )
            else:
                logger.warning(
                    "%s: the push of %s succeeded at %s but its record did not write: %s",
                    request.agent_id,
                    request.branch,
                    sha,
                    error,
                )
        return PushPresenter(request.branch, sha)

    def _refuse_ticket_tree_commit(self, worktree: Path) -> None:
        """AD-7, AD-23: a setup branch carries product files only, so a Ticket Tree commit is refused.

        The three-dot diff starts at the branch point, so no fetch is needed however far
        `origin/<main_branch>` moved since. A missing `origin/<main_branch>` answers `CF604`, never a pass.
        The message states the fact and the rule and prints no command: every recipe tried here was wrong in
        some branch shape, and `origin/<main_branch>` is not the branch point after a fetch, so the Dev
        decides how to drop the commit.
        """
        if self._git.ref_sha(worktree, self._main_branch.remote) is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"origin has no `{self._main_branch}` branch; fetch it and push again",
            )
        offenders = setup_pr_offenders(
            self._git.changed_paths(worktree, self._main_branch.remote, "HEAD"), self._layout
        )
        if not offenders:
            return
        if len(offenders) == 1:
            subject = f"`{offenders[0]}` is a Ticket Tree file"
            end = "the file stays on disk and uncommitted"
        else:
            subject = f"{', '.join(f'`{path}`' for path in offenders)} are Ticket Tree files"
            end = "the files stay on disk and uncommitted"
        raise FactoryError(
            ErrorCode.PROTECTED_PATH,
            f"{subject}; a setup branch carries product files only. Drop that commit from the branch "
            f"without rewriting history, then push again; {end}.",
        )

    def _write_push(self, request: PushBranchRequest, worktree: Path, sha: str) -> None:
        """One `branch.pushed` per success; the store answers a repeated `request_id` with the first record."""
        path = record_source(PUSHES)
        if path is None:
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                "pushes: the record catalog holds no file for a push; the Factory needs a restart",
            )
        fields: dict[str, object] = {"branch": request.branch, "sha": sha}
        story_id = story_id_of(worktree)
        if story_id:
            fields["story_id"] = story_id
        self._records.append(
            path,
            Record.create(request.agent_id, BRANCH_PUSHED, request.request_id, fields, self._now()),
        )
