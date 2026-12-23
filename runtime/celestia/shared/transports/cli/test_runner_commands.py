import itertools
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.transports.cli.runner_commands import (
    StopWatch,
    _progress_line,
    blueprint_relative_path,
    factory_home,
    plain_summary,
    product_repo,
    runner_job,
    start,
    status,
    stop,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

REPO = GitHubRepo("acme", "shop")
STARTED = Response.ok("Done", {"state": "running", "summary": "Started."}).to_dict()
DEPLOYED = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"


class FakeRunner:
    """Not running until `up_after` is_running checks have passed; records calls.

    `status` is the `control.status` answer; every other call answers `STARTED`.
    """

    def __init__(self, up_after=0, status=None):
        self.up_after = up_after
        self.status = status or STARTED
        self.checks = 0
        self.calls = []

    def is_running(self):
        self.checks += 1
        return self.checks > self.up_after

    def call(self, method, params):
        self.calls.append((method, params))
        return self.status if method == "control.status" else STARTED


class FakeLaunchd:
    def __init__(self, folder, loaded=True, load_error=None):
        self.folder = folder
        self.steps = []
        self.booted = []
        self.jobs = []
        self.loaded = loaded
        self.load_error = load_error
        self.loaded_checks = []

    def write_plist(self, job):
        self.steps.append(("write_plist", job.label))
        self.jobs.append(job)
        return self.folder / f"{job.label}.plist"

    def restart(self, label, plist):
        self.steps.append(("restart", label, plist))

    def bootout(self, label):
        self.steps.append(("bootout", label))
        self.booted.append(label)

    def is_loaded(self, label):
        self.loaded_checks.append(label)
        if self.load_error is not None:
            raise self.load_error
        return self.loaded


def _no_job(root):
    raise AssertionError("the launchd job must not be built while the runner is up")


class FakeClock:
    """A monotonic clock with an origin that is not zero, as a real Mac's uptime is."""

    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def _job(tmp_path):
    return lambda root: runner_job(REPO, FactoryHome(tmp_path / "home"), root, "/opt/homebrew/bin/uv")


def _deploy(tmp_path, sha=DEPLOYED):
    root = tmp_path / "home" / "runtime" / sha
    root.mkdir(parents=True, exist_ok=True)
    return RuntimeDeploy(sha, "d" * 64, datetime(2026, 12, 5, tzinfo=UTC), root)


def _never_deploy():
    raise AssertionError("the deploy must not run when a deploy is already recorded")


def test_should_send_start_without_touching_launchd_when_runner_is_up(tmp_path):
    # Arrange
    mock_runner = FakeRunner()
    mock_launchd = FakeLaunchd(tmp_path)
    target = start

    # Act
    result = target("bp", None, mock_runner, mock_launchd, _no_job)

    # Assert
    assert result.data["summary"] == "Started."
    assert mock_launchd.steps == []
    assert mock_runner.calls == [("control.start", {"blueprint_path": "bp"})]


def test_should_write_plist_restart_job_and_wait_for_socket_when_runner_is_down(tmp_path):
    # Arrange
    mock_runner = FakeRunner(up_after=3)
    mock_launchd = FakeLaunchd(tmp_path)
    clock = FakeClock()
    job = _job(tmp_path)
    target = start

    # Act
    result = target(
        "bp",
        None,
        mock_runner,
        mock_launchd,
        job,
        deploy=lambda: _deploy(tmp_path),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    # Assert
    assert result.status == "ok"
    assert mock_launchd.steps == [
        ("write_plist", "dev.celestia.acme-shop.runner"),
        ("restart", "dev.celestia.acme-shop.runner", tmp_path / "dev.celestia.acme-shop.runner.plist"),
    ]
    assert (tmp_path / "home" / "logs").is_dir()
    [written] = mock_launchd.jobs
    assert written.program_arguments[3] == str(_deploy(tmp_path).root / "celestia" / "apps" / "runner_app.py")
    assert mock_runner.calls == [("control.start", {"blueprint_path": "bp"})]


def test_should_answer_cf601_naming_the_log_when_runner_never_opens_its_socket(tmp_path):
    # Arrange
    mock_runner = FakeRunner(up_after=10_000)
    clock = FakeClock()
    target = start

    # Act
    result = target(
        "bp",
        None,
        mock_runner,
        FakeLaunchd(tmp_path),
        _job(tmp_path),
        deploy=lambda: _deploy(tmp_path),
        wait=timedelta(seconds=10),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    # Assert
    assert result.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert result.message.startswith("The Factory runner did not start within 10 s")
    assert result.message.endswith("logs/runner.err.log")
    assert mock_runner.calls == []


def test_should_run_runner_app_with_home_and_repo_when_job_is_built(tmp_path):
    # Arrange
    target = runner_job

    # Act
    job = target(
        REPO, FactoryHome(Path("/u/.celestia/acme-shop")), Path("/p/.factory-runtime"), "/opt/bin/uv"
    )

    # Assert
    assert job.program_arguments == (
        "/opt/bin/uv",
        "run",
        "--no-project",
        "/p/.factory-runtime/celestia/apps/runner_app.py",
        "--home",
        "/u/.celestia/acme-shop",
        "--repo",
        "acme/shop",
    )
    assert job.standard_out == Path("/u/.celestia/acme-shop/logs/runner.out.log")
    assert job.path == "/opt/bin:/usr/bin:/bin:/usr/sbin:/sbin"


def test_should_use_factory_home_without_reading_repo_when_variable_is_set():
    # Arrange
    def repo():
        raise AssertionError("the repo must not be read")

    target = factory_home

    # Act
    result = target({"FACTORY_HOME": "/u/.celestia/acme-shop"}, repo)

    # Assert
    assert result == FactoryHome(Path("/u/.celestia/acme-shop"))


def test_should_derive_home_from_repo_slug_when_variable_is_not_set():
    # Arrange
    target = factory_home

    # Act
    result = target({}, lambda: REPO)

    # Assert
    assert result == FactoryHome(Path.home() / ".celestia" / "acme-shop")


@pytest.mark.parametrize("url", [None, "https://gitlab.com/acme/shop.git"])
def test_should_raise_cf101_when_checkout_has_no_github_origin(url):
    # Arrange
    class FakeGit:
        def remote_url(self, path):
            return url

    target = product_repo

    # Act
    act = lambda: target(FakeGit(), Path("/p"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID


def test_should_print_summary_when_ok_and_message_when_failed():
    # Arrange
    responses = [Response.ok("Done", {"summary": "Running."}), Response.failure(ErrorCode.ROLE_NOT_ALLOWED)]
    target = plain_summary

    # Act
    result = [target(response) for response in responses]

    # Assert
    assert result == ["Running.", "Your Role cannot use this command"]


def _status(sha):
    return Response.ok("Done", {"state": "running", "runtime_sha": sha}).to_dict()


def test_should_send_start_without_touching_launchd_when_the_runner_runs_the_deployed_runtime(tmp_path):
    # Arrange
    mock_runner = FakeRunner(status=_status(DEPLOYED))
    mock_launchd = FakeLaunchd(tmp_path)
    target = start

    # Act
    result = target(
        "bp",
        None,
        mock_runner,
        mock_launchd,
        _no_job,
        deployed=lambda: _deploy(tmp_path),
        deploy=_never_deploy,
    )

    # Assert
    assert result.status == "ok"
    assert mock_launchd.steps == []
    assert mock_runner.calls == [
        ("control.status", {}),
        ("control.start", {"blueprint_path": "bp"}),
    ]


def test_should_restart_the_job_once_when_the_runner_runs_another_runtime(tmp_path):
    # Arrange
    mock_runner = FakeRunner(status=_status("a" * 40))
    mock_launchd = FakeLaunchd(tmp_path)
    target = start

    # Act
    result = target(
        "bp",
        None,
        mock_runner,
        mock_launchd,
        _job(tmp_path),
        deployed=lambda: _deploy(tmp_path),
        deploy=_never_deploy,
    )

    # Assert
    assert result.status == "ok"
    assert [step[0] for step in mock_launchd.steps] == ["write_plist", "restart"]
    assert mock_runner.calls == [
        ("control.status", {}),
        ("control.start", {"blueprint_path": "bp"}),
    ]


def test_should_name_the_deployed_runtime_when_start_writes_the_launchd_job(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "home")
    mock_runner = FakeRunner()
    mock_launchd = FakeLaunchd(tmp_path)
    deployed = _deploy(tmp_path)
    job = lambda root: runner_job(REPO, home, root, "/opt/homebrew/bin/uv")
    target = start

    # Act
    target("bp", None, mock_runner, mock_launchd, job, deployed=lambda: deployed, deploy=_never_deploy)

    # Assert
    [written] = mock_launchd.jobs
    assert written.program_arguments == (
        "/opt/homebrew/bin/uv",
        "run",
        "--no-project",
        str(deployed.root / "celestia" / "apps" / "runner_app.py"),
        "--home",
        str(home.root.absolute()),
        "--repo",
        "acme/shop",
    )


def test_should_refuse_cf604_and_write_no_plist_when_no_runtime_can_be_deployed(tmp_path):
    # Arrange
    mock_runner = FakeRunner(up_after=1)
    mock_launchd = FakeLaunchd(tmp_path)

    def refuse():
        raise FactoryError(ErrorCode.CONFIG_MISSING, "no .factory-runtime/ is deployed from origin/main")

    target = start

    # Act
    result = target("bp", None, mock_runner, mock_launchd, _job(tmp_path), deploy=refuse)

    # Assert
    assert result.error_code is ErrorCode.CONFIG_MISSING
    assert mock_launchd.steps == []
    assert mock_runner.calls == []


def test_should_deploy_again_when_the_record_names_a_tree_that_is_gone(tmp_path):
    # Arrange
    mock_runner = FakeRunner(up_after=1)
    mock_launchd = FakeLaunchd(tmp_path)
    gone = RuntimeDeploy(
        DEPLOYED, "d" * 64, datetime(2026, 12, 5, tzinfo=UTC), tmp_path / "missing" / DEPLOYED
    )
    fresh = _deploy(tmp_path, "e" * 40)
    calls = []
    target = start

    # Act
    target(
        "bp",
        None,
        mock_runner,
        mock_launchd,
        _job(tmp_path),
        deployed=lambda: gone,
        deploy=lambda: (calls.append(fresh), fresh)[1],
    )

    # Assert
    assert calls == [fresh]
    assert mock_launchd.jobs[0].program_arguments[3] == str(
        fresh.root / "celestia" / "apps" / "runner_app.py"
    )


def test_should_write_no_plist_when_a_gone_tree_cannot_be_redeployed(tmp_path):
    # Arrange
    mock_runner = FakeRunner(up_after=1)
    mock_launchd = FakeLaunchd(tmp_path)
    gone = RuntimeDeploy(
        DEPLOYED, "d" * 64, datetime(2026, 12, 5, tzinfo=UTC), tmp_path / "missing" / DEPLOYED
    )
    stale = RuntimeDeploy(
        "e" * 40, "d" * 64, datetime(2026, 12, 5, tzinfo=UTC), tmp_path / "missing" / ("e" * 40)
    )
    target = start

    # Act
    result = target(
        "bp", None, mock_runner, mock_launchd, _job(tmp_path), deployed=lambda: gone, deploy=lambda: stale
    )

    # Assert
    assert result.error_code is ErrorCode.CONFIG_MISSING
    assert mock_launchd.steps == []
    assert mock_runner.calls == []


def test_should_restart_the_job_when_a_checkout_runner_answers_no_runtime(tmp_path):
    # Arrange
    mock_runner = FakeRunner(status=_status(None))
    mock_launchd = FakeLaunchd(tmp_path)
    deployed = _deploy(tmp_path)
    target = start

    # Act
    result = target(
        "bp",
        None,
        mock_runner,
        mock_launchd,
        _job(tmp_path),
        deployed=lambda: deployed,
        deploy=_never_deploy,
    )

    # Assert
    assert result.status == "ok"
    assert [step[0] for step in mock_launchd.steps] == ["write_plist", "restart"]
    assert mock_launchd.jobs[0].program_arguments[3] == str(
        deployed.root / "celestia" / "apps" / "runner_app.py"
    )


def test_should_send_the_pushed_blueprint_path_when_the_start_names_one(tmp_path):
    # Arrange
    mock_runner = FakeRunner()
    target = start

    # Act
    target(
        "bp",
        ".ai-aftifacts/planning-artifacts",
        mock_runner,
        FakeLaunchd(tmp_path),
        _no_job,
    )

    # Assert
    assert mock_runner.calls == [
        (
            "control.start",
            {
                "blueprint_path": "bp",
                "blueprint_relative_path": ".ai-aftifacts/planning-artifacts",
            },
        )
    ]


def test_should_send_only_the_product_root_when_the_start_names_no_blueprint(tmp_path):
    # Arrange
    mock_runner = FakeRunner()
    target = start

    # Act
    target(None, None, mock_runner, FakeLaunchd(tmp_path), _no_job, product_path="/product")

    # Assert
    assert mock_runner.calls == [("control.start", {"product_path": "/product"})]


class FakeTopLevel:
    """`GitApi.toplevel` only: the root of the checkout, or None outside a work tree."""

    def __init__(self, root):
        self.root = root

    def toplevel(self, path):
        return self.root


def test_should_answer_the_path_below_the_repo_root_when_the_blueprint_is_inside(tmp_path):
    # Arrange
    root = tmp_path.resolve()
    blueprint = root / ".ai-aftifacts" / "planning-artifacts"
    blueprint.mkdir(parents=True)
    target = blueprint_relative_path

    # Act
    result = target(FakeTopLevel(root), root, blueprint)

    # Assert
    assert result == ".ai-aftifacts/planning-artifacts"


def test_should_answer_none_when_the_blueprint_sits_outside_the_repo(tmp_path):
    # Arrange
    root = (tmp_path / "checkout").resolve()
    root.mkdir()
    blueprint = tmp_path / "elsewhere"
    blueprint.mkdir()
    target = blueprint_relative_path

    # Act
    result = target(FakeTopLevel(root), root, blueprint)

    # Assert
    assert result is None


def test_should_answer_none_when_the_folder_is_not_a_git_work_tree(tmp_path):
    # Arrange
    blueprint = tmp_path / "blueprint"
    blueprint.mkdir()
    target = blueprint_relative_path

    # Act
    result = target(FakeTopLevel(None), tmp_path, blueprint)

    # Assert
    assert result is None


HEADLINE = "Stopping. Each Agent saves its work first."
FIVE_SAVING = ("po", "architect", "delivery-manager", "review-lead", "operations-director")


def test_should_answer_stopped_with_exit_zero_when_the_runner_is_not_loaded(tmp_path):
    # Arrange
    gone = Response.failure(ErrorCode.RUNNER_UNAVAILABLE, "The Factory runner is not running").to_dict()
    mock_runner = FakeRunner(status=gone)
    mock_launchd = FakeLaunchd(tmp_path, loaded=False)
    target = status

    # Act
    result = target(mock_runner, mock_launchd, lambda: "dev.celestia.acme-shop.runner")

    # Assert
    assert (result.data["state"], result.data["summary"], result.exit_code) == (
        "stopped",
        "Stopped. No Agent runs.",
        0,
    )
    assert mock_launchd.loaded_checks == ["dev.celestia.acme-shop.runner"]


def test_should_keep_cf601_when_the_runner_answers_nothing_and_the_job_is_loaded(tmp_path):
    # Arrange
    # A loaded job with a dead process is not "Stopped.": the job is still scheduled and starting.
    gone = Response.failure(ErrorCode.RUNNER_UNAVAILABLE, "The Factory runner is not running").to_dict()
    mock_runner = FakeRunner(status=gone)
    mock_launchd = FakeLaunchd(tmp_path, loaded=True)
    target = status

    # Act
    result = target(mock_runner, mock_launchd, lambda: "dev.celestia.acme-shop.runner")

    # Assert
    assert (result.to_dict()["code"], result.exit_code) == ("CF601", 1)


def test_should_keep_cf601_when_launchd_cannot_answer(tmp_path):
    # Arrange
    # A wedged or unreadable launchd is unknown, never proof that no Factory runs.
    gone = Response.failure(ErrorCode.RUNNER_UNAVAILABLE, "The Factory runner is not running").to_dict()
    mock_runner = FakeRunner(status=gone)
    mock_launchd = FakeLaunchd(
        tmp_path, load_error=FactoryError(ErrorCode.RUNNER_UNAVAILABLE, "launchctl did not run")
    )
    target = status

    # Act
    result = target(mock_runner, mock_launchd, lambda: "dev.celestia.acme-shop.runner")

    # Assert
    assert (result.to_dict()["code"], result.exit_code) == ("CF601", 1)


def test_should_keep_the_runners_answer_when_a_status_call_succeeds(tmp_path):
    # Arrange
    mock_runner = FakeRunner()
    mock_launchd = FakeLaunchd(tmp_path, loaded=False)
    target = status

    # Act
    result = target(mock_runner, mock_launchd, lambda: "dev.celestia.acme-shop.runner")

    # Assert
    assert result.status.value == "ok"
    # A live answer never needs the repo's label, so no launchd read happens.
    assert mock_launchd.loaded_checks == []


class ScriptedStopRunner:
    """`control.stop` answers at once; every `control.status` takes the next scripted answer.

    `clock` and `latency` model the socket hop: each call costs `latency` seconds, so a test can see the
    drift a whole-second fake clock hides. `costs`, when given, is one duration per call, so a test can put
    one stalled answer among cheap ones. A `FactoryError` in `statuses` is raised, as a stalled call is.
    """

    def __init__(self, statuses, clock=None, latency=0.0, costs=None):
        self.statuses = list(statuses)
        self.clock = clock
        self.latency = latency
        self.costs = list(costs) if costs is not None else None
        self.methods = []

    def is_running(self):
        return True

    def call(self, method, params):
        self.methods.append(method)
        if self.clock is not None:
            self.clock.now += self.costs.pop(0) if self.costs is not None else self.latency
        if method == "control.stop":
            return Response.ok("Done", {"state": "running", "summary": HEADLINE}).to_dict()
        answer = self.statuses.pop(0)
        if isinstance(answer, FactoryError):
            raise answer
        return answer


def _stop_answer(state, summary):
    return Response.ok("Done", {"state": state, "summary": summary}).to_dict()


WAITING = _stop_answer("running", HEADLINE)
ALREADY_STOPPED = _stop_answer("stopped", "Stopped. No Agent runs.")
RUNNER_GONE = Response.failure(ErrorCode.RUNNER_UNAVAILABLE, "The runner is not answering").to_dict()
TIMEOUT = FactoryError(
    ErrorCode.RUNNER_UNAVAILABLE, "The Factory runner did not answer: it did not answer within 2 s"
)


def test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits(tmp_path):
    # Arrange
    clock = FakeClock()
    # One hundredth of a second per call: the cadence must hold with a poll that is not free.
    mock_runner = ScriptedStopRunner([WAITING] * 20 + [ALREADY_STOPPED], clock=clock, latency=0.01)
    mock_launchd = FakeLaunchd(tmp_path)
    lines = []
    target = stop

    # Act
    result = target(
        mock_runner,
        mock_launchd,
        "dev.celestia.acme-shop.runner",
        saving=lambda: FIVE_SAVING,
        watch=StopWatch(
            limit=timedelta(seconds=60),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lambda line: lines.append((clock.now, line)),
    )

    # Assert
    assert result.data["summary"] == "Stopped. No Agent runs."
    assert lines[0][1] == HEADLINE
    gaps = [later - earlier for earlier, later in itertools.pairwise(when for when, _ in lines)]
    # A whole poll plus the worst-case answer is budgeted, so a cheap call prints about every 2 s and never
    # past 5 s.
    assert len(gaps) >= 4
    assert all(2.0 <= gap <= 5.0 for gap in gaps)
    assert all(text.startswith("5 Agents are still saving. Waited ") for _, text in lines[1:])
    assert mock_launchd.booted == ["dev.celestia.acme-shop.runner"]


def test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound(tmp_path):
    # Arrange
    clock = FakeClock()
    # Cheap polls, then one that spends the whole 2 s bound: the line prints after the next call, so only a
    # budget of the bound (not the cost just measured) keeps the gap inside 5 s.
    costs = [0.0, 0.01, 0.01, 0.01, 2.0] + [0.01] * 35
    mock_runner = ScriptedStopRunner([WAITING] * 35 + [ALREADY_STOPPED], clock=clock, costs=costs)
    lines = []
    target = stop

    # Act
    target(
        mock_runner,
        FakeLaunchd(tmp_path),
        "dev.celestia.acme-shop.runner",
        saving=lambda: FIVE_SAVING,
        watch=StopWatch(
            limit=timedelta(seconds=120),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lambda line: lines.append((clock.now, line)),
    )

    # Assert
    gaps = [later - earlier for earlier, later in itertools.pairwise(when for when, _ in lines)]
    assert len(gaps) >= 3
    assert all(gap <= 5.0 for gap in gaps)


def test_should_keep_the_cadence_when_one_poll_takes_three_seconds(tmp_path):
    # Arrange
    clock = FakeClock()
    # A poll that costs more than the poll interval: only the measured cost can keep the 5 s promise.
    mock_runner = ScriptedStopRunner([WAITING] * 20 + [ALREADY_STOPPED], clock=clock, latency=3.0)
    lines = []
    target = stop

    # Act
    target(
        mock_runner,
        FakeLaunchd(tmp_path),
        "dev.celestia.acme-shop.runner",
        saving=lambda: FIVE_SAVING,
        watch=StopWatch(
            limit=timedelta(seconds=90),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lambda line: lines.append((clock.now, line)),
    )

    # Assert
    gaps = [later - earlier for earlier, later in itertools.pairwise(when for when, _ in lines)]
    assert len(gaps) >= 3
    assert all(gap <= 5.0 for gap in gaps)


def test_should_count_one_agent_fewer_when_a_final_save_arrives(tmp_path):
    # Arrange
    clock = FakeClock()
    four_saving = ("po", "architect", "delivery-manager", "review-lead")
    counts = [FIVE_SAVING, FIVE_SAVING, four_saving, four_saving, four_saving]
    mock_runner = ScriptedStopRunner([WAITING] * 5 + [ALREADY_STOPPED])
    mock_launchd = FakeLaunchd(tmp_path)
    lines = []
    target = stop

    # Act
    target(
        mock_runner,
        mock_launchd,
        "dev.celestia.acme-shop.runner",
        saving=lambda: counts.pop(0),
        watch=StopWatch(
            limit=timedelta(seconds=20),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lambda line: lines.append((clock.now, line)),
    )

    # Assert
    # The clock starts at 1000, so a line that dropped `- started` would print `Waited 1002 s`.
    assert lines == [
        (1000.0, "Stopping. Each Agent saves its work first."),
        (1002.0, "4 Agents are still saving. Waited 2 s."),
    ]


def test_should_name_the_saving_agents_and_the_retry_command_and_keep_the_exit_code_when_the_wait_passes_the_limit(
    tmp_path,
):
    # Arrange
    clock = FakeClock()
    mock_runner = ScriptedStopRunner([WAITING] * 10)
    mock_launchd = FakeLaunchd(tmp_path)
    lines = []
    target = stop

    # Act
    result = target(
        mock_runner,
        mock_launchd,
        "dev.celestia.acme-shop.runner",
        saving=lambda: ("po", "architect"),
        watch=StopWatch(
            limit=timedelta(seconds=3),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lines.append,
    )

    # Assert
    assert (result.to_dict()["code"], result.exit_code) == ("CF601", 1)
    assert "still stopping after 3 s" in result.message
    assert "Still saving: po, architect." in result.message
    assert "`celestia stop` again" in result.message
    assert mock_launchd.booted == []
    assert lines[0] == HEADLINE


def test_should_say_no_agent_is_still_saving_then_the_stopped_summary_when_none_is_left(tmp_path):
    # Arrange
    clock = FakeClock()
    # AC 4's Given: the runner still runs and its record says nothing is left to save.
    mock_runner = ScriptedStopRunner([WAITING, WAITING, WAITING, ALREADY_STOPPED])
    mock_launchd = FakeLaunchd(tmp_path)
    lines = []
    target = stop

    # Act
    result = target(
        mock_runner,
        mock_launchd,
        "dev.celestia.acme-shop.runner",
        saving=lambda: (),
        watch=StopWatch(monotonic=clock.monotonic, sleep=clock.sleep),
        report=lambda line: lines.append((clock.now, line)),
    )

    # Assert
    assert (result.data["summary"], result.exit_code) == ("Stopped. No Agent runs.", 0)
    assert lines == [
        (1000.0, HEADLINE),
        (1002.0, "No Agent is saving now; waiting for the runner to finish. Waited 2 s."),
    ]
    assert mock_launchd.booted == ["dev.celestia.acme-shop.runner"]


def test_should_name_each_terminated_agent_and_its_reason_when_stop_finishes(tmp_path):
    # Arrange
    stopped = Response.ok(
        "Done",
        {
            "state": "stopped",
            "summary": "Stopped. No Agent runs.",
            "agents": [
                {
                    "agent_id": "po",
                    "display_name": "Nahida",
                    "status": "down",
                    "hold": False,
                    "state": "down",
                },
                {
                    "agent_id": "lab-1-dev",
                    "display_name": "Albedo",
                    "status": "down",
                    "hold": False,
                    "state": "down",
                },
            ],
            "ended": [
                {"agent_id": "po", "reason": "stop", "at": "2026-11-02T09:00:00Z"},
                {"agent_id": "lab-1-dev", "reason": "lab-destroyed", "at": "2026-11-02T09:01:00Z"},
            ],
        },
    ).to_dict()
    mock_runner = ScriptedStopRunner([WAITING, stopped])
    mock_launchd = FakeLaunchd(tmp_path)
    lines = []
    target = stop

    # Act
    result = target(
        mock_runner,
        mock_launchd,
        "dev.celestia.acme-shop.runner",
        saving=lambda: (),
        report=lines.append,
    )

    # Assert
    assert (result.data["summary"], result.exit_code) == ("Stopped. No Agent runs.", 0)
    assert lines == [
        HEADLINE,
        "Nahida was ended (stop) at 2026-11-02T09:00:00Z.",
        "Albedo was ended (lab-destroyed) at 2026-11-02T09:01:00Z.",
    ]


def test_should_boot_the_job_out_when_the_progress_stream_is_closed(tmp_path, monkeypatch):
    # Arrange
    class ClosedStream:
        """A stderr that fails like a pipe `head -1` closed: every write raises."""

        def write(self, text):
            raise BrokenPipeError(32, "Broken pipe")

        def flush(self):
            raise BrokenPipeError(32, "Broken pipe")

    clock = FakeClock()
    mock_runner = ScriptedStopRunner([WAITING, ALREADY_STOPPED])
    mock_launchd = FakeLaunchd(tmp_path)
    monkeypatch.setattr(sys, "stderr", ClosedStream())
    target = stop

    # Act
    result = target(
        mock_runner,
        mock_launchd,
        "dev.celestia.acme-shop.runner",
        saving=lambda: FIVE_SAVING,
        watch=StopWatch(monotonic=clock.monotonic, sleep=clock.sleep),
    )

    # Assert
    assert (result.data["summary"], result.exit_code) == ("Stopped. No Agent runs.", 0)
    assert mock_launchd.booted == ["dev.celestia.acme-shop.runner"]


def test_should_keep_waiting_and_say_the_runner_is_slow_when_one_status_times_out(tmp_path):
    # Arrange
    clock = FakeClock()
    # The socket still accepts a connection, so a timeout is not proof the runner is gone.
    mock_runner = ScriptedStopRunner([WAITING] + [TIMEOUT] * 7 + [ALREADY_STOPPED])
    mock_launchd = FakeLaunchd(tmp_path)
    lines = []
    target = stop

    # Act
    result = target(
        mock_runner,
        mock_launchd,
        "dev.celestia.acme-shop.runner",
        saving=lambda: ("po", "architect"),
        watch=StopWatch(
            limit=timedelta(seconds=30),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lines.append,
    )

    # Assert
    assert (result.data["summary"], result.exit_code) == ("Stopped. No Agent runs.", 0)
    assert mock_launchd.booted == ["dev.celestia.acme-shop.runner"]
    assert lines[0] == HEADLINE
    assert any(line.startswith("The runner is taking longer than usual.") for line in lines)
    # A timeout never claims that no Agent is saving: the count it last read still stands.
    assert all("No Agent is saving now" not in line for line in lines)
    assert any("2 Agents are still saving" in line for line in lines[1:])


def test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound(tmp_path):
    # Arrange
    clock = FakeClock()
    # The runner accepts the socket and answers past the 2 s bound every time, so no count is ever read:
    # an empty count would be a false all-clear for the whole wait and at the limit.
    mock_runner = ScriptedStopRunner([TIMEOUT] * 10)
    lines = []
    target = stop

    # Act
    result = target(
        mock_runner,
        FakeLaunchd(tmp_path),
        "dev.celestia.acme-shop.runner",
        saving=lambda: ("po", "architect"),
        watch=StopWatch(
            limit=timedelta(seconds=3),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lines.append,
    )

    # Assert
    assert result.to_dict()["code"] == "CF601"
    assert any("Reading the shutdown state" in line for line in lines)
    assert all("No Agent is saving now" not in line for line in lines)
    assert "Still saving: unknown (the stop record did not read)." in result.message


def test_should_keep_the_last_count_when_the_runner_answers_an_error(tmp_path):
    # Arrange
    clock = FakeClock()
    mock_runner = ScriptedStopRunner([WAITING] + [RUNNER_GONE] * 7 + [ALREADY_STOPPED])
    lines = []
    target = stop

    # Act
    result = target(
        mock_runner,
        FakeLaunchd(tmp_path),
        "dev.celestia.acme-shop.runner",
        saving=lambda: ("po", "architect"),
        watch=StopWatch(
            limit=timedelta(seconds=30),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lines.append,
    )

    # Assert
    assert result.exit_code == 0
    stall_lines = [line for line in lines if line.startswith("The runner is taking longer than usual.")]
    assert stall_lines
    assert all("2 Agents are still saving" in line for line in stall_lines)


def test_should_name_no_agent_when_the_stop_record_is_unknown_at_the_limit(tmp_path):
    # Arrange
    clock = FakeClock()
    mock_runner = ScriptedStopRunner([WAITING] * 10)
    target = stop

    # Act
    result = target(
        mock_runner,
        FakeLaunchd(tmp_path),
        "dev.celestia.acme-shop.runner",
        saving=lambda: None,
        watch=StopWatch(
            limit=timedelta(seconds=3),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
        report=lambda line: None,
    )

    # Assert
    assert result.to_dict()["code"] == "CF601"
    assert "Still saving: unknown (the stop record did not read)." in result.message


@pytest.mark.parametrize(
    "values",
    [
        {"poll": 0.0},
        {"poll": 5.0},
        {"poll": 1.0, "line_seconds": 2.0, "limit": timedelta(seconds=0.5)},
    ],
)
def test_should_refuse_a_poll_that_cannot_keep_the_cadence_when_a_stop_watch_is_built(values):
    # Arrange
    target = StopWatch

    # Act
    act = lambda: target(**values)

    # Assert
    with pytest.raises(ValueError):
        act()


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        ((), "No Agent is saving now; waiting for the runner to finish. Waited 5 s."),
        (("po",), "1 Agent is still saving. Waited 5 s."),
        (("po", "architect"), "2 Agents are still saving. Waited 5 s."),
        (None, "Reading the shutdown state. Waited 5 s."),
    ],
)
def test_should_word_each_progress_line_for_the_state_it_reads(names, expected):
    # Arrange
    target = _progress_line

    # Act
    result = target(names, 5)

    # Assert
    assert result == expected
