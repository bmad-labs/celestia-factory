from pathlib import Path

from celestia.shared.domain.apis.git_api import GitApi


def open_gate_worktree(git: GitApi, gate: Path, worktree: Path, ref: str) -> None:
    """The gate's own worktree at `ref`: the runner never commits in an Agent's worktree."""
    if (worktree / ".git").exists():
        git.reset_hard(worktree, ref)
        return
    git.worktree_prune(gate)
    git.worktree_add_detached(gate, worktree, ref)
