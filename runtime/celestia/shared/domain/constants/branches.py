# The runner's own branch for `.factory/`; it never merges into `staging` or `main` (AD-4).
STATE_BRANCH = "factory/state"
REMOTE_STATE_BRANCH = f"origin/{STATE_BRANCH}"
# The gate clone's worktree of STATE_BRANCH, `~/.celestia/<repo>/gate/state/`.
STATE_WORKTREE = "state"
