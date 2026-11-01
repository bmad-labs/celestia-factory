"""Lay out the Story 2.7 UAT: a scratch home, a scratch runtime with a fixed token, a stand-in `gh`.

Nothing here touches the User's GitHub, keychain, product repo or tmux server.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path("/tmp/cfuat-27")
HOME = ROOT / "home"
RUNTIME = ROOT / "runtime"
BIN = HOME / "bin"
RUN_DIR = Path(__file__).resolve().parent
PROJECT = RUN_DIR.parents[3]

SETTINGS = {
    "budget_usd_per_day": "10",
    "user_priorities_path": '"docs/priorities.md"',
    "user_github_login": '"octocat"',
    "github_app_id": "123456",
    "github_installation_id": "7890",
    "board_project_number": "3",
}

TOKEN_STAND_IN = '''"""UAT stand-in: the Factory App token, with no keychain and no network (Story 2.7)."""

from celestia.shared.domain.types.app_identity import AppIdentity


class AppTokenOnFirstUse:
    """Answers a fake token, so the runner starts without the keychain."""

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


def run(*arguments, cwd=None):
    return subprocess.run(arguments, cwd=cwd, check=True, capture_output=True, text=True)


def runtime() -> None:
    shutil.copytree(
        PROJECT / "runtime", RUNTIME, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True
    )
    (RUNTIME / "celestia/shared/api/impl/app_token_on_first_use.py").write_text(
        TOKEN_STAND_IN, encoding="utf-8"
    )
    config(RUNTIME / "config")


def config(directory: Path) -> None:
    """A config folder the runner loads: the shipped defaults, the six User keys, the python checks."""
    text = (PROJECT / "runtime/config/factory.toml").read_text(encoding="utf-8")
    for key, value in SETTINGS.items():
        text = re.sub(rf"^{re.escape(key)} = .*$", f"{key} = {value}", text, count=1, flags=re.MULTILINE)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "factory.toml").write_text(text, encoding="utf-8")
    shutil.copy(PROJECT / "installer/presets/python/quality.toml", directory / "quality.toml")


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


def state_worktree() -> None:
    """The gate repo and its `state` worktree, with `.factory/` ignored, so a seeded record survives."""
    run("git", "init", "--quiet", "--initial-branch=main", str(HOME / "gate"))
    (HOME / "gate/.gitignore").write_text(".factory/\n", encoding="utf-8")
    run("git", "-C", str(HOME / "gate"), "add", "--all")
    run(
        "git",
        "-C",
        str(HOME / "gate"),
        "-c",
        "user.name=uat",
        "-c",
        "user.email=uat@example.com",
        "commit",
        "--quiet",
        "-m",
        "the state branch root",
    )
    run(
        "git",
        "-C",
        str(HOME / "gate"),
        "worktree",
        "add",
        "--quiet",
        "-b",
        "factory/state",
        str(HOME / "gate/state"),
    )


def main() -> int:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for folder in (HOME / "registry", HOME / "logs", HOME / "bin", HOME / "meter", HOME / "work"):
        folder.mkdir(parents=True)
    runtime()
    shims()
    state_worktree()
    Path("/tmp/cfuat-27/gh-state.json").write_text(
        json.dumps({"pulls": {}, "checks": {}, "issues": {}}, indent=2) + "\n", encoding="utf-8"
    )
    print(f"home {HOME}\nruntime {RUNTIME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
