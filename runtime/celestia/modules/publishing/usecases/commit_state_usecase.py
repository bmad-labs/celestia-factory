import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.modules.publishing.models.responses.publish_response import PublishResponse
from celestia.modules.publishing.usecases.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STATE_BRANCH, STATE_BRANCH
from celestia.shared.domain.repositories.rejected_change_repository import RejectedChangeRepository
from celestia.shared.domain.repositories.write_journal import WriteJournal
from celestia.shared.domain.rules.runner_wrote import runner_wrote
from celestia.shared.domain.types.file_change import FileChange
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class CommitStateUseCase:
    """Timer `loop`: commit `.factory/` and push `factory/state`, keeping out what the runner did not write (AD-5).

    Runs on the thread that owns the record and snapshot stores, so no write lands mid-commit.
    """

    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        journal: WriteJournal,
        rejected_changes: RejectedChangeRepository,
        state_worktree: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._journal = journal
        self._rejected_changes = rejected_changes
        self._state_worktree = state_worktree
        self._now = now

    def execute(self) -> PublishResponse:
        changes = self._git.status(self._state_worktree)
        written = self._journal.paths()
        now = self._now()
        rejected = tuple(
            self._reject(change, now) for change in changes if not runner_wrote(change.path, written)
        )
        commit = None
        if changes:
            # A restored deletion can leave nothing to commit.
            if self._git.status(self._state_worktree):
                commit = self._git.commit_all(
                    self._state_worktree, f"state: {now.isoformat()}", self._app_token.identity()
                )
            self._journal.clear()
        pushed = self._push_when_ahead()
        return PublishResponse("state-committed", commit, pushed, rejected)

    def _reject(self, change: FileChange, now: datetime) -> str:
        if change.deleted:
            outcome = "restored"
        else:
            try:
                outcome = f"kept as {self._rejected_changes.keep(change.path, now)}"
            except FileNotFoundError:
                outcome = "gone before it could be kept"
        if change.tracked:
            self._git.restore(self._state_worktree, change.path)
        logger.warning("rejected a change the runner did not write: %s (%s)", change.path, outcome)
        return change.path

    def _push_when_ahead(self) -> bool:
        head = self._git.ref_sha(self._state_worktree, "HEAD")
        if head is None or head == self._git.ref_sha(
            self._state_worktree, f"refs/remotes/{REMOTE_STATE_BRANCH}"
        ):
            return False
        try:
            self._push()
        except FactoryError as error:
            if error.error_code is not ErrorCode.PUSH_REJECTED:
                raise
            with_token(self._app_token, lambda token: self._git.fetch(self._state_worktree, token))
            self._git.rebase(self._state_worktree, REMOTE_STATE_BRANCH, self._app_token.identity())
            self._push()
        return True

    def _push(self) -> None:
        with_token(self._app_token, lambda token: self._git.push(self._state_worktree, STATE_BRANCH, token))
