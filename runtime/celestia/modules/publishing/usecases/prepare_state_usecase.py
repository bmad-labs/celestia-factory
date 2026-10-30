from pathlib import Path

from celestia.modules.publishing.models.responses.publish_response import PublishResponse
from celestia.modules.publishing.usecases.with_token import with_token
from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.constants.branches import REMOTE_STATE_BRANCH, STATE_BRANCH, STATE_WORKTREE
from celestia.shared.domain.types.github_repo import GitHubRepo

ROOT_COMMIT_MESSAGE = "factory state"
# A snapshot temp file left by a crash must never be committed.
TEMPORARY_FILES = "*.tmp"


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
            with_token(self._app_token, lambda token: self._git.clone(self._repo.url, self._gate, token))
        self._git.exclude(self._gate, TEMPORARY_FILES)
        if self._git.is_repository(state):
            return PublishResponse("state-ready")
        with_token(self._app_token, lambda token: self._git.fetch(self._gate, token))
        # A `state/` folder deleted by hand stays registered and blocks `worktree add`.
        self._git.worktree_prune(self._gate)
        if self._git.ref_sha(self._gate, f"refs/heads/{STATE_BRANCH}") is not None:
            self._git.worktree_add(self._gate, state, STATE_BRANCH, None)
        elif self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_STATE_BRANCH}") is not None:
            self._git.worktree_add(self._gate, state, STATE_BRANCH, REMOTE_STATE_BRANCH)
        else:
            identity = self._app_token.identity()
            self._git.create_root_branch(self._gate, STATE_BRANCH, ROOT_COMMIT_MESSAGE, identity)
            self._git.worktree_add(self._gate, state, STATE_BRANCH, None)
        return PublishResponse("state-ready")
