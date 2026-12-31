"""Test fakes for the publishing use cases."""

import shutil

from celestia.shared.domain.types.app_identity import AppIdentity
from celestia.shared.domain.types.file_change import FileChange
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

IDENTITY = AppIdentity("celestia-factory", 4242)
REMOTE_REF = "refs/remotes/origin/factory/state"


class FakeAppToken:
    def __init__(self):
        self.minted = 1
        self.calls = []

    def current(self):
        self.calls.append("current")
        return f"token{self.minted}"

    def renew(self):
        self.calls.append("renew")
        self.minted += 1
        return f"token{self.minted}"

    def identity(self):
        return IDENTITY


class FakeGit:
    """git over an in-memory worktree. `failures[name]` lists errors the next calls of `name` raise."""

    def __init__(
        self,
        repositories=(),
        refs=None,
        changes=(),
        trees=None,
        branches=None,
        changed=(),
        files=None,
        reset_moves_head=False,
        remotes=None,
        subjects=None,
    ):
        self.repositories = set(repositories)
        self.refs = dict(refs or {})
        self.trees = dict(trees or {})
        self.changes = list(changes)
        self.changed = list(changed)
        self.branches = dict(branches or {})
        self.files = dict(files or {})
        self.subjects = dict(subjects or {})
        self.conflicts = []
        self.kept_conflicts = []
        self.failures = {}
        self.calls = []
        self.commits = []
        self.reset_moves_head = reset_moves_head
        self.remotes = dict(remotes or {})
        self.merge_bases: dict[tuple[str, str], str | None] = {}
        # The changed paths of one head, where a test reads more than one branch.
        self.changed_at: dict[str, tuple[str, ...]] = {}

    def _call(self, name, *arguments):
        self.calls.append((name, *arguments))
        pending = self.failures.get(name)
        if pending:
            raise pending.pop(0)

    def is_repository(self, path):
        return path in self.repositories

    def clone(self, url, path, token):
        self._call("clone", url, path, token)
        self.repositories.add(path)

    def clone_local(self, source, path, url):
        self._call("clone_local", source, path, url)
        self.repositories.add(path)

    def fetch(self, path, token):
        self._call("fetch", path, token)

    def ref_sha(self, path, ref):
        return self.refs.get(ref)

    def remote_url(self, path):
        return self.remotes.get(path)

    def merge_base(self, path, base, head):
        return self.merge_bases.get((base, head), "base")

    def current_branch(self, worktree):
        return self.branches.get(worktree)

    def tree_sha(self, path, spec):
        return self.trees.get(spec)

    def archive(self, path, spec, output):
        self._call("archive", spec, output)

    def create_root_branch(self, path, branch, message, author):
        self._call("create_root_branch", path, branch, message, author)
        self.refs[f"refs/heads/{branch}"] = "root"

    def worktree_prune(self, path):
        self._call("worktree_prune", path)

    def worktree_remove(self, path):
        self._call("worktree_remove", path)
        self.repositories.discard(path)
        self.branches.pop(path, None)
        shutil.rmtree(path, ignore_errors=True)

    def worktree_move(self, path, worktree, target):
        self._call("worktree_move", path, worktree, target)
        shutil.move(str(worktree), str(target))

    def branch_create(self, path, branch, start):
        self._call("branch_create", path, branch, start)
        self.refs[f"refs/heads/{branch}"] = start

    def branch_delete(self, path, branch):
        self._call("branch_delete", path, branch)
        self.refs.pop(f"refs/heads/{branch}", None)

    def worktree_detach(self, worktree):
        self._call("worktree_detach", worktree)
        self.branches[worktree] = None

    def exclude(self, path, pattern):
        self._call("exclude", path, pattern)

    def worktree_add(self, path, worktree, branch, start):
        self._call("worktree_add", path, worktree, branch, start)
        self.repositories.add(worktree)
        self.branches[worktree] = branch
        if start is not None:
            self.refs[f"refs/heads/{branch}"] = start

    def worktree_add_detached(self, path, worktree, ref):
        self._call("worktree_add_detached", path, worktree, ref)
        self.repositories.add(worktree)
        self.branches[worktree] = None

    def reset_hard(self, worktree, ref):
        self._call("reset_hard", worktree, ref)
        if self.reset_moves_head and ref in self.refs:
            self.refs["HEAD"] = self.refs[ref]

    def merge(self, worktree, ref, author):
        self._call("merge", worktree, ref, author)
        return list(self.conflicts)

    def merge_keeping_ours(self, worktree, ref, paths, author):
        self._call("merge_keeping_ours", worktree, ref, paths, author)
        return list(self.kept_conflicts)

    def status(self, worktree):
        return list(self.changes)

    def changed_paths(self, path, base, head):
        return tuple(self.changed_at.get(head, self.changed))

    def commit_subjects(self, path, base, head):
        self._call("commit_subjects", base, head)
        span = head if base is None else f"{base}..{head}"
        return tuple(self.subjects.get(span, ()))

    def commit_ids(self, path, base, head):
        return tuple(self.subjects.get(f"{base}..{head}ids", ()))

    def file_at(self, path, ref, file):
        self._call("file_at", ref, file)
        return self.files.get(f"{ref}:{file}")

    def ls_tree(self, path, ref):
        """Every path `files` gives this commit, so a tree read and a file read stay one fixture."""
        self._call("ls_tree", ref)
        prefix = f"{ref}:"
        return tuple(key.removeprefix(prefix) for key in self.files if key.startswith(prefix))

    def restore(self, worktree, path):
        self._call("restore", path)
        self.changes = [change for change in self.changes if change.path != path]

    def commit_all(self, worktree, message, author):
        self._call("commit_all", message, author)
        self.commits.append(list(self.changes))
        self.changes = []
        self.refs["HEAD"] = f"c{len(self.commits)}"
        return self.refs["HEAD"]

    def push(self, worktree, branch, token):
        self._call("push", branch, token)
        self.refs[REMOTE_REF] = self.refs["HEAD"]

    def rebase(self, worktree, onto, author):
        self._call("rebase", onto, author)


class FakeRejectedChanges:
    """Moves strays aside in the FakeGit worktree; a path in `vanished` is gone when it is kept."""

    def __init__(self, git, vanished=()):
        self.git = git
        self.vanished = set(vanished)

    def keep(self, path, now):
        if path in self.vanished:
            raise FileNotFoundError(path)
        kept = f".factory/archive/rejected/{now:%Y%m%dT%H%M%S%fZ}/{path}"
        self.git.changes = [change for change in self.git.changes if change.path != path]
        self.git.changes.append(FileChange(kept, tracked=False, deleted=False))
        return kept


class FakeWriteJournal:
    def __init__(self, paths=()):
        self.written = set(paths)

    def note(self, path):
        self.written.add(path)

    def paths(self):
        return frozenset(self.written)

    def clear(self):
        self.written = set()


def push_rejected():
    return FactoryError(ErrorCode.PUSH_REJECTED)


def token_refused():
    return FactoryError(ErrorCode.GITHUB_REJECTED)
