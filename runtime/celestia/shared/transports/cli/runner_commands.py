import contextlib
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.launchd_api import LaunchdApi, LaunchdJob
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.shared.domain.constants.timings import (
    RUNNER_START_WAIT,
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


DEFAULT_STOP_WATCH = StopWatch()


def _report_progress(line: str) -> None:
    """A stop's progress is not the command's answer: stdout keeps one response, so the lines go to stderr.

    A closed stream (`celestia stop | head -1`) must never end the wait or skip the bootout.
    """
    with contextlib.suppress(OSError):
        print(line, file=sys.stderr)


def stop(
    runner: RunnerApi,
    launchd: LaunchdApi,
    label: str,
    *,
    saving: Callable[[], tuple[str, ...] | None],
    watch: StopWatch = DEFAULT_STOP_WATCH,
    report: Callable[[str], None] = _report_progress,
) -> Response:
    """`celestia stop`: start the shutdown, wait for it while saying who is saving, then boot the job out.

    `control.stop` answers at once, because the runner's one worker thread drives the shutdown from its
    tick. The wait is what makes the bootout safe: it unloads the job only after every session ended.
    """
    started = call_runner(runner, "control.stop", {})
    if started.status is not Status.OK:
        return started
    stopped, names, unreachable = _wait_until_stopped(runner, watch, saving, report, plain_summary(started))
    if stopped is None and unreachable:
        # A runner that stopped answering cannot still be saving, so its job is unloaded rather than left
        # to look like a slow stop. A real timeout keeps the job, because the shutdown may still finish.
        try:
            launchd.bootout(label)
        except FactoryError as error:
            return Response.failure(error.error_code, error.message)
        return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _unreachable_message())
    if stopped is None:
        return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _limit_message(watch.limit, names))
    try:
        launchd.bootout(label)
    except FactoryError as error:
        return Response.failure(error.error_code, error.message)
    return stopped


def _wait_until_stopped(
    runner: RunnerApi,
    watch: StopWatch,
    saving: Callable[[], tuple[str, ...] | None],
    report: Callable[[str], None],
    headline: str,
) -> tuple[Response | None, tuple[str, ...] | None, bool]:
    """Poll `control.status` until it answers `stopped`.

    An answer that is not yet `stopped` saves work, so the headline goes out once and the count follows:
    one line per `line_seconds`, or sooner when the count changed. The line is due one poll early, because
    the wait only looks at the clock between polls: with a 1 s poll a 5 s promise means a line every 4 s,
    and the printed gap stays inside 5 s even when a poll costs a little. The last names come back with a
    failed wait, so the limit message can say who is still saving; the flag says the runner stopped
    answering rather than the wait running out.
    """
    started = watch.monotonic()
    deadline = started + watch.limit.total_seconds()
    next_line: float | None = None
    last: tuple[str, ...] | None = None
    names: tuple[str, ...] | None = ()
    while True:
        response = call_runner(runner, "control.status", {})
        if response.status is not Status.OK:
            return None, names, True
        if (response.data or {}).get("state") == "stopped":
            return response, names, False
        now = watch.monotonic()
        names = saving()
        if next_line is None:
            report(headline)
            next_line = now + watch.line_seconds
        elif now + watch.poll >= next_line or names != last:
            report(_progress_line(names, int(now - started)))
            next_line = now + watch.line_seconds
        last = names
        if now >= deadline:
            return None, names, False
        watch.sleep(watch.poll)


def _progress_line(names: tuple[str, ...] | None, waited: int) -> str:
    """One stop progress line: what the record says is saving, and how long the User has waited.

    `None` is "the record did not read": a stop that cannot tell must not claim that nothing is saving.
    """
    if names is None:
        count = "Reading the shutdown state"
    elif not names:
        count = "No Agent is still saving"
    elif len(names) == 1:
        count = "1 Agent is still saving"
    else:
        count = f"{len(names)} Agents are still saving"
    return f"{count}. Waited {waited} s."


def _limit_message(limit: timedelta, names: tuple[str, ...] | None) -> str:
    """The timeout answer: the limit, the Agents still saving, and the command that retries the stop."""
    message = f"The Factory is still stopping after {int(limit.total_seconds())} s."
    if names:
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
