import os
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.constants.timings import START_CHECK_TIMEOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

RUNNER_APP = Path("celestia", "apps", "runner_app.py")
CHECK_FLAG = "--check"
# The check builds the runner for a repo nobody owns, in a home that goes away with the check.
CHECK_REPO = "start-check/start-check"
ERROR_LIMIT = 300

type Run = Callable[..., subprocess.CompletedProcess[str]]


class RuntimeStartCheck:
    """Whether a runtime tree starts: its own runner program loads every module, builds and ends (AD-9).

    The program runs from the copy with a temporary home, so it opens no socket, reads no Factory record and
    calls nothing outside. A tree from before the check existed passes, so a return to it stays possible.
    """

    def __init__(self, uv: str, run: Run = subprocess.run) -> None:
        self._uv = uv
        self._run = run

    def __call__(self, tree: Path) -> None:
        program = tree / RUNNER_APP
        if program.is_file() and f'"{CHECK_FLAG}"' not in program.read_text(encoding="utf-8"):
            return
        with tempfile.TemporaryDirectory(prefix="celestia-check-") as folder:
            command = [self._uv, "run", "--no-project", str(program), CHECK_FLAG]
            try:
                completed = self._run(
                    [*command, "--home", str(Path(folder, "home")), "--repo", CHECK_REPO],
                    capture_output=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=START_CHECK_TIMEOUT.total_seconds(),
                    check=False,
                    # A `__pycache__` in the copy would change the digest of the deploy.
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                )
            except (subprocess.TimeoutExpired, OSError) as error:
                raise _refused(str(error)) from None
        if completed.returncode != 0:
            raise _refused(completed.stderr)


def _refused(output: str) -> FactoryError:
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    reason = lines[-1][-ERROR_LIMIT:] if lines else "it ended with no message"
    return FactoryError(ErrorCode.UNKNOWN, f"the new Factory runtime does not start: {reason}")
