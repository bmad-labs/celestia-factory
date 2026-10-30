import subprocess
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.constants.timings import CLAUDE_VERSION_TIMEOUT

type Run = Callable[..., subprocess.CompletedProcess[str]]


class ClaudeCliProcessApi:
    """The Factory-owned `claude`, one install folder per version under `tools`; never the User's `claude`."""

    def __init__(self, tools: Path, run: Run = subprocess.run) -> None:
        self._tools = tools
        self._run = run

    def binary(self, pin: str) -> str:
        return str(self._tools / pin / "claude")

    def version(self, pin: str) -> str | None:
        """The first word of `claude --version`, which prints `2.1.308 (Claude Code)`."""
        try:
            completed = self._run(
                [self.binary(pin), "--version"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=CLAUDE_VERSION_TIMEOUT.total_seconds(),
                check=False,
            )
        except OSError, subprocess.TimeoutExpired:
            return None
        words = completed.stdout.split()
        return words[0] if completed.returncode == 0 and words else None
