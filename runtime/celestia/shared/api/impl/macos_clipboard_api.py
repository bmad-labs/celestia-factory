import subprocess
from collections.abc import Callable

from celestia.shared.domain.constants.timings import CLIPBOARD_READ_TIMEOUT

type Run = Callable[..., subprocess.CompletedProcess[bytes]]


class MacosClipboardApi:
    """The macOS pasteboard through `pbpaste` (04-egress-api/macos-host.md, "Clipboard")."""

    def __init__(self, run: Run = subprocess.run) -> None:
        self._run = run

    def read(self) -> str | None:
        """The clipboard text unchanged, `""` when empty, or None when unreadable; never logs the value."""
        try:
            completed = self._run(
                ["pbpaste"],
                capture_output=True,
                timeout=CLIPBOARD_READ_TIMEOUT.total_seconds(),
                check=False,
            )
        except subprocess.SubprocessError, OSError:
            return None
        if completed.returncode != 0:
            return None
        try:
            return completed.stdout.decode("utf-8")
        except UnicodeDecodeError:
            return None
