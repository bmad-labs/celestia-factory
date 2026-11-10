import contextlib
import os
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import TextIO

from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.launchd_api import LaunchdApi, LaunchdJob
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.shared.domain.constants.timings import (
    RUNNER_START_WAIT,
    STOP_POLL_ANSWER_TIMEOUT,
    STOP_POLL_SECONDS,
    STOP_PROGRESS_SECONDS,
    STOP_WAIT,
)
from celestia.shared.domain.types.factory_home import MAX_SOCKET_PATH_BYTES, FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

START_POLL_SECONDS = 0.1
# launchd starts the runner with a bare PATH; git and the system tools live here.
SYSTEM_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
# A python.org build ships no CA bundle, so `urllib` to GitHub fails TLS verification under launchd.
# macOS keeps its roots here; launchd gives the job no shell environment, so the plist must set it.
SYSTEM_CERT_FILE = "/etc/ssl/cert.pem"


def product_repo(git: GitApi, cwd: Path) -> GitHubRepo:
    """The GitHub repo of the checkout the CLI runs in, from its `origin` remote."""
    url = git.remote_url(cwd)
    try:
        return GitHubRepo.from_remote_url(url or "")
    except ValueError:
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            "Run celestia inside the product repo: its origin remote must be a github.com repo",
        ) from None


def factory_home(environment: Mapping[str, str], repo: Callable[[], GitHubRepo]) -> FactoryHome:
    """`FACTORY_HOME` inside an Agent session; else `~/.celestia/<repo>/` of the current checkout."""
    if environment.get("FACTORY_HOME"):
        home = FactoryHome(Path(environment["FACTORY_HOME"]))
    else:
        home = FactoryHome(Path.home() / ".celestia" / repo().slug)
    if not home.socket_path_fits:
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            f"The runner socket path {home.socket} is longer than {MAX_SOCKET_PATH_BYTES} bytes; "
            "use a shorter FACTORY_HOME or repo name",
        )
    return home


def runner_job(repo: GitHubRepo, home: FactoryHome, runtime: Path, uv: str) -> LaunchdJob:
    root = home.root.absolute()
    return LaunchdJob(
        label=runner_label(repo),
        program_arguments=(
            uv,
            "run",
            "--no-project",
            str(runtime.absolute() / "celestia" / "apps" / "runner_app.py"),
            "--home",
            str(root),
            "--repo",
            str(repo),
        ),
        standard_out=root / "logs" / "runner.out.log",
        standard_error=root / "logs" / "runner.err.log",
        path=f"{Path(uv).parent}:{SYSTEM_PATH}",
        environment=(("SSL_CERT_FILE", SYSTEM_CERT_FILE),),
    )


def runner_label(repo: GitHubRepo) -> str:
    """The launchd label of the runner of this repo; `celestia stop` boots it out by name."""
    return f"dev.celestia.{repo.slug}.runner"


def call_runner(runner: RunnerApi, method: str, params: dict) -> Response:
    try:
        return Response.from_dict(runner.call(method, params))
    except FactoryError as error:
        return Response.failure(error.error_code, error.message)


def blueprint_relative_path(git: GitApi, cwd: Path, blueprint: Path) -> str | None:
    """The Blueprint path below the repo root, or None when it sits outside the repo the Agents read."""
    root = git.toplevel(cwd)
    if root is None:
        return None
    try:
        return blueprint.resolve().relative_to(root).as_posix()
    except ValueError:
        return None


def start(
    blueprint_path: str,
    blueprint_relative_path: str | None,
    runner: RunnerApi,
    launchd: LaunchdApi,
    job: Callable[[], LaunchdJob],
    deployed_sha: Callable[[], str | None] = lambda: None,
    wait: timedelta = RUNNER_START_WAIT,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> Response:
    """`celestia start`: load the launchd job when the runner does not answer, or runs another deploy.

    A runner keeps its own code until launchd reloads it, so a deploy `main` made after this runner
    started leaves every later launch on the old tree; `control.status` names the tree it runs and
    `deployed_sha` the one `registry/runtime.json` holds. `job` is built only when a reload is needed, so
    a current runner needs neither `uv` nor the repo's origin.
    """
    try:
        if not runner.is_running() or not _runs_deployed(runner, deployed_sha()):
            launchd_job = job()
            # launchd does not create the folder of its log files.
            launchd_job.standard_error.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            launchd.restart(launchd_job.label, launchd.write_plist(launchd_job))
            _wait_until_running(runner, launchd_job, wait, monotonic, sleep)
    except FactoryError as error:
        return Response.failure(error.error_code, error.message)
    params = {"blueprint_path": blueprint_path}
    if blueprint_relative_path is not None:
        params["blueprint_relative_path"] = blueprint_relative_path
    return call_runner(runner, "control.start", params)


def _runs_deployed(runner: RunnerApi, deployed: str | None) -> bool:
    """False when the runner answers another runtime SHA, so launchd must reload it.

    No deploy means nothing to compare: `control.start` deploys one itself. A status the runner cannot
    answer is a reload too, since an unreadable runner is not the one this start needs.
    """
    if deployed is None:
        return True
    response = call_runner(runner, "control.status", {})
    return response.status is Status.OK and (response.data or {}).get("runtime_sha") == deployed


def plain_summary(response: Response) -> str:
    if response.data and isinstance(response.data.get("summary"), str):
        return response.data["summary"]
    return response.message


@dataclass(frozen=True)
class StopWatch:
    """How `celestia stop` spends its wait: the limit, the poll, the line cadence, the clock, the sleep."""

    limit: timedelta = STOP_WAIT
    poll: float = STOP_POLL_SECONDS
    line_seconds: float = STOP_PROGRESS_SECONDS
    monotonic: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        """Refuse a cadence the loop cannot keep: a poll at or past the line, or past the whole wait."""
        if not 0 < self.poll < self.line_seconds:
            raise ValueError(
                f"the stop poll {self.poll} s must be positive and below the line {self.line_seconds} s"
            )
        if self.poll >= self.limit.total_seconds():
            raise ValueError(f"the stop poll {self.poll} s must be below the limit {self.limit}")


DEFAULT_STOP_WATCH = StopWatch()


def write_line(stream: TextIO | None, line: str) -> None:
    """Write one line and flush it; a closed or broken stream is replaced, so it cannot set the exit code.

    CPython flushes `sys.stdout` and `sys.stderr` again at interpreter shutdown, so a stream left in its
    error state turns a finished command into exit 120. Rebinding the global to the null device gives that
    later flush somewhere harmless to write.
    """
    if stream is None:
        return
    try:
        stream.write(f"{line}\n")
        stream.flush()
    except OSError, ValueError:
        with contextlib.suppress(OSError, ValueError):
            _replace_stream(stream)


def _replace_stream(stream: TextIO) -> None:
    """Point whichever global holds `stream` at the null device; nothing may write to the broken one again."""
    replacement = os.fdopen(os.open(os.devnull, os.O_WRONLY), "w", encoding="utf-8")
    if stream is sys.stdout:
        sys.stdout = replacement
    if stream is sys.stderr:
        sys.stderr = replacement


def _report_progress(line: str) -> None:
    """A stop's progress is not the command's answer: stdout keeps one response, so the lines go to stderr.

    A closed stream (`celestia stop | head -1`, `celestia stop 2>&-`) must never end the wait, skip the
    bootout, or change the exit code.
    """
    write_line(sys.stderr, line)


def stop(
    runner: RunnerApi,
    launchd: LaunchdApi,
    label: str,
    *,
    saving: Callable[[], tuple[str, ...] | None],
    poll_runner: RunnerApi | None = None,
    forget_stop: Callable[[], None] | None = None,
    watch: StopWatch = DEFAULT_STOP_WATCH,
    report: Callable[[str], None] = _report_progress,
) -> Response:
    """`celestia stop`: start the shutdown, wait for it while saying who is saving, then boot the job out.

    `control.stop` answers at once, because the runner's one worker thread drives the shutdown from its
    tick. The wait is what makes an ordinary bootout safe: it unloads the job only after every session
    ended. A runner whose socket is gone has no save left to wait for, so its job goes at once, and the
    stop record goes too: no runner is left to finish it, and a `stopping` record would refuse `start`. The
    wait reads `control.status` through `poll_runner`, whose short answer timeout keeps one stalled poll
    from stretching the gap between progress lines.
    """
    started = call_runner(runner, "control.stop", {})
    if started.status is not Status.OK:
        return started
    stopped, names, unreachable = _wait_until_stopped(
        poll_runner or runner, watch, saving, report, plain_summary(started)
    )
    if stopped is None and unreachable:
        # A socket nobody listens on means no Agent can still save, so the job goes rather than being left
        # to look like a slow stop. A real timeout keeps it, because the shutdown may still finish.
        try:
            launchd.bootout(label)
        except FactoryError:
            # A job launchd no longer knows is already gone: the answer is the stop's own state, not a
            # launchd fault the User cannot act on.
            pass
        if forget_stop is not None:
            forget_stop()
        return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _unreachable_message())
    if stopped is None:
        return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _limit_message(watch.limit, names))
    try:
        launchd.bootout(label)
    except FactoryError as error:
        return Response.failure(error.error_code, error.message)
    return stopped


def _status(runner: RunnerApi) -> Response | None:
    """One `control.status`, or None when the call failed: a failed call is not proof the runner is gone."""
    try:
        return Response.from_dict(runner.call("control.status", {}))
    except FactoryError:
        return None


def _wait_until_stopped(
    runner: RunnerApi,
    watch: StopWatch,
    saving: Callable[[], tuple[str, ...] | None],
    report: Callable[[str], None],
    headline: str,
) -> tuple[Response | None, tuple[str, ...] | None, bool]:
    """Poll `control.status` until it answers `stopped`.

    The first answer that is not yet `stopped` proves work is being saved, so the headline goes out then;
    the 2 s answer bound keeps that first wait short. The line is due once one poll and one worst-case
    answer would pass `line_seconds`, because the line prints after the next call: budgeting the measured
    cost of this call would let a cheap poll followed by a stalled one overshoot. A failed call is not
    proof the runner is gone — the socket must also refuse a connection on two polls in a row — and until
    then the last count stands and the line says the runner is slow. The last names come back with a failed
    wait, so the limit message can say who is still saving; the flag says the socket is gone.
    """
    started = watch.monotonic()
    deadline = started + watch.limit.total_seconds()
    printed_at = started
    headline_sent = False
    last: tuple[str, ...] | None = None
    names: tuple[str, ...] | None = None
    failures = 0
    while True:
        response = _status(runner)
        healthy = response is not None and response.status is Status.OK
        if healthy and (response.data or {}).get("state") == "stopped":
            return response, names, False
        if healthy:
            names = saving()
            failures = 0
        else:
            failures += 1
        now = watch.monotonic()
        due = printed_at + watch.line_seconds - (watch.poll + STOP_POLL_ANSWER_TIMEOUT.total_seconds())
        if failures >= 2 and not runner.is_running():
            return None, names, True
        if not headline_sent:
            report(headline)
            printed_at = now
            headline_sent = True
        elif not healthy:
            if now >= due:
                report(_stall_line(names, int(now - started)))
                printed_at = now
        elif now >= due or names != last:
            report(_progress_line(names, int(now - started)))
            printed_at = now
        if healthy:
            last = names
        if now >= deadline:
            return None, names, False
        # Never sleep past the moment the next line is due, and never past the limit.
        watch.sleep(min(watch.poll, max(0.0, due - now), max(0.0, deadline - now)))


def _saving_phrase(names: tuple[str, ...] | None) -> str:
    """What the record says is saving; `None` means it did not read, which is not the same as nothing.

    "No Agent is saving now" rather than "No Agent is still saving": a step between its save and its end
    still holds the stop open, so the wait may continue with nothing left to save.
    """
    if names is None:
        return "Reading the shutdown state"
    if not names:
        return "No Agent is saving now; waiting for the runner to finish"
    if len(names) == 1:
        return "1 Agent is still saving"
    return f"{len(names)} Agents are still saving"


def _progress_line(names: tuple[str, ...] | None, waited: int) -> str:
    """One stop progress line: what the record says is saving, and how long the User has waited."""
    return f"{_saving_phrase(names)}. Waited {waited} s."


def _stall_line(names: tuple[str, ...] | None, waited: int) -> str:
    """The runner still listens but did not answer: the wait goes on, and the User is told why it is quiet."""
    return f"The runner is taking longer than usual. {_saving_phrase(names)}. Waited {waited} s."


def _limit_message(limit: timedelta, names: tuple[str, ...] | None) -> str:
    """The timeout answer: the limit, the Agents still saving, and the command that retries the stop."""
    message = f"The Factory is still stopping after {int(limit.total_seconds())} s."
    if names is None:
        message += " Still saving: unknown (the stop record did not read)."
    elif names:
        message += f" Still saving: {', '.join(names)}."
    return message + " The launchd job stays loaded; run `celestia status` and `celestia stop` again"


def _unreachable_message() -> str:
    """The runner vanished mid-wait: the session saves ended with it, so the job goes and Start resumes."""
    return (
        "The runner stopped answering before the stop finished. Its launchd job was unloaded; "
        "run `celestia start` again"
    )


def _wait_until_running(
    runner: RunnerApi,
    job: LaunchdJob,
    wait: timedelta,
    monotonic: Callable[[], float],
    sleep: Callable[[float], None],
) -> None:
    deadline = monotonic() + wait.total_seconds()
    while not runner.is_running():
        if monotonic() >= deadline:
            raise FactoryError(
                ErrorCode.RUNNER_UNAVAILABLE,
                f"The Factory runner did not start within {int(wait.total_seconds())} s; "
                f"its log is {job.standard_error}",
            )
        sleep(START_POLL_SECONDS)
