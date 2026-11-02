"""Lay out the TC-3.8-02 to TC-3.8-05 UAT harness.

A scratch home `/tmp/cfuat-38/home`, served by the real `runner_app.py` from a scratch copy of `runtime/`
whose `config/` loads (the six User keys, the shipped `teyvat` Term Set, the five Profiles, the python
preset's `quality.toml`). A stand-in `claude` at the Factory path answers `--version` and `agents --json`
from the registry, so the 5 s tick keeps the registered sessions idle and opens no `claude-agents`
problem. The runner installs the `celestia` and `celestia-hook` shims into `home/bin` on start.

Adapted from `tests/uat/run/2026-11-01-18/setup.py` (TC-2.12's harness) and
`tests/uat/run/2026-11-02-05/setup.py` (TC-3.4's). Nothing here touches the User's GitHub, keychain,
product repo or tmux server.
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path("/tmp/cfuat-38")
HOME = ROOT / "home"
RUNTIME = ROOT / "runtime"
RUN_DIR = Path(__file__).resolve().parent
PROJECT = Path("/Users/admin/celestia-factory")

SETTINGS = {
    "budget_usd_per_day": "25",
    "user_priorities_path": '"docs/priorities.md"',
    "user_github_login": '"octocat"',
    "github_app_id": "123456",
    "github_installation_id": "7890",
    "board_project_number": "3",
}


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
    config(RUNTIME / "config")


def claude_stand_in() -> None:
    """A stand-in `claude` at the Factory path, as TC-2.12's harness uses."""
    binary = ROOT / "tools/claude/2.1.308/claude"
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_text(f'#!/bin/sh\nexec python3 "{RUN_DIR}/claude-stand-in.py" "$@"\n', encoding="utf-8")
    binary.chmod(0o755)


def main() -> int:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for folder in (HOME / "registry", HOME / "logs", HOME / "bin", HOME / "gate/state/.factory"):
        folder.mkdir(parents=True)
    runtime()
    claude_stand_in()
    print(f"home {HOME}\nruntime {RUNTIME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
