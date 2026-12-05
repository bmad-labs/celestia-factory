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

    def pid_alive(self, pid: int) -> bool | None:
        """`ps -p` lists the pid while it runs; a non-zero code is gone, any other answer is a fault."""
        try:
            completed = self._run(
                ["ps", "-o", "pid=", "-p", str(pid)],
                capture_output=True,
                encoding="utf-8",
                timeout=PS_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.SubprocessError, OSError:
            return None
        if completed.returncode != 0:
            return False
        text = completed.stdout.strip()
        return True if text.isdigit() else None

    def children(self, pid: int) -> list[int]:
        """The direct children of `pid`, oldest first by elapsed time; an unparseable time keeps pid order."""
        try:
            completed = self._run(
                ["ps", "-A", "-o", "pid=,ppid=,etime="],
                capture_output=True,
                encoding="utf-8",
                timeout=PS_TIMEOUT_SECONDS,
                check=True,
            )
        except (subprocess.SubprocessError, OSError) as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"ps could not list processes: {error}") from None
        children: list[tuple[int, int, int]] = []
        for line in completed.stdout.splitlines():
            fields = line.split()
            if len(fields) != 3 or not fields[0].isdigit() or int(fields[1]) != pid:
                continue
            elapsed = _elapsed_seconds(fields[2])
            children.append((elapsed if elapsed is not None else -1, int(fields[0]), len(children)))
        return [child for _, child, _ in sorted(children, key=lambda row: (-row[0], row[2]))]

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

    def age_seconds(self, pid: int) -> int | None:
        """`ps -o etime=` answers the elapsed time; a gone pid or an unparseable answer returns nothing."""
        try:
            completed = self._run(
                ["ps", "-o", "etime=", "-p", str(pid)],
                capture_output=True,
                encoding="utf-8",
                timeout=PS_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.SubprocessError, OSError:
            return None
        if completed.returncode != 0:
            return None
        return _elapsed_seconds(completed.stdout.strip())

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


def _elapsed_seconds(text: str) -> int | None:
    """The seconds `ps -o etime=` prints (`[[dd-]hh:]mm:ss`), locale-free; None when it does not parse."""
    days, _, clock = text.partition("-")
    if not days.isdigit():
        days, clock = "0", text
    parts = clock.split(":")
    if not parts or any(not part.isdigit() for part in parts):
        return None
    numbers = [int(part) for part in parts]
    if len(numbers) > 3:
        return None
    seconds = 0
    for number in numbers:
        seconds = seconds * 60 + number
    return int(days) * 86400 + seconds
