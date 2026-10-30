# The runner's own branch for `.factory/`; it never merges into `staging` or `main` (AD-4).
STATE_BRANCH = "factory/state"
REMOTE_STATE_BRANCH = f"origin/{STATE_BRANCH}"
# The gate clone's worktree of STATE_BRANCH, `~/.celestia/<repo>/gate/state/`.
STATE_WORKTREE = "state"
MAIN_BRANCH = "main"
STAGING_BRANCH = "staging"
REMOTE_MAIN_BRANCH = f"origin/{MAIN_BRANCH}"
REMOTE_STAGING_BRANCH = f"origin/{STAGING_BRANCH}"
# The gate clone's runner-only merge workspace, `~/.celestia/<repo>/gate/merge/`.
MERGE_WORKTREE = "merge"
# The work clone's worktree at `staging` HEAD, `~/.celestia/<repo>/work/staging/`.
STAGING_WORKTREE = "staging"
