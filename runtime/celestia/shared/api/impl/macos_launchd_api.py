import os
import plistlib
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.apis.launchd_api import LaunchdJob
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# launchctl answers in well under a second; 30 s only guards against a hung call.
LAUNCHCTL_TIMEOUT_SECONDS = 30
# `bootout` returns before the job is gone, and a `bootstrap` then fails with "Bootstrap failed: 5".
# Stopping a runner takes well under a second; 5 s bounds the wait.
UNLOAD_WAIT_SECONDS = 5
UNLOAD_POLL_SECONDS = 0.1
# The child checks the runner's pid often enough that the next request sees the new tree at once.
RELOAD_POLL_SECONDS = 0.2

type Run = Callable[..., subprocess.CompletedProcess[str]]
type Spawn = Callable[..., subprocess.Popen]


class MacosLaunchdApi:
    """The runner's launchd agent in the User's GUI domain (04-egress-api/macos-host.md)."""

    def __init__(
        self,
        launch_agents: Path,
        run: Run = subprocess.run,
        uid: int | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        spawn: Spawn = subprocess.Popen,
    ) -> None:
        self._launch_agents = launch_agents
        self._run = run
        self._uid = os.getuid() if uid is None else uid
        self._monotonic = monotonic
        self._sleep = sleep
        self._spawn = spawn

    def write_plist(self, job: LaunchdJob) -> Path:
        plist = self._launch_agents / f"{job.label}.plist"
        document = {
            "Label": job.label,
            "ProgramArguments": list(job.program_arguments),
            "KeepAlive": True,
            "RunAtLoad": True,
            "StandardOutPath": str(job.standard_out),
            "StandardErrorPath": str(job.standard_error),
            "EnvironmentVariables": {"PATH": job.path, **dict(job.environment)},
        }
        self._launch_agents.mkdir(parents=True, exist_ok=True)
        plist.write_bytes(plistlib.dumps(document))
        return plist

    def restart(self, label: str, plist: Path) -> None:
        domain = f"gui/{self._uid}"
        # Fails when the job is not loaded, which is the normal first start.
        self._launchctl("bootout", f"{domain}/{label}")
        self._wait_until_unloaded(f"{domain}/{label}")
        completed = self._launchctl("bootstrap", domain, str(plist))
        if completed.returncode != 0:
            raise FactoryError(
                ErrorCode.RUNNER_UNAVAILABLE,
                f"launchd did not start the Factory runner: {completed.stderr.strip()}",
            )

    def reload_after_exit(self, label: str, plist: Path) -> None:
        """Start one detached child that asks this runner to stop, waits, then bootouts and bootstraps."""
        domain = f"gui/{self._uid}"
        script = (
            'kill -TERM "$1" 2>/dev/null; '
            'while kill -0 "$1" 2>/dev/null; do sleep '
            f"{RELOAD_POLL_SECONDS}"
            '; done; launchctl bootout "$2" >/dev/null 2>&1; '
            'i=0; while launchctl print "$2" >/dev/null 2>&1 && [ "$i" -lt 50 ]; '
            "do sleep 0.1; i=$((i+1)); done; "
            'i=0; while ! launchctl bootstrap "$3" "$4" && [ "$i" -lt 5 ]; '
            "do sleep 0.5; i=$((i+1)); done"
        )
        try:
            self._spawn(
                [
                    "/bin/sh",
                    "-c",
                    script,
                    "celestia-reload",
                    str(os.getpid()),
                    f"{domain}/{label}",
                    domain,
                    str(plist),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
        except OSError as error:
            raise FactoryError(
                ErrorCode.RUNNER_UNAVAILABLE, f"the Factory runner will not reload: {error}"
            ) from None

    def _wait_until_unloaded(self, service: str) -> None:
        deadline = self._monotonic() + UNLOAD_WAIT_SECONDS
        while self._launchctl("print", service).returncode == 0:
            if self._monotonic() >= deadline:
                raise FactoryError(
                    ErrorCode.RUNNER_UNAVAILABLE,
                    f"launchd did not unload the old Factory runner within {UNLOAD_WAIT_SECONDS} s",
                )
            self._sleep(UNLOAD_POLL_SECONDS)

    def bootout(self, label: str) -> None:
        """Unload the job and wait until launchd forgets it, so `KeepAlive` cannot start it again."""
        service = f"gui/{self._uid}/{label}"
        completed = self._launchctl("bootout", service)
        if completed.returncode != 0:
            raise FactoryError(
                ErrorCode.RUNNER_UNAVAILABLE,
                f"launchd did not unload the Factory runner: {completed.stderr.strip()}",
            )
        self._wait_until_unloaded(service)

    def _launchctl(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        try:
            return self._run(
                ["launchctl", *arguments],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=LAUNCHCTL_TIMEOUT_SECONDS,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError) as error:
            raise FactoryError(
                ErrorCode.RUNNER_UNAVAILABLE, f"launchctl {arguments[0]} did not run: {error}"
            ) from None
