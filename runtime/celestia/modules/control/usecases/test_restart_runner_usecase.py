from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.control.usecases.restart_runner_usecase import RestartRunnerUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.transports.cli.runner_commands import runner_job
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

OLD = "a" * 40
NEW = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"
REPO = GitHubRepo("acme", "shop")


class FakeRuntime:
    def __init__(self, deployed=None):
        self.deployed_ = deployed

    def deployed(self):
        return self.deployed_


class FakeRegistry:
    def __init__(self, sessions=(), error: Exception | None = None):
        self.registered = list(sessions)
        self.error = error

    def sessions(self):
        if self.error is not None:
            raise self.error
        return self.registered


class FakeLaunchd:
    """Records the jobs it writes and each reload; `error` is raised from the reload instead."""

    def __init__(self, error: Exception | None = None):
        self.jobs = []
        self.reloads = []
        self.booted = []
        self.error = error

    def write_plist(self, job):
        self.jobs.append(job)
        return Path(f"/plist/{job.label}.plist")

    def reload_after_exit(self, label, plist):
        if self.error is not None:
            raise self.error
        self.reloads.append((label, plist))

    def restart(self, label, plist):
        raise AssertionError("a reload must not use the inline restart")

    def bootout(self, label):
        self.booted.append(label)


def _deploy(home, sha=NEW):
    return RuntimeDeploy(sha, "d" * 64, datetime(2026, 12, 5, tzinfo=UTC), home.runtime / sha)


def _target(home, runtime=None, registry=None, launchd=None, running_sha=OLD):
    home = FactoryHome(home)
    return RestartRunnerUseCase(
        launchd or FakeLaunchd(),
        lambda root: runner_job(REPO, home, root, "/opt/uv"),
        runtime or FakeRuntime(_deploy(home)),
        registry or FakeRegistry(),
        running_sha,
    )


def test_should_reload_the_job_for_the_new_runtime_when_every_session_restarted(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry(
        [make_session("po", Role.PO, "s-po", 1, runtime_sha=NEW, status=SessionStatus.IDLE)]
    )
    target = _target(tmp_path, registry=registry, launchd=launchd)

    # Act
    target.request(NEW)
    target.execute()

    # Assert
    [job] = launchd.jobs
    assert job.program_arguments[3] == str(tmp_path / "runtime" / NEW / "celestia" / "apps" / "runner_app.py")
    assert launchd.reloads == [(job.label, Path(f"/plist/{job.label}.plist"))]


def test_should_wait_for_the_last_live_session_to_restart(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry(
        [make_session("po", Role.PO, "s-po", 1, runtime_sha=OLD, status=SessionStatus.IDLE)]
    )
    target = _target(tmp_path, registry=registry, launchd=launchd)

    # Act
    target.request(NEW)
    target.execute()
    waiting = list(launchd.reloads)
    registry.registered = []
    target.execute()

    # Assert
    assert waiting == []
    assert len(launchd.reloads) == 1


def test_should_reload_once_when_a_second_request_names_the_same_deployed_sha(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    target = _target(tmp_path, launchd=launchd)

    # Act
    target.request(NEW)
    target.execute()
    target.request(NEW)
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_keep_running_the_same_tree_when_no_deploy_is_recorded(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    target = _target(tmp_path, runtime=FakeRuntime(None), launchd=launchd)

    # Act
    target.request(NEW)
    target.execute()

    # Assert
    assert launchd.jobs == []
    assert launchd.reloads == []


def test_should_keep_running_the_same_tree_when_the_deployed_sha_is_the_running_one(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    target = _target(tmp_path, launchd=launchd, running_sha=NEW)

    # Act
    target.request(NEW)
    target.execute()

    # Assert
    assert launchd.reloads == []


def test_should_keep_the_tree_when_the_registry_does_not_read(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry(error=FactoryError(ErrorCode.UNKNOWN, "sessions.json did not read"))
    target = _target(tmp_path, registry=registry, launchd=launchd)

    # Act
    target.request(NEW)
    target.execute()

    # Assert
    assert launchd.reloads == []


def test_should_raise_cf601_and_reload_nothing_else_when_the_child_cannot_start(tmp_path):
    # Arrange
    launchd = FakeLaunchd(error=FactoryError(ErrorCode.RUNNER_UNAVAILABLE, "no fork"))
    target = _target(tmp_path, launchd=launchd)

    # Act
    target.request(NEW)
    act = target.execute

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
