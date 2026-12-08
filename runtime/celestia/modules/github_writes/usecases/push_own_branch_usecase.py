import logging
import shlex
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.github_writes.models.presenters.push_presenter import PushPresenter
from celestia.modules.github_writes.models.requests.push_branch_request import PushBranchRequest
from celestia.modules.github_writes.usecases.own_branch import own_worktree_for_branch
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_MAIN_BRANCH, SETUP_BRANCH_PREFIX
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.protected_path import setup_pr_offenders
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.story_worktree import story_id_of
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PUSHES = "pushes"
BRANCH_PUSHED = "branch.pushed"

logger = logging.getLogger(__name__)


def _quoted(paths: list[str]) -> str:
    """One shell word per path, so `$`, a backtick, a quote or a space in a name survives the copy."""
    return " ".join(shlex.quote(path) for path in paths)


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
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._work = work
        self._records = records
        self._snapshots = snapshots
        self._now = now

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

        The three-dot diff starts at the branch point, so no fetch is needed however far `origin/main`
        moved since. A missing `origin/main` answers `CF604`, never a pass.
        """
        if self._git.ref_sha(worktree, REMOTE_MAIN_BRANCH) is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING, "origin has no `main` branch; fetch it and push again"
            )
        offenders = setup_pr_offenders(self._git.changed_paths(worktree, REMOTE_MAIN_BRANCH, "HEAD"))
        if not offenders:
            return
        # The index operation depends on the shape: `git rm --cached` clears an added path, while a
        # modified, deleted or renamed-away one takes `main`'s version back in the index. A rename is
        # both, so it is cleared as an added new name and restored as a deleted old one.
        on_head = set(self._git.ls_tree(worktree, "HEAD"))
        on_main = set(self._git.ls_tree(worktree, REMOTE_MAIN_BRANCH))
        added = [path for path in offenders if path in on_head and path not in on_main]
        restored = [path for path in offenders if path not in added]
        commands = []
        if added:
            commands.append(f"git rm --cached -- {_quoted(added)}")
        if restored:
            commands.append(f"git restore --source={REMOTE_MAIN_BRANCH} --staged -- {_quoted(restored)}")
        commands.append("git commit -m 'drop the Ticket Tree files from the setup branch'")
        raise FactoryError(
            ErrorCode.PROTECTED_PATH,
            "\n".join(
                [
                    (
                        f"Ticket Tree files on a setup branch: {', '.join(offenders)}. "
                        "A setup branch carries product files only."
                    ),
                    "Drop them from the branch without a history rewrite, then push again:",
                    *(f"  {command}" for command in commands),
                ]
            ),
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
