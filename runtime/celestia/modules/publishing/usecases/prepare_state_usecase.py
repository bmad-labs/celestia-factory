import logging
import shutil
from pathlib import Path

from celestia.modules.publishing.models.responses.publish_response import PublishResponse
from celestia.shared.common.utils.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STATE_BRANCH, STATE_BRANCH, STATE_WORKTREE
from celestia.shared.domain.types.github_repo import GitHubRepo

ROOT_COMMIT_MESSAGE = "factory state"
# A snapshot temp file left by a crash must never be committed.
TEMPORARY_FILES = "*.tmp"
# The records folder lives under the state worktree; a tick may write it before the worktree exists.
FACTORY_FOLDER = ".factory"
STASH_SUFFIX = ".pre-worktree"
NOT_A_CLONE_SUFFIX = ".not-a-clone"

logger = logging.getLogger(__name__)


class PrepareStateUseCase:
    """Runner start: the gate clone and its `state/` worktree on `factory/state` (AD-4)."""

    def __init__(self, git: GitApi, app_token: AppTokenApi, repo: GitHubRepo, gate: Path) -> None:
        self._git = git
        self._app_token = app_token
        self._repo = repo
        self._gate = gate

    def execute(self) -> PublishResponse:
        state = self._gate / STATE_WORKTREE
        if not self._git.is_repository(self._gate):
            self._stash_gate()
            with_token(self._app_token, lambda token: self._git.clone(self._repo.url, self._gate, token))
            self._restore_gate()
        self._git.exclude(self._gate, TEMPORARY_FILES)
        if self._git.is_repository(state):
            return PublishResponse("state-ready")
        with_token(self._app_token, lambda token: self._git.fetch(self._gate, token))
        # A `state/` folder deleted by hand stays registered and blocks `worktree add`.
        self._git.worktree_prune(self._gate)
        stashed = self._stash_folder(state)
        try:
            if self._git.ref_sha(self._gate, f"refs/heads/{STATE_BRANCH}") is not None:
                self._git.worktree_add(self._gate, state, STATE_BRANCH, None)
            elif self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_STATE_BRANCH}") is not None:
                self._git.worktree_add(self._gate, state, STATE_BRANCH, REMOTE_STATE_BRANCH)
            else:
                identity = self._app_token.identity()
                self._git.create_root_branch(self._gate, STATE_BRANCH, ROOT_COMMIT_MESSAGE, identity)
                self._git.worktree_add(self._gate, state, STATE_BRANCH, None)
        except BaseException:
            self._restore(stashed, state)
            raise
        self._restore(stashed, state)
        return PublishResponse("state-ready")

    def _stash_gate(self) -> None:
        """Move a `gate` folder that is not a clone aside, so `git clone` can make one there.

        A start that failed after `gate/state/` was written leaves no `.git`, and `git clone` refuses a
        destination that exists and is not empty. A failed clone keeps the stash, so the next start
        copies its records back after its own clone.
        """
        if not self._gate.exists():
            return
        stash = self._gate.with_name(self._gate.name + NOT_A_CLONE_SUFFIX)
        if stash.exists():
            shutil.rmtree(stash)
        self._gate.rename(stash)
        logger.warning("%s is not a git clone; it moves to %s so the clone can be made", self._gate, stash)

    def _restore_gate(self) -> None:
        """Copy the records the stashed folder held into the new clone, then drop the stash."""
        stash = self._gate.with_name(self._gate.name + NOT_A_CLONE_SUFFIX)
        if not stash.is_dir():
            return
        records = stash / STATE_WORKTREE / FACTORY_FOLDER
        if records.is_dir():
            restored = self._gate / STATE_WORKTREE / FACTORY_FOLDER
            restored.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(records, restored, dirs_exist_ok=True)
        shutil.rmtree(stash, ignore_errors=True)

    def _stash_folder(self, state: Path) -> Path | None:
        """Move a plain `state/` folder aside so `worktree add` can create one there.

        A tick can write records to `state/.factory` before this loop first runs, and `worktree add`
        refuses a folder that already exists. The records are copied back after the worktree is made.
        """
        if not state.is_dir() or (state / ".git").exists():
            return None
        stash = state.with_name(state.name + STASH_SUFFIX)
        if stash.exists():
            shutil.rmtree(stash)
        state.rename(stash)
        logger.info("%s existed before its worktree; its records move in after it is made", state)
        return stash

    def _restore(self, stash: Path | None, state: Path) -> None:
        if stash is None:
            return
        if not state.exists():
            # No worktree was made (a failed add, or a fake in a test): put the folder back as it was.
            stash.rename(state)
            return
        records = stash / FACTORY_FOLDER
        if records.is_dir():
            state.mkdir(parents=True, exist_ok=True)
            shutil.copytree(records, state / FACTORY_FOLDER, dirs_exist_ok=True)
        shutil.rmtree(stash, ignore_errors=True)
