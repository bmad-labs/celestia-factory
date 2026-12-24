import logging
import os
import subprocess
from collections.abc import Callable, Mapping

from celestia.shared.domain.constants.timings import LOGIN_ENV_TIMEOUT

# Profile scripts of an interactive shell may print text first; the env starts after this mark.
SENTINEL = "\0celestia-env\0"
COMMAND = r"printf '\0celestia-env\0'; env -0"
DEFAULT_SHELL = "/bin/zsh"

type Run = Callable[..., subprocess.CompletedProcess[str]]

logger = logging.getLogger(__name__)


class LoginShellEnvApi:
    """`$SHELL -lic env` (04-egress-api/macos-host.md, Login environment), captured once per runner.

    A shell that fails gives the runner's own env, also kept for the runner's life: a retry would cost
    every launch and every tmux call up to 10 s.
    """

    def __init__(self, own: Mapping[str, str] = os.environ, run: Run = subprocess.run) -> None:
        self._own = own
        self._run = run
        self._captured: dict[str, str] | None = None

    def environment(self) -> dict[str, str]:
        if self._captured is None:
            self._captured = self._capture() or dict(self._own)
        return dict(self._captured)

    def _capture(self) -> dict[str, str] | None:
        shell = self._own.get("SHELL") or DEFAULT_SHELL
        try:
            completed = self._run(
                [shell, "-lic", COMMAND],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=LOGIN_ENV_TIMEOUT.total_seconds(),
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            logger.warning("the login shell %s gave no env, Agents get the runner's: %s", shell, error)
            return None
        if completed.returncode != 0 or SENTINEL not in completed.stdout:
            logger.warning(
                "the login shell %s gave no env (exit %s), Agents get the runner's",
                shell,
                completed.returncode,
            )
            return None
        entries = completed.stdout.split(SENTINEL, 1)[1].split("\0")
        return dict(entry.split("=", 1) for entry in entries if "=" in entry)
