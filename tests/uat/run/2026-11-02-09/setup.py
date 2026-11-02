"""Lay out the Story 3.5 UAT: a scratch home, a scratch runtime with a fixed token, a local bare origin
with `staging` and a `factory/state` gate clone, a work clone whose `po` worktree is on `plan/epic-3`,
and a GitHub stand-in on PATH.

Adapted from tests/uat/run/2026-11-02-05/setup.py (TC-3.4-03's harness) and
tests/uat/run/2026-11-01-15/setup.py (TC-2.11's). Nothing here touches the User's GitHub, keychain,
product repo or tmux server.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path("/tmp/cfuat-35")
HOME = ROOT / "home"
RUNTIME = ROOT / "runtime"
BIN = ROOT / "bin"
ORIGIN = ROOT / "origin.git"
RUN_DIR = Path(__file__).resolve().parent
PROJECT = Path(os.environ.get("PROJECT_ROOT", "/Users/admin/celestia-factory"))

PLAN = """version: 1
work_units:
  - id: epic-3
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
stories: []
"""

EPICS = """# Epics

## Epic 1: Accounts
- 1-1: Login form
"""

TOKEN_STAND_IN = '''"""UAT stand-in: the Factory App installation token, with no keychain and no network (Story 3.5)."""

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
    "always_review": '["src/auth/**"]',
    "github_app_id": "123456",
    "github_installation_id": "7890",
    "board_project_number": "3",
}


def run(*arguments, cwd=None):
    return subprocess.run(arguments, cwd=cwd, check=True, capture_output=True, text=True)


def config(directory: Path) -> None:
    """A config folder the runner loads: the shipped defaults, the User keys, the python checks."""
    shutil.copytree(
        PROJECT / "runtime/config",
        directory,
        ignore=shutil.ignore_patterns("__pycache__", "test_*"),
        dirs_exist_ok=True,
    )
    path = directory / "factory.toml"
    text = path.read_text(encoding="utf-8")
    for key, value in SETTINGS.items():
        text = re.sub(rf"^{re.escape(key)} = .*$", f"{key} = {value}", text, count=1, flags=re.MULTILINE)
    path.write_text(text, encoding="utf-8")
    shutil.copy(PROJECT / "installer/presets/python/quality.toml", directory / "quality.toml")


def runtime() -> None:
    """The runtime the runner and the CLI run from, with `factory.toml` read from `$FACTORY_HOME/config`.

    The cases edit `$FACTORY_HOME/config/factory.toml`; the runner reads `RUNTIME/config`, so that folder
    is one symlink per entry to the home's config, and an edit lands on the file the runner reads.
    """
    shutil.copytree(
        PROJECT / "runtime", RUNTIME, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True
    )
    (RUNTIME / "celestia/shared/api/impl/app_token_on_first_use.py").write_text(
        TOKEN_STAND_IN, encoding="utf-8"
    )
    config(HOME / "config")
    shutil.rmtree(RUNTIME / "config")
    (RUNTIME / "config").mkdir()
    for entry in (HOME / "config").iterdir():
        (RUNTIME / "config" / entry.name).symlink_to(entry)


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
    # The wake ladder asks `claude agents --json` for the Agent's session; a stand-in answers from the
    # registry, so a wake can land on the bell rung with no Claude Code and no tmux.
    tools = ROOT / "tools/claude/2.1.308"
    tools.mkdir(parents=True, exist_ok=True)
    claude = tools / "claude"
    claude.write_text(f'#!/bin/sh\nexec python3 "{RUN_DIR}/claude-stand-in.py" "$@"\n', encoding="utf-8")
    claude.chmod(0o755)


def commit(path: Path, message: str, allow_empty: bool = False) -> None:
    run(
        "git",
        "-C",
        str(path),
        "-c",
        "user.name=uat",
        "-c",
        "user.email=uat@example.com",
        "commit",
        "--quiet",
        *(["--allow-empty"] if allow_empty else []),
        "-m",
        message,
    )


def origin() -> None:
    """The bare origin: `staging` holds the initiative folder the plan PR branches from."""
    run("git", "init", "--quiet", "--bare", "--initial-branch=staging", str(ORIGIN))
    seed = ROOT / "seed"
    run("git", "init", "--quiet", "--initial-branch=staging", str(seed))
    (seed / "README.md").write_text("the product\n", encoding="utf-8")
    (seed / ".ai-aftifacts/planning-artifacts").mkdir(parents=True)
    (seed / ".ai-aftifacts/planning-artifacts/epics.md").write_text(EPICS, encoding="utf-8")
    run("git", "-C", str(seed), "add", "--all")
    commit(seed, "the first commit")
    run("git", "-C", str(seed), "push", "--quiet", str(ORIGIN), "staging")


def gate() -> None:
    """The gate clone and its `state/` worktree on `factory/state`, as `PrepareStateUseCase` lays them out."""
    run("git", "clone", "--quiet", str(ORIGIN), str(HOME / "gate"))
    gate_clone = HOME / "gate"
    run("git", "-C", str(gate_clone), "worktree", "add", "--quiet", "--detach", "state", "origin/staging")
    state = gate_clone / "state"
    run("git", "-C", str(state), "checkout", "--quiet", "--orphan", "factory/state")
    run("git", "-C", str(state), "rm", "--quiet", "-r", "--force", ".")
    commit(state, "factory state", allow_empty=True)
    (state / ".factory").mkdir(parents=True, exist_ok=True)


def work() -> None:
    """The work clone, its `po` worktree on `plan/epic-3`, and the plan the PO wrote."""
    work_clone = HOME / "work"
    run("git", "clone", "--quiet", "--no-checkout", str(ORIGIN), str(work_clone))
    po = work_clone / "po"
    run(
        "git",
        "-C",
        str(work_clone),
        "worktree",
        "add",
        "--quiet",
        "-b",
        "plan/epic-3",
        "po",
        "origin/staging",
    )
    plan = po / ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text(PLAN, encoding="utf-8")
    epics = po / ".ai-aftifacts/planning-artifacts/epics.md"
    epics.write_text(EPICS + "\n## Epic 3: The plan, the PR and the approval\n- 3-1: Read-back\n", "utf-8")
    run("git", "-C", str(po), "add", "--all")
    commit(po, "plan/epic-3: the Epic 3 plan")
    run("git", "-C", str(po), "push", "--quiet", "origin", "plan/epic-3")
    head = run("git", "-C", str(po), "rev-parse", "HEAD").stdout.strip()
    state = json.loads((ROOT / "gh-state.json").read_text(encoding="utf-8"))
    state["head_sha"] = head
    (ROOT / "gh-state.json").write_text(json.dumps(state, indent=2), "utf-8")
    print(f"plan head {head}")


def main() -> int:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for folder in (HOME / "registry", HOME / "logs", HOME / "bin", HOME / "meter"):
        folder.mkdir(parents=True)
    runtime()
    shims()
    origin()
    (ROOT / "gh-state.json").write_text(
        json.dumps({"next_pr": 42, "next_issue": 60, "next_comment": 3001}), "utf-8"
    )
    gate()
    work()
    print(f"home {HOME}\nruntime {RUNTIME}\norigin {ORIGIN}\nwork {HOME / 'work'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
