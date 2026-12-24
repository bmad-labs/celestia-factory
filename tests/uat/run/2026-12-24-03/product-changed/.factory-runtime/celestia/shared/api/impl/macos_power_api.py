import subprocess
from collections.abc import Callable

from celestia.shared.domain.constants.timings import CAFFEINATE_STOP_TIMEOUT, PMSET_TIMEOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

type Run = Callable[..., subprocess.CompletedProcess[str]]
type Spawn = Callable[..., subprocess.Popen[str]]


class MacosPowerApi:
    """`caffeinate` and `pmset` (04-egress-api/macos-host.md, "Power and processes")."""

    def __init__(self, run: Run = subprocess.run, spawn: Spawn = subprocess.Popen) -> None:
        self._run = run
        self._spawn = spawn
        self._holder: subprocess.Popen[str] | None = None

    def hold_awake(self, pid: int) -> None:
        """Keep one `caffeinate` child; its `-w` makes it end with the runner, so a stop releases it."""
        if self._holder is not None and self._holder.poll() is None:
            return
        try:
            self._holder = self._spawn(
                ["caffeinate", "-i", "-m", "-s", "-w", str(pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as error:
            self._holder = None
            raise FactoryError(ErrorCode.UNKNOWN, f"caffeinate did not run: {error}") from None

    def release_awake(self) -> None:
        """Stop the holder and reap it, so a paused Factory leaves no child behind."""
        holder, self._holder = self._holder, None
        if holder is None or holder.poll() is not None:
            return
        try:
            holder.terminate()
            holder.wait(timeout=CAFFEINATE_STOP_TIMEOUT.total_seconds())
        except OSError, subprocess.TimeoutExpired:
            # It ended between the poll and the signal, or refuses to end: there is nothing more to do.
            pass

    def on_battery(self) -> bool:
        """The power source `pmset` names first, which is the one the Mac draws from now."""
        try:
            completed = self._run(
                ["pmset", "-g", "batt"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=PMSET_TIMEOUT.total_seconds(),
                check=False,
            )
        except (subprocess.SubprocessError, OSError) as error:
            raise FactoryError(ErrorCode.UNKNOWN, f"pmset -g batt did not run: {error}") from None
        lines = completed.stdout.strip().splitlines()
        source = lines[0] if lines else ""
        if "Battery Power" in source:
            return True
        if "AC Power" in source:
            return False
        raise FactoryError(ErrorCode.UNKNOWN, f"pmset -g batt named no power source: {source!r}")
