from pathlib import Path
from typing import ClassVar

from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import (
    MERGE_WORKTREE,
    REMOTE_MAIN_BRANCH,
    REMOTE_STAGING_BRANCH,
    STAGING_BRANCH,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class SyncStagingHandler:
    """Merges `main` into `staging` in the gate clone's `merge/` worktree and pushes `staging`.

    The worktree stays on a detached HEAD reset to `origin/staging` before each merge, so no local
    branch can fall behind GitHub. With no `staging` on GitHub, the merge starts from `main`, which
    creates the branch.
    """

    command_type: ClassVar[type[SyncStagingCommand]] = SyncStagingCommand

    def __init__(self, git: GitApi, app_token: AppTokenApi, origin_url: str, gate: Path) -> None:
        self._git = git
        self._app_token = app_token
        self._origin_url = origin_url
        self._gate = gate

    def execute(self, command: SyncStagingCommand) -> None:
        if not self._git.is_repository(self._gate):
            with_token(self._app_token, lambda token: self._git.clone(self._origin_url, self._gate, token))
        self._fetch()
        if self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_MAIN_BRANCH}") is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING, "origin has no `main` branch; push `main` and start again"
            )
        try:
            self._merge_and_push()
        except FactoryError as error:
            if error.error_code is not ErrorCode.PUSH_REJECTED:
                raise
            # Someone pushed `staging` between the fetch and the push: merge their commits too, once.
            self._fetch()
            self._merge_and_push()

    def _fetch(self) -> None:
        with_token(self._app_token, lambda token: self._git.fetch(self._gate, token))

    def _merge_and_push(self) -> None:
        merge = self._gate / MERGE_WORKTREE
        staging_sha = self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_STAGING_BRANCH}")
        base = REMOTE_MAIN_BRANCH if staging_sha is None else REMOTE_STAGING_BRANCH
        if self._git.is_repository(merge):
            self._git.reset_hard(merge, base)
        else:
            # A `merge/` folder deleted by hand stays registered and blocks `worktree add`.
            self._git.worktree_prune(self._gate)
            self._git.worktree_add_detached(self._gate, merge, base)
        conflicts = self._git.merge(merge, REMOTE_MAIN_BRANCH, self._app_token.identity())
        if conflicts:
            raise FactoryError(
                ErrorCode.STAGING_CONFLICT,
                f"main does not merge into staging: both changed {', '.join(conflicts)}; "
                "merge main into staging by hand, push staging, and start again",
            )
        if self._git.ref_sha(merge, "HEAD") != staging_sha:
            with_token(self._app_token, lambda token: self._git.push(merge, STAGING_BRANCH, token))
