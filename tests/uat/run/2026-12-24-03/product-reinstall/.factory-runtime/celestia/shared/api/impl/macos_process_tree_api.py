import subprocess
from collections.abc import Callable

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# `ps` lists the process table in milliseconds; 5 s only guards against a hung call.
PS_TIMEOUT_SECONDS = 5

type Run = Callable[..., subprocess.CompletedProcess[str]]


class MacosProcessTreeApi:
    """Parent chains from one `ps` listing (04-egress-api/macos-host.md, the `ps` fallback)."""

    def __init__(self, run: Run = subprocess.run) -> None:
        self._run = run

    def ancestors(self, pid: int) -> list[int]:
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
        parents = {}
        for line in completed.stdout.splitlines():
            fields = line.split()
            if len(fields) == 2:
                parents[int(fields[0])] = int(fields[1])
        chain = []
        current = pid
        while current in parents and current not in chain:
            chain.append(current)
            current = parents[current]
        return chain
