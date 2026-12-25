import base64
import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

from celestia.shared.domain.constants.timings import GIT_COMMAND_TIMEOUT, SSH_CONFIG_TIMEOUT
from celestia.shared.domain.types.app_identity import AppIdentity
from celestia.shared.domain.types.file_change import FileChange
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# Hooks and fsmonitor off (04-egress-api/git.md); no credential helper and no signing key, so the
# User's own credentials and keys never reach a Factory call (AD-14).
SAFETY_CONFIG = (
    "core.hooksPath=/dev/null",
    "core.fsmonitor=false",
    "credential.helper=",
    "commit.gpgsign=false",
)
# The User's global and system git config must not change what the runner does.
ISOLATED_ENVIRONMENT = {
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
}
_REJECTED_PUSH = ("[rejected]", "non-fast-forward", "fetch first")
# With no credential helper and no prompt, a refused token ends in one of these; a protected branch
# (GH006) or a repo the App cannot see is refused too.
_GITHUB_REFUSED = (
    "could not read Username",
    "Authentication failed",
    "error: 401",
    "error: 403",
    "[remote rejected]",
    "Repository not found",
)
_AUTH_HEADER_KEY = "http.https://github.com/.extraheader"
GITHUB_HOST = "github.com"
# The SSH names of github.com: the default port, and port 443 for networks that block port 22.
_GITHUB_SSH_HOSTS = frozenset({GITHUB_HOST, "ssh.github.com"})
# An SSH remote, scp-like `user@host:path` or `ssh://user@host/path`. The host must start with a letter
# or digit, so it can never reach `ssh` as an option.
_SSH_REMOTE = re.compile(
    r"(?P<user>ssh://[^@/]+@|[^@/:]+@)(?P<host>[A-Za-z0-9][A-Za-z0-9_.-]*)(?P<path>[:/].+)"
)

type Run = Callable[..., subprocess.CompletedProcess[str]]


class GitCliApi:
    """git as an argv list, never a shell.

    The token goes in a per-call header passed through the call's environment, so it is never in
    git config and never in the argv that `ps` shows.
    """

    def __init__(self, run: Run = subprocess.run, environment: Mapping[str, str] = os.environ) -> None:
        self._run = run
        # Inherited GIT_* variables (GIT_DIR, GIT_AUTHOR_*, GIT_CONFIG_PARAMETERS, …) would redirect
        # or re-identify a Factory call.
        inherited = {name: value for name, value in environment.items() if not name.startswith("GIT_")}
        self._environment = {**inherited, **ISOLATED_ENVIRONMENT}

    def is_repository(self, path: Path) -> bool:
        return (path / ".git").exists()

    def clone(self, url: str, path: Path, token: str) -> None:
        try:
            self._network(None, ["clone", "--no-checkout", url, str(path)], token)
        except FactoryError:
            # A clone cut short leaves a `.git` that the next start would take for a whole clone.
            shutil.rmtree(path, ignore_errors=True)
            raise

    def clone_local(self, source: Path, path: Path, url: str) -> None:
        try:
            self._local(None, ["clone", "--quiet", "--no-checkout", str(source), str(path)])
            self._local(path, ["remote", "set-url", "origin", url])
        except FactoryError:
            shutil.rmtree(path, ignore_errors=True)
            raise

    def fetch(self, path: Path, token: str) -> None:
        self._network(path, ["fetch", "--prune", "origin"], token)

    def ref_sha(self, path: Path, ref: str) -> str | None:
        completed = self._call(path, ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"])
        return completed.stdout.strip() if completed.returncode == 0 else None

    def current_branch(self, worktree: Path) -> str | None:
        """The branch name `HEAD` is on; `HEAD` itself means a detached worktree, which has no branch."""
        completed = self._call(worktree, ["rev-parse", "--abbrev-ref", "HEAD"])
        found = completed.stdout.strip()
        return found if completed.returncode == 0 and found and found != "HEAD" else None

    def tree_sha(self, path: Path, spec: str) -> str | None:
        completed = self._call(path, ["rev-parse", "--verify", "--quiet", spec])
        return completed.stdout.strip() if completed.returncode == 0 else None

    def archive(self, path: Path, spec: str, output: Path) -> None:
        self._local(path, ["archive", "--format=tar", f"--output={output}", spec])

    def create_root_branch(self, path: Path, branch: str, message: str, author: AppIdentity) -> None:
        empty_tree = self._local(path, ["mktree"], input_text="")
        commit = self._local(path, ["commit-tree", empty_tree, "-m", message], config=_author(author))
        self._local(path, ["branch", branch, commit])

    def worktree_prune(self, path: Path) -> None:
        self._local(path, ["worktree", "prune"])

    def worktree_remove(self, path: Path) -> None:
        """Drop a Story worktree and its admin entry, with its uncommitted files (AD-8)."""
        self._local(path, ["worktree", "remove", "--force", str(path)])

    def worktree_move(self, path: Path, worktree: Path, target: Path) -> None:
        self._local(path, ["worktree", "move", str(worktree), str(target)])

    def branch_create(self, path: Path, branch: str, start: str) -> None:
        self._local(path, ["branch", branch, start])

    def branch_delete(self, path: Path, branch: str) -> None:
        self._local(path, ["branch", "-D", branch])

    def worktree_detach(self, worktree: Path) -> None:
        self._local(worktree, ["checkout", "--quiet", "--detach"])

    def exclude(self, path: Path, pattern: str) -> None:
        exclude_file = path / ".git/info/exclude"
        lines = exclude_file.read_text(encoding="utf-8").splitlines() if exclude_file.exists() else []
        if pattern not in lines:
            exclude_file.parent.mkdir(parents=True, exist_ok=True)
            exclude_file.write_text("\n".join([*lines, pattern]) + "\n", encoding="utf-8")

    def worktree_add(self, path: Path, worktree: Path, branch: str, start: str | None) -> None:
        if start is None:
            self._local(path, ["worktree", "add", str(worktree), branch])
        else:
            self._local(path, ["worktree", "add", "-b", branch, str(worktree), start])

    def worktree_add_detached(self, path: Path, worktree: Path, ref: str) -> None:
        self._local(path, ["worktree", "add", "--detach", str(worktree), ref])

    def reset_hard(self, worktree: Path, ref: str) -> None:
        self._local(worktree, ["reset", "--quiet", "--hard", ref])

    def merge(self, worktree: Path, ref: str, author: AppIdentity) -> list[str]:
        completed = self._call(worktree, ["merge", "--no-edit", ref], config=_author(author))
        if completed.returncode == 0:
            return []
        conflicts = self._unmerged(worktree)
        if not conflicts:
            # A failure before the merge starts leaves nothing to abort, so the abort may fail too.
            self._call(worktree, ["merge", "--abort"])
            raise FactoryError(ErrorCode.UNKNOWN, f"git merge {ref} failed: {completed.stderr.strip()}")
        self._local(worktree, ["merge", "--abort"])
        return conflicts

    def merge_keeping_ours(
        self, worktree: Path, ref: str, paths: tuple[str, ...], author: AppIdentity
    ) -> list[str]:
        """Keep HEAD's version of the unmerged paths it acts on through a merge (AD-7)."""
        completed = self._call(worktree, ["merge", "--no-commit", ref], config=_author(author))
        unmerged = self._unmerged(worktree)
        if completed.returncode != 0 and not unmerged:
            # A failure before the merge starts leaves nothing to abort, so the abort may fail too.
            self._call(worktree, ["merge", "--abort"])
            raise FactoryError(ErrorCode.UNKNOWN, f"git merge {ref} failed: {completed.stderr.strip()}")
        kept = []
        # A repeated name would act twice: the second pass sees the path resolved and removes the file
        # the first pass kept.
        for path in dict.fromkeys(paths):
            # A named path the merge did not leave conflicted is not ours to touch, and its name in
            # the commit subject would claim a keep that never happened: a stale name must not
            # delete a live file.
            if path not in unmerged:
                continue
            kept.append(path)
            if not self._has_ours(worktree, path):
                # Ours deleted the path, so the delete wins: it leaves the index and the tree.
                self._local(worktree, ["rm", "--quiet", "--force", "--", path])
                continue
            self._local(worktree, ["checkout", "--ours", "--", path])
            self._local(worktree, ["add", "--", path])
        left = self._unmerged(worktree)
        if left:
            self._call(worktree, ["merge", "--abort"])
            return left
        if not self._staged(worktree) and not self._merging(worktree):
            # An already-merged ref leaves neither a staged change nor `MERGE_HEAD`, so there is no
            # merge to record and `git commit` would fail with no reason.
            return []
        message = "Merge main into staging"
        if kept:
            message += f"; keep staging's Ticket Tree for {', '.join(kept)}"
        self._local(worktree, ["commit", "--quiet", "-m", message], config=_author(author))
        return []

    def _staged(self, worktree: Path) -> bool:
        """True when the index holds a change, so a commit has something to record."""
        return self._call(worktree, ["diff", "--cached", "--quiet"]).returncode != 0

    def _merging(self, worktree: Path) -> bool:
        """True while a merge commit is still owed, so `MERGE_HEAD` exists."""
        return self._call(worktree, ["rev-parse", "--verify", "--quiet", "MERGE_HEAD"]).returncode == 0

    def _unmerged(self, worktree: Path) -> list[str]:
        """The unmerged paths as raw names, so a non-ASCII path still matches a glob (`-z` unquoted)."""
        raw = self._local(worktree, ["diff", "--name-only", "--diff-filter=U", "-z"], strip=False)
        return [path for path in raw.split("\0") if path]

    def _has_ours(self, worktree: Path, path: str) -> bool:
        """True when the index holds stage 2 for `path`, so staging kept a version to check out.

        A failed `checkout --ours` alone does not prove staging deleted the path: it also fails for a
        permission error, and removing the path then would drop staging's copy (AD-7).
        """
        raw = self._local(worktree, ["ls-files", "-u", "-z", "--", path], strip=False)
        return any(entry.split("\t", 1)[0].split(" ")[2] == "2" for entry in raw.split("\0") if entry)

    def status(self, worktree: Path) -> list[FileChange]:
        output = self._local(
            worktree,
            ["status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames"],
            strip=False,
        )
        changes = []
        for entry in output.split("\0"):
            if not entry:
                continue
            code, path = entry[:2], entry[3:]
            tracked = code != "??" and code[0] != "A"
            changes.append(FileChange(path, tracked=tracked, deleted="D" in code))
        return changes

    def worktree_ignored(self, worktree: Path) -> tuple[str, ...]:
        """Only the ignored entries, so a worktree holding one is never taken for clean."""
        output = self._local(
            worktree,
            [
                "status",
                "--porcelain=v1",
                "-z",
                "--ignored=matching",
                "--untracked-files=all",
                "--no-renames",
            ],
            strip=False,
        )
        return tuple(entry[3:] for entry in output.split("\0") if entry.startswith("!!"))

    def restore(self, worktree: Path, path: str) -> None:
        self._local(worktree, ["checkout", "HEAD", "--", path])

    def commit_all(
        self,
        worktree: Path,
        message: str,
        author: AppIdentity,
        trailers: tuple[tuple[str, str], ...] | None = None,
    ) -> str:
        self._local(worktree, ["add", "--all"])
        arguments = ["commit", "--quiet", "-m", message]
        for key, value in trailers or ():
            arguments += ["--trailer", f"{key}={value}"]
        self._local(worktree, arguments, config=_author(author))
        return self._local(worktree, ["rev-parse", "HEAD"])

    def push(self, worktree: Path, branch: str, token: str) -> None:
        self._network(worktree, ["push", "origin", f"HEAD:refs/heads/{branch}"], token)

    def remote_url(self, path: Path) -> str | None:
        """`origin` of the repo at `path`, with an SSH host alias of github.com written as `github.com`.

        A User with two GitHub accounts names each one by a `Host` alias in `~/.ssh/config`, so `origin`
        can read `git@work.github.com:acme/shop.git` while it is a github.com repo.
        """
        completed = self._call(path, ["remote", "get-url", "origin"])
        if completed.returncode != 0:
            return None
        url = completed.stdout.strip()
        match = _SSH_REMOTE.fullmatch(url)
        if (
            match is None
            or match["host"] == GITHUB_HOST
            or self._ssh_host_name(match["host"]) not in _GITHUB_SSH_HOSTS
        ):
            return url
        return f"{match['user']}{GITHUB_HOST}{match['path']}"

    def toplevel(self, path: Path) -> Path | None:
        completed = self._call(path, ["rev-parse", "--show-toplevel"])
        root = completed.stdout.strip()
        return Path(root) if completed.returncode == 0 and root else None

    def rebase(self, worktree: Path, onto: str, author: AppIdentity) -> None:
        completed = self._call(worktree, ["rebase", onto], config=_author(author))
        if completed.returncode != 0:
            self._call(worktree, ["rebase", "--abort"], config=_author(author))
            raise FactoryError(
                ErrorCode.PUSH_REJECTED, f"rebase onto {onto} stopped: {completed.stderr.strip()}"
            )

    def merge_base(self, path: Path, base: str, head: str) -> str | None:
        completed = self._call(path, ["merge-base", base, head])
        found = completed.stdout.strip()
        return found if completed.returncode == 0 and found else None

    def changed_paths(self, path: Path, base: str, head: str) -> tuple[str, ...]:
        """Every path the diff touches, rename sources included, so a moved file is still a change."""
        raw = self._local(path, ["diff", "--name-status", "-M", "-z", f"{base}...{head}"], strip=False)
        fields = [field for field in raw.split("\0") if field]
        changed: list[str] = []
        index = 0
        while index < len(fields):
            status = fields[index]
            index += 1
            if status[:1] in ("R", "C"):
                changed.extend((fields[index], fields[index + 1]))
                index += 2
            else:
                changed.append(fields[index])
                index += 1
        return tuple(dict.fromkeys(changed))

    def diff(self, path: Path, base: str, head: str, paths: tuple[str, ...] = ()) -> str:
        # git shows a moved file as one block with its new path, and it pairs two empty files by itself. The
        # rules read every path of the diff, so a move is one deleted and one added file here.
        arguments = ["diff", "-U0", "--no-renames", base, head]
        if paths:
            arguments += ["--", *paths]
        return self._local(path, arguments, strip=False)

    def commit_subjects(self, path: Path, base: str | None, head: str) -> tuple[str, ...]:
        span = head if base is None else f"{base}..{head}"
        text = self._local(path, ["log", "--format=%s", span])
        return tuple(line for line in text.splitlines() if line)

    def commit_ids(self, path: Path, base: str, head: str) -> tuple[str, ...]:
        text = self._local(path, ["log", "--format=%H", f"{base}..{head}"])
        return tuple(line for line in text.splitlines() if line)

    def file_at(self, path: Path, ref: str, file: str) -> str | None:
        completed = self._call(path, ["show", f"{ref}:{file}"])
        return completed.stdout if completed.returncode == 0 else None

    def ls_tree(self, path: Path, ref: str) -> tuple[str, ...]:
        """The tree's paths as raw names (`-z`), so a non-ASCII name still matches a spec pattern."""
        raw = self._local(path, ["ls-tree", "-r", "--name-only", "-z", ref], strip=False)
        return tuple(name for name in raw.split("\0") if name)

    def _local(
        self,
        path: Path | None,
        arguments: list[str],
        config: tuple[str, ...] = (),
        input_text: str | None = None,
        strip: bool = True,
    ) -> str:
        completed = self._call(path, arguments, config, input_text)
        if completed.returncode != 0:
            raise FactoryError(ErrorCode.UNKNOWN, f"git {arguments[0]} failed: {completed.stderr.strip()}")
        return completed.stdout.strip() if strip else completed.stdout

    def _network(self, path: Path | None, arguments: list[str], token: str) -> None:
        completed = self._call(path, arguments, token=token)
        if completed.returncode == 0:
            return
        error = completed.stderr.strip()
        command = f"git {arguments[0]}"
        if any(marker in error for marker in _GITHUB_REFUSED):
            raise FactoryError(ErrorCode.GITHUB_REJECTED, f"{command}: {error}")
        if arguments[0] == "push" and any(marker in error for marker in _REJECTED_PUSH):
            raise FactoryError(ErrorCode.PUSH_REJECTED, f"{command}: {error}")
        raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, f"{command}: {error}")

    def _ssh_host_name(self, host: str) -> str | None:
        """The `HostName` that `~/.ssh/config` gives `host`; `ssh -G` prints the config and never connects."""
        try:
            completed = self._run(
                ["ssh", "-G", host],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                stdin=subprocess.DEVNULL,
                env=self._environment,
                timeout=SSH_CONFIG_TIMEOUT.total_seconds(),
                check=False,
            )
        except OSError, subprocess.TimeoutExpired:
            return None
        if completed.returncode != 0:
            return None
        for line in completed.stdout.splitlines():
            key, _, value = line.partition(" ")
            if key == "hostname":
                return value.strip()
        return None

    def _call(
        self,
        path: Path | None,
        arguments: list[str],
        config: tuple[str, ...] = (),
        input_text: str | None = None,
        token: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        argv = ["git"]
        for setting in (*SAFETY_CONFIG, *config):
            argv += ["-c", setting]
        if path is not None:
            argv += ["-C", str(path)]
        argv += arguments
        try:
            return self._run(
                argv,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                input=input_text,
                env=self._environment if token is None else {**self._environment, **_auth_header(token)},
                timeout=GIT_COMMAND_TIMEOUT.total_seconds(),
                check=False,
            )
        except subprocess.TimeoutExpired:
            code = ErrorCode.UNKNOWN if token is None else ErrorCode.GITHUB_UNAVAILABLE
            raise FactoryError(code, f"git {arguments[0]} timed out") from None


def _author(author: AppIdentity) -> tuple[str, str]:
    return (f"user.name={author.author_name}", f"user.email={author.author_email}")


def _auth_header(token: str) -> dict[str, str]:
    """The header as per-call environment config (`GIT_CONFIG_COUNT`), so it stays out of argv."""
    credentials = base64.b64encode(f"x-access-token:{token}".encode()).decode("ascii")
    return {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": _AUTH_HEADER_KEY,
        "GIT_CONFIG_VALUE_0": f"AUTHORIZATION: basic {credentials}",
    }
