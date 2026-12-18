# The runner's own branch for `.factory/`; it never merges into `staging` or `main` (AD-4).
STATE_BRANCH = "factory/state"
REMOTE_STATE_BRANCH = f"origin/{STATE_BRANCH}"
# The gate clone's worktree of STATE_BRANCH, `~/.celestia/<repo>/gate/state/`.
STATE_WORKTREE = "state"
# The `factory.toml` `main_branch` a file without the key gets; read it through `MainBranch`.
DEFAULT_MAIN_BRANCH = "main"
STAGING_BRANCH = "staging"
REMOTE_STAGING_BRANCH = f"origin/{STAGING_BRANCH}"
# The head branch of every Plan PR (AD-23 Plan row).
PLAN_BRANCH_PREFIX = "plan/"
# The head branch of every Retro PR (AD-23 Retro row).
RETRO_BRANCH_PREFIX = "retro/"
# The head branch of every Setup PR: `setup/<slug>` from `main` (AD-7, AD-23 Setup row).
SETUP_BRANCH_PREFIX = "setup/"
# The BMAD layout the Factory reads: the plan, its specs and its implementation records (AD-6, D3).
PLANNING_ARTIFACTS = ".ai-aftifacts/planning-artifacts"
IMPLEMENTATION_ARTIFACTS = ".ai-aftifacts/implementation-artifacts"
# The gate clone's runner-only merge workspace, `~/.celestia/<repo>/gate/merge/`.
MERGE_WORKTREE = "merge"
# The gate clone's Wiki publish checkout, `~/.celestia/<repo>/gate/wiki/`: its own tree, so a publish
# never moves the folder the plan is read from.
WIKI_WORKTREE = "wiki"
# The gate clone's readiness checkout, `~/.celestia/<repo>/gate/readiness/`; the sync owns `merge/`.
READINESS_WORKTREE = "readiness"
# The gate clone's worktree at a Plan PR head, `~/.celestia/<repo>/gate/approve/`: one commit is made there.
APPROVE_WORKTREE = "approve"
# The work clone's worktree at `staging` HEAD, `~/.celestia/<repo>/work/staging/`.
STAGING_WORKTREE = "staging"


def setup_branch(slug: str) -> str:
    """The one branch AD-7 gives a Setup Story: `setup/<slug>`, cut from `main`."""
    return f"{SETUP_BRANCH_PREFIX}{slug}"
