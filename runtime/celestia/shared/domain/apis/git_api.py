from pathlib import Path
from typing import Protocol

from celestia.shared.domain.types.app_identity import AppIdentity
from celestia.shared.domain.types.file_change import FileChange


class GitApi(Protocol):
    """git as the runner runs it. A network call takes the installation token for that call only.

    A failure raises `FactoryError`: `CF503` push rejected or rebase conflict, `CF502` token
    refused, `CF501` remote did not answer or timeout, `CF999` any other failure.
    """

    def is_repository(self, path: Path) -> bool: ...

    def clone(self, url: str, path: Path, token: str) -> None:
        """Clone without a checkout: the clone only holds worktrees."""
        ...

    def clone_local(self, source: Path, path: Path, url: str) -> None:
        """Clone the local repo `source` without a checkout, then point `origin` at `url`.

        Objects come from the local disk, so only a fetch from `url` goes over the network.
        """
        ...

    def fetch(self, path: Path, token: str) -> None: ...

    def ref_sha(self, path: Path, ref: str) -> str | None:
        """The commit a ref points to, or None when the ref does not exist."""
        ...

    def current_branch(self, worktree: Path) -> str | None:
        """The branch the worktree's HEAD is on; None on a detached HEAD or outside a git worktree."""
        ...

    def tree_sha(self, path: Path, spec: str) -> str | None:
        """The SHA of the tree `spec` names, such as `origin/main:.factory-runtime`; None when absent."""
        ...

    def archive(self, path: Path, spec: str, output: Path) -> None:
        """Write the tree `spec` names to `output` as a tar file, without a checkout."""
        ...

    def create_root_branch(self, path: Path, branch: str, message: str, author: AppIdentity) -> None:
        """A new branch whose one commit has no parent and an empty tree."""
        ...

    def worktree_prune(self, path: Path) -> None:
        """Forget worktrees whose folder is gone, so their branch can be checked out again."""
        ...

    def worktree_remove(self, path: Path) -> None:
        """`git worktree remove --force <path>`: drop a Story worktree and its admin entry (AD-8)."""
        ...

    def worktree_move(self, path: Path, worktree: Path, target: Path) -> None:
        """Move a registered worktree with its admin entry, so its HEAD and commits still resolve."""
        ...

    def branch_create(self, path: Path, branch: str, start: str) -> None:
        """Create `branch` at `start` without checking it out, so the commit stays reachable."""
        ...

    def branch_delete(self, path: Path, branch: str) -> None:
        """`git branch -D <branch>`: drop a branch this dispatch made and then refused to use."""
        ...

    def worktree_detach(self, worktree: Path) -> None:
        """Detach the worktree's HEAD, so the branch it held is free for another worktree."""
        ...

    def exclude(self, path: Path, pattern: str) -> None:
        """Add a pattern to the clone's `info/exclude`, shared by all its worktrees."""
        ...

    def worktree_add(self, path: Path, worktree: Path, branch: str, start: str | None) -> None:
        """Check out `branch` in `worktree`; with `start`, first create `branch` at `start`."""
        ...

    def worktree_add_detached(self, path: Path, worktree: Path, ref: str) -> None:
        """Check out `ref` in `worktree` on a detached HEAD, so no branch moves with its commits."""
        ...

    def reset_hard(self, worktree: Path, ref: str) -> None:
        """Move the worktree's HEAD, index and files to `ref`; a merge left half-done is dropped."""
        ...

    def merge(self, worktree: Path, ref: str, author: AppIdentity) -> list[str]:
        """Merge `ref` into HEAD with the default message; return the conflicting paths, after an abort.

        An empty list means the merge is done.
        """
        ...

    def merge_keeping_ours(
        self, worktree: Path, ref: str, paths: tuple[str, ...], author: AppIdentity
    ) -> list[str]:
        """Merge `ref` into HEAD, keep HEAD's version of the unmerged paths it acts on, then commit.

        The commit message names the kept paths, and no commit is made when nothing is staged.
        Returns any conflict left, after an abort; an empty list means the merge is done.
        """
        ...

    def status(self, worktree: Path) -> list[FileChange]: ...

    def worktree_ignored(self, worktree: Path) -> tuple[str, ...]:
        """`git status --porcelain --ignored`: the ignored paths a worktree removal would delete."""
        ...

    def restore(self, worktree: Path, path: str) -> None:
        """Put back the committed version of one path."""
        ...

    def commit_all(
        self,
        worktree: Path,
        message: str,
        author: AppIdentity,
        trailers: tuple[tuple[str, str], ...] | None = None,
    ) -> str:
        """Stage every change and commit it, each trailer as `--trailer <key>=<value>`; return the commit."""
        ...

    def push(self, worktree: Path, branch: str, token: str) -> None:
        """Push HEAD to `branch` on origin."""
        ...

    def remote_url(self, path: Path) -> str | None:
        """The URL of `origin` in the repo at `path`, or None when there is none.

        An SSH host alias whose HostName is github.com comes back with the host written as `github.com`.
        """
        ...

    def toplevel(self, path: Path) -> Path | None:
        """The root of the work tree `path` is inside, or None when it is not in a git work tree."""
        ...

    def rebase(self, worktree: Path, onto: str, author: AppIdentity) -> None:
        """Replay local commits onto `onto`; on a conflict, abort and raise `CF503`."""
        ...

    def merge_base(self, path: Path, base: str, head: str) -> str | None:
        """The commit `base` and `head` branched from; None when they share no history."""
        ...

    def changed_paths(self, path: Path, base: str, head: str) -> tuple[str, ...]:
        """`git diff --name-only <base>...<head>`: the paths the head changes since the branch point."""
        ...

    def diff(self, path: Path, base: str, head: str, paths: tuple[str, ...] = ()) -> str:
        """`git diff -U0 <base> <head>` over `paths` when given: the added and removed lines, which step 3 reads."""
        ...

    def commit_subjects(self, path: Path, base: str | None, head: str) -> tuple[str, ...]:
        """`git log --format=%s <base>..<head>`, or every subject of `head` when `base` is None.

        The gate clone's squash merge of a Setup PR carries `<Story id>: <title>` (`github.md:74`), so the
        sync matches a merged Setup Story to the commit that brought it to `main`. A `base` of None reads
        the whole history, which a retry after a refused sync needs: `staging` may already hold `main`.
        """
        ...

    def commit_ids(self, path: Path, base: str, head: str) -> tuple[str, ...]:
        """`git log --format=%H <base>..<head>`: the commits after `base` that reached `head`."""
        ...

    def file_at(self, path: Path, ref: str, file: str) -> str | None:
        """`git show <ref>:<file>`: the text the commit holds, or None when it holds no such file."""
        ...

    def ls_tree(self, path: Path, ref: str) -> tuple[str, ...]:
        """`git ls-tree -r --name-only <ref>`: every file path the commit holds, from its root."""
        ...
