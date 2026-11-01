"""Lay out the Story 2.11 UAT: a scratch home, a scratch runtime with a fixed token, a local GitHub
stand-in on PATH, and a work clone whose Role worktrees carry their own branches.

Nothing here touches the User's GitHub, keychain, product repo or tmux server.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path("/tmp/cfuat-211")
HOME = ROOT / "home"
RUNTIME = ROOT / "runtime"
BIN = ROOT / "bin"
ORIGIN = ROOT / "origin.git"
RUN_DIR = Path(__file__).resolve().parent
PROJECT = RUN_DIR.parents[3]

TOKEN_STAND_IN = '''"""UAT stand-in: the Factory App installation token, with no keychain and no network (Story 2.11)."""

from celestia.shared.domain.types.app_identity import AppIdentity


class AppTokenOnFirstUse:
    """Answers a fake token per mint; `renew` moves it, so a 401 retry is visible in the gh log."""

    def __init__(self, config, build):
        self._minted = 0

    def current(self):
        return f"uat-token-{self._minted + 1}"

    def renew(self):
        self._minted += 1
        return f"uat-token-{self._minted + 1}"

    def identity(self):
        return AppIdentity("celestia-factory", 4242)
'''

SETTINGS = {
    "budget_usd_per_day": "25",
    "user_priorities_path": '"docs/priorities.md"',
    "user_github_login": '"octocat"',
    "github_app_id": "123456",
    "github_installation_id": "7890",
    "board_project_number": "3",
}


def run(*arguments, cwd=None):
    return subprocess.run(arguments, cwd=cwd, check=True, capture_output=True, text=True)


def config(directory: Path) -> None:
    """A config folder the runner loads: the shipped defaults, the six User keys, the python checks."""
    text = (PROJECT / "runtime/config/factory.toml").read_text(encoding="utf-8")
    for key, value in SETTINGS.items():
        text = re.sub(rf"^{re.escape(key)} = .*$", f"{key} = {value}", text, count=1, flags=re.MULTILINE)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "factory.toml").write_text(text, encoding="utf-8")
    shutil.copy(PROJECT / "installer/presets/python/quality.toml", directory / "quality.toml")


def runtime() -> None:
    shutil.copytree(
        PROJECT / "runtime", RUNTIME, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True
    )
    (RUNTIME / "celestia/shared/api/impl/app_token_on_first_use.py").write_text(
        TOKEN_STAND_IN, encoding="utf-8"
    )
    config(RUNTIME / "config")


def shims() -> None:
    BIN.mkdir(parents=True, exist_ok=True)
    gh = BIN / "gh"
    gh.write_text(f'#!/bin/sh\nexec python3 "{RUN_DIR}/fake-gh.py" "$@"\n', encoding="utf-8")
    gh.chmod(0o755)
    cli = BIN / "celestia"
    cli.write_text(
        f'#!/bin/sh\nexec uv run --no-project "{RUNTIME}/celestia/apps/cli_app.py" "$@"\n',
        encoding="utf-8",
    )
    cli.chmod(0o755)


def repository() -> None:
    """A bare origin with `staging`, and the work clone AD-8 gives each Role: its own worktree."""
    run("git", "init", "--quiet", "--bare", "--initial-branch=staging", str(ORIGIN))
    seed = ROOT / "seed"
    run("git", "init", "--quiet", "--initial-branch=staging", str(seed))
    (seed / "README.md").write_text("the product\n", encoding="utf-8")
    run("git", "-C", str(seed), "add", "--all")
    run(
        "git",
        "-C",
        str(seed),
        "-c",
        "user.name=uat",
        "-c",
        "user.email=uat@example.com",
        "commit",
        "--quiet",
        "-m",
        "the first commit",
    )
    run("git", "-C", str(seed), "push", "--quiet", str(ORIGIN), "staging")

    work = HOME / "work"
    run("git", "clone", "--quiet", "--no-checkout", str(ORIGIN), str(work))
    for role, branch in (("po", "plan/uat"), ("architect", "blueprint/uat")):
        worktree = work / role
        run("git", "-C", str(work), "worktree", "add", "--quiet", "--detach", str(worktree), "origin/staging")
        run("git", "-C", str(worktree), "switch", "--quiet", "-c", branch)
        (worktree / f"{role}.md").write_text(f"{role} work\n", encoding="utf-8")
        run("git", "-C", str(worktree), "add", "--all")
        run(
            "git",
            "-C",
            str(worktree),
            "-c",
            "user.name=uat",
            "-c",
            "user.email=uat@example.com",
            "commit",
            "--quiet",
            "-m",
            f"{branch}: the work",
        )


def main() -> int:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for folder in (HOME / "registry", HOME / "logs", HOME / "bin"):
        folder.mkdir(parents=True)
    runtime()
    shims()
    repository()
    (ROOT / "gh-state.json").write_text(
        json.dumps({"next_pr": 42, "next_issue": 60, "next_comment": 1003}), "utf-8"
    )
    print(f"home {HOME}\nruntime {RUNTIME}\norigin {ORIGIN}\nwork {HOME / 'work'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
