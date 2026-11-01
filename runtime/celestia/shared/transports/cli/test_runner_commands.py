from datetime import timedelta
from pathlib import Path

import pytest

from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.transports.cli.runner_commands import (
    blueprint_relative_path,
    factory_home,
    plain_summary,
    product_repo,
    runner_job,
    start,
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
    def __init__(self, folder):
        self.folder = folder
        self.steps = []

    def write_plist(self, job):
        self.steps.append(("write_plist", job.label))
        return self.folder / f"{job.label}.plist"

    def restart(self, label, plist):
        self.steps.append(("restart", label, plist))


def _no_job():
    raise AssertionError("the launchd job must not be built while the runner is up")


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def _job(tmp_path):
    return lambda: runner_job(REPO, FactoryHome(tmp_path / "home"), Path("/r"), "/opt/homebrew/bin/uv")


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
    result = target("bp", None, mock_runner, mock_launchd, job, monotonic=clock.monotonic, sleep=clock.sleep)

    # Assert
    assert result.status == "ok"
    assert mock_launchd.steps == [
        ("write_plist", "dev.celestia.acme-shop.runner"),
        ("restart", "dev.celestia.acme-shop.runner", tmp_path / "dev.celestia.acme-shop.runner.plist"),
    ]
    assert (tmp_path / "home" / "logs").is_dir()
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
    result = target("bp", None, mock_runner, mock_launchd, _no_job, lambda: DEPLOYED)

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
    result = target("bp", None, mock_runner, mock_launchd, _job(tmp_path), lambda: DEPLOYED)

    # Assert
    assert result.status == "ok"
    assert [step[0] for step in mock_launchd.steps] == ["write_plist", "restart"]
    assert mock_runner.calls == [
        ("control.status", {}),
        ("control.start", {"blueprint_path": "bp"}),
    ]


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
