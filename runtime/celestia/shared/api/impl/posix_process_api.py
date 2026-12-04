import os
import signal
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime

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
        """The direct children of `pid`, oldest first by start time; a start time that does not parse keeps pid order."""
        try:
            completed = self._run(
                ["ps", "-A", "-o", "pid=,ppid=,lstart="],
                capture_output=True,
                encoding="utf-8",
                timeout=PS_TIMEOUT_SECONDS,
                check=True,
            )
        except (subprocess.SubprocessError, OSError) as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"ps could not list processes: {error}") from None
        children: list[tuple[datetime, int, int]] = []
        for line in completed.stdout.splitlines():
            fields = line.split(None, 2)
            if len(fields) != 3 or not fields[0].isdigit() or int(fields[1]) != pid:
                continue
            started = _started_at(fields[2])
            children.append((started or datetime.max.replace(tzinfo=UTC), int(fields[0]), len(children)))
        return [child for _, child, _ in sorted(children, key=lambda row: (row[0], row[2]))]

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


def _started_at(text: str) -> datetime | None:
    """The start time `ps -o lstart=` prints, in the Mac's own zone; None when the text does not parse."""
    try:
        return datetime.strptime(" ".join(text.split()), "%a %b %d %H:%M:%S %Y").astimezone()
    except ValueError:
        return None
