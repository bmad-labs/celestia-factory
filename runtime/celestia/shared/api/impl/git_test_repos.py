"""Test helpers: real git repos under a test's tmp_path; a local bare repo stands in for GitHub."""

import os
import subprocess
from pathlib import Path

from celestia.shared.api.impl.git_cli_api import ISOLATED_ENVIRONMENT


def run_git(*arguments, cwd=None) -> str:
    environment = {**os.environ, **ISOLATED_ENVIRONMENT}
    command = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *arguments]
    return subprocess.run(
        command, cwd=cwd, env=environment, capture_output=True, text=True, check=True
    ).stdout


def make_origin(folder: Path) -> Path:
    """A bare repo `folder/origin.git` with one commit on `main` that adds README.md."""
    seed = folder / "seed"
    run_git("init", "--quiet", "--initial-branch=main", str(seed))
    (seed / "README.md").write_text("product\n")
    run_git("add", "README.md", cwd=seed)
    run_git("commit", "--quiet", "-m", "first", cwd=seed)
    run_git("clone", "--quiet", "--bare", str(seed), str(folder / "origin.git"))
    return folder / "origin.git"


def push_change(origin: Path, branch: str, path: str, text: str, scratch: Path, start: str = "main") -> str:
    """Commit `text` to `path` on `branch` of origin (created from `start` when absent); return the commit."""
    run_git("clone", "--quiet", str(origin), str(scratch))
    if run_git("ls-remote", "--heads", "origin", branch, cwd=scratch):
        run_git("checkout", "--quiet", branch, cwd=scratch)
    else:
        run_git("checkout", "--quiet", "-b", branch, f"origin/{start}", cwd=scratch)
    (scratch / path).parent.mkdir(parents=True, exist_ok=True)
    (scratch / path).write_text(text)
    run_git("add", path, cwd=scratch)
    run_git("commit", "--quiet", "-m", f"change {path}", cwd=scratch)
    run_git("push", "--quiet", "origin", branch, cwd=scratch)
    return run_git("rev-parse", "HEAD", cwd=scratch).strip()
