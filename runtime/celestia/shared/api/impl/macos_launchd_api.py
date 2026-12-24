import os
import plistlib
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.apis.launchd_api import LaunchdJob
from celestia.shared.domain.constants.timings import RUNTIME_START_LIMIT
from celestia.shared.files.repositories.file_runtime_repository import (
    GOOD_FILE,
    RETURNED_FILE,
    STARTS_FILE,
)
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
# `launchctl print` exits 113 when the label is not loaded; every other failure is "unknown".
LAUNCHCTL_NOT_FOUND = 113

# The first words of the job, before the runner's own command `uv run --no-project <program> …`. The script
# stands in the job itself, so no file of a broken runtime can break the way back (AD-1). It counts the
# starts of the tree the program sits in. After the limit it runs the last tree that completed a loop, and
# names the tree it gave up on. A program outside `<home>/runtime/<sha>/` runs as it is, and so does a tree
# from before this launcher: it never clears the count, so three normal starts would look like a fault.
LAUNCHER_SCRIPT = f"""\
program=$4
tree=${{program%/celestia/apps/runner_app.py}}
sha=${{tree##*/}}
trees=${{tree%/*}}
registry=${{trees%/*}}/registry
clears_count() {{ [ ! -f "$program" ] || grep -q '"--check"' "$program"; }}
if [ "${{trees##*/}}" = runtime ] && [ -d "$registry" ] && clears_count; then
  good=$(cat "$registry/{GOOD_FILE}" 2>/dev/null)
  counted= count=0
  [ -f "$registry/{STARTS_FILE}" ] && read -r counted count < "$registry/{STARTS_FILE}"
  [ "$counted" = "$sha" ] || count=0
  case $count in ''|*[!0-9]*) count=0;; esac
  if [ "$count" -ge {RUNTIME_START_LIMIT} ] && [ -n "$good" ] && [ "$good" != "$sha" ] && [ -d "$trees/$good" ]; then
    printf '%s\\n' "$sha" > "$registry/{RETURNED_FILE}"
    uv=$1
    shift 4
    set -- "$uv" run --no-project "$trees/$good/celestia/apps/runner_app.py" "$@"
  else
    printf '%s %s\\n' "$sha" "$((count + 1))" > "$registry/{STARTS_FILE}"
  fi
fi
exec "$@"
"""
LAUNCHER = ("/bin/sh", "-c", LAUNCHER_SCRIPT, "celestia-runner")
RUNNER_PROGRAM = "/celestia/apps/runner_app.py"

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
        reload_file: Path | None = None,
        stop_file: Path | None = None,
    ) -> None:
        self._launch_agents = launch_agents
        self._run = run
        self._uid = os.getuid() if uid is None else uid
        self._monotonic = monotonic
        self._sleep = sleep
        self._spawn = spawn
        self._reload_file = reload_file
        self._stop_file = stop_file

    def write_plist(self, job: LaunchdJob) -> Path:
        plist = self._launch_agents / f"{job.label}.plist"
        document = {
            "Label": job.label,
            "ProgramArguments": [*LAUNCHER, *job.program_arguments],
            "KeepAlive": True,
            "RunAtLoad": True,
            "StandardOutPath": str(job.standard_out),
            "StandardErrorPath": str(job.standard_error),
            "EnvironmentVariables": {"PATH": job.path, **dict(job.environment)},
        }
        self._launch_agents.mkdir(parents=True, exist_ok=True)
        # The reload child falls back to the loaded job when the new one cannot bootstrap.
        if plist.exists():
            shutil.copy2(plist, _previous(plist))
        elif not self._loaded(job.label):
            _previous(plist).unlink(missing_ok=True)
        temporary = plist.with_name(plist.name + ".tmp")
        temporary.write_bytes(plistlib.dumps(document))
        os.replace(temporary, plist)
        return plist

    def _loaded(self, label: str) -> bool:
        """True while launchd knows the label; a `launchctl` that cannot answer keeps the fallback.

        Only exit 113 ("Could not find service") is "not loaded". Any other failure, such as a missing
        `gui/<uid>` domain over SSH, is "unknown" and keeps `CF601`, because a wedged Factory must never
        report itself stopped.
        """
        try:
            completed = self._launchctl("print", f"gui/{self._uid}/{label}")
        except FactoryError:
            return True
        if completed.returncode == 0:
            return True
        return completed.returncode != LAUNCHCTL_NOT_FOUND

    def is_loaded(self, label: str) -> bool:
        return self._loaded(label)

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
        """Start one detached child that stops this runner, waits, then bootouts and bootstraps.

        A failed `bootstrap` is retried five times; when it still fails the child bootstraps the plist
        that was loaded before the reload and leaves a marker the next loop turns into a health problem,
        so the Factory stays up on the tree it ran.
        """
        domain = f"gui/{self._uid}"
        marker = str(self._reload_file) if self._reload_file is not None else ""
        stop = str(self._stop_file) if self._stop_file is not None else ""
        script = (
            'stopping() { [ -n "$1" ] && [ -f "$1" ] && grep -q \'"stopping": true\' "$1" '
            '&& grep -q \'"mode": "stop"\' "$1"; }; '
            'stopping "$8" && exit 0; '
            'kill -TERM "$1" 2>/dev/null; '
            'i=0; while kill -0 "$1" 2>/dev/null && [ "$i" -lt 300 ]; do sleep '
            f"{RELOAD_POLL_SECONDS}"
            '; i=$((i+1)); done; kill -0 "$1" 2>/dev/null && kill -KILL "$1" 2>/dev/null; '
            'launchctl bootout "$2" >/dev/null 2>&1; '
            'i=0; while launchctl print "$2" >/dev/null 2>&1 && [ "$i" -lt 50 ]; '
            "do sleep 0.1; i=$((i+1)); done; "
            'stopping "$8" && exit 0; '
            'i=0; while ! launchctl bootstrap "$3" "$4"; do '
            'i=$((i+1)); [ "$i" -ge 5 ] && break; sleep 0.5; done; '
            'if [ "$i" -ge 5 ]; then '
            'if [ -n "$7" ]; then printf "%s\\n" "$6" > "$7"; fi; '
            'if [ -f "$5" ]; then launchctl bootstrap "$3" "$5"; cp "$5" "$4" 2>/dev/null; fi; '
            'else if [ -n "$7" ]; then rm -f "$7"; fi; fi'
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
                    str(_previous(plist)),
                    _plist_sha(plist),
                    marker,
                    stop,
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


def _previous(plist: Path) -> Path:
    """The plist the job loaded before this reload; the child falls back to it."""
    return plist.with_name(plist.name + ".previous")


def _plist_sha(plist: Path) -> str:
    """The runtime SHA the plist's program names, or "" when the document is not the runner's."""
    try:
        arguments = plistlib.loads(plist.read_bytes()).get("ProgramArguments", [])
        program = Path(next(argument for argument in arguments if argument.endswith(RUNNER_PROGRAM)))
    except OSError, ValueError, StopIteration, AttributeError, TypeError:
        return ""
    return program.parents[2].name if len(program.parents) > 2 else ""
