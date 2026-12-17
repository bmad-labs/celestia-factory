import subprocess
from collections.abc import Callable

from celestia.shared.domain.constants.timings import CLIPBOARD_READ_TIMEOUT

type Run = Callable[..., subprocess.CompletedProcess[str]]


class MacosClipboardApi:
    """The macOS pasteboard through `pbpaste` (04-egress-api/macos-host.md, "Clipboard")."""

    def __init__(self, run: Run = subprocess.run) -> None:
        self._run = run

    def read(self) -> str | None:
        """The clipboard text unchanged, or None when it is empty or unreadable; never logs the value."""
        try:
            completed = self._run(
                ["pbpaste"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=CLIPBOARD_READ_TIMEOUT.total_seconds(),
                check=False,
            )
        except subprocess.SubprocessError, OSError:
            return None
        if completed.returncode != 0:
            return None
        return completed.stdout or None
