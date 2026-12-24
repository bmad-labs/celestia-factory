import sys
from pathlib import Path

# One launch runs this app under the runner's own Python, so every session runs the deployed interpreter
# and the deployed code of that SHA (AD-1, AD-22).
FACTORY_EXEC = ("celestia", "apps", "factory_exec.py")


def factory_exec(runtime_root: Path) -> list[str]:
    """The argv prefix of a launch: the interpreter and the deployed `factory-exec` (AD-1)."""
    return [sys.executable, str(runtime_root.joinpath(*FACTORY_EXEC))]
