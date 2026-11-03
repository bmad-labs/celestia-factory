import os
import signal
import subprocess
from collections.abc import Callable

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# `ps` lists the process table in milliseconds; 5 s only guards against a hung call.
PS_TIMEOUT_SECONDS = 5
KILOBYTES_PER_MEGABYTE = 1024

type Run = Callable[..., subprocess.CompletedProcess[str]]


class PosixProcessApi:
    """Signals through `os.kill` and children from one `ps` listing (04-egress-api/macos-host.md)."""

    def __init__(self, run: Run = subprocess.run) -> None:
        self._run = run

    def terminate(self, pid: int) -> None:
        self._signal(pid, signal.SIGTERM)

    def kill(self, pid: int) -> None:
        self._signal(pid, signal.SIGKILL)

    def children(self, pid: int) -> list[int]:
        try:
            completed = self._run(
                ["ps", "-A", "-o", "pid=,ppid="],
                capture_output=True,
                encoding="utf-8",
                timeout=PS_TIMEOUT_SECONDS,
                check=True,
            )
        except (subprocess.SubprocessError, OSError) as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"ps could not list processes: {error}") from None
        children = []
        for line in completed.stdout.splitlines():
            fields = line.split()
            if len(fields) == 2 and int(fields[1]) == pid:
                children.append(int(fields[0]))
        return children

    def rss_mb(self, pid: int) -> int | None:
        """`ps -o rss=` answers kilobytes; a gone pid or a failed `ps` answers nothing, and the check is skipped."""
        try:
            completed = self._run(
                ["ps", "-o", "rss=", "-p", str(pid)],
                capture_output=True,
                encoding="utf-8",
                timeout=PS_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.SubprocessError, OSError:
            return None
        kilobytes = completed.stdout.strip()
        if completed.returncode != 0 or not kilobytes.isdigit():
            return None
        return int(kilobytes) // KILOBYTES_PER_MEGABYTE

    def command_of(self, pid: int) -> str | None:
        """`ps -o command=` answers the argv line; a gone pid or a failed `ps` answers nothing."""
        try:
            completed = self._run(
                ["ps", "-o", "command=", "-p", str(pid)],
                capture_output=True,
                encoding="utf-8",
                timeout=PS_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.SubprocessError, OSError:
            return None
        command = completed.stdout.strip()
        return command if completed.returncode == 0 and command else None

    def _signal(self, pid: int, signal_number: int) -> None:
        """A process that already exited needs no signal; any other failure is a real error."""
        try:
            os.kill(pid, signal_number)
        except ProcessLookupError:
            return
        except OSError as error:
            raise FactoryError(
                ErrorCode.UNKNOWN, f"the signal {signal_number} did not reach pid {pid}: {error}"
            ) from None
