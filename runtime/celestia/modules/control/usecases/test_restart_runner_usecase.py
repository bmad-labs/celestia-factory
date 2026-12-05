from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.control.usecases.restart_runner_usecase import RELOAD_PROBLEM, RestartRunnerUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.entities.shutdown import Shutdown, ShutdownMode
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.session_end import session_end_fields, session_end_request_id
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.transports.cli.runner_commands import runner_job
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

OLD = "a" * 40
NEW = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"
NOW = datetime(2026, 12, 5, tzinfo=UTC)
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


class FakeStop:
    def __init__(self, record=None):
        self.record = record

    def read(self):
        return self.record


class FakeRecords:
    """The session log of each Agent; `error` is raised from every read instead."""

    def __init__(self, records=None, error: Exception | None = None):
        self.records = records or {}
        self.error = error

    def tail(self, path, count):
        if self.error is not None:
            raise self.error
        return list(self.records.get(path, []))


class FakeProcess:
    """`pid_alive` answers `alive`: True, False, or None for a `ps` that did not answer."""

    def __init__(self, alive=True):
        self.alive = alive

    def pid_alive(self, pid):
        return self.alive


class SequencedStop:
    """`read` answers each value in turn, then the last one."""

    def __init__(self, *records):
        self.records = list(records)

    def read(self):
        return self.records.pop(0) if len(self.records) > 1 else self.records[0]


class FakeHealth:
    def __init__(self):
        self.problems = {}

    def add(self, key, message, now):
        self.problems[key] = message

    def remove(self, key):
        self.problems.pop(key, None)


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
    root = home.runtime / sha
    root.mkdir(parents=True, exist_ok=True)
    return RuntimeDeploy(sha, "d" * 64, NOW, root)


def _target(
    home,
    runtime=None,
    registry=None,
    launchd=None,
    stop=None,
    health=None,
    records=None,
    process=None,
    running_sha=OLD,
):
    home = FactoryHome(home)
    return RestartRunnerUseCase(
        launchd or FakeLaunchd(),
        lambda root: runner_job(REPO, home, root, "/opt/uv"),
        runtime or FakeRuntime(_deploy(home)),
        registry or FakeRegistry(),
        stop or FakeStop(),
        health or FakeHealth(),
        records or FakeRecords(),
        process or FakeProcess(),
        running_sha,
        home.reload_file,
        now=lambda: NOW,
    )


def _live(sha, status=SessionStatus.IDLE):
    return make_session("po", Role.PO, "s-po", 1, runtime_sha=sha, status=status)


def test_should_reload_the_job_for_the_new_runtime_when_every_session_restarted(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry([_live(NEW)])
    target = _target(tmp_path, registry=registry, launchd=launchd)

    # Act
    target.execute()

    # Assert
    [job] = launchd.jobs
    assert job.program_arguments[3] == str(tmp_path / "runtime" / NEW / "celestia" / "apps" / "runner_app.py")
    assert launchd.reloads == [(job.label, Path(f"/plist/{job.label}.plist"))]


def test_should_wait_for_the_last_live_session_to_move_to_the_new_tree(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry([_live(OLD)])
    target = _target(tmp_path, registry=registry, launchd=launchd)

    # Act
    target.execute()
    waiting = list(launchd.reloads)
    registry.registered = [_live(NEW)]
    target.execute()

    # Assert
    assert waiting == []
    assert len(launchd.reloads) == 1


def test_should_reload_a_tree_the_record_names_after_a_runner_restart(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    target = _target(tmp_path, launchd=launchd)

    # Act
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_reload_once_even_when_the_loop_runs_again_before_the_exit(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    target = _target(tmp_path, launchd=launchd)

    # Act
    target.execute()
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_keep_running_the_same_tree_when_no_deploy_is_recorded(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    target = _target(tmp_path, runtime=FakeRuntime(None), launchd=launchd)

    # Act
    target.execute()

    # Assert
    assert launchd.jobs == []
    assert launchd.reloads == []


def test_should_keep_running_the_same_tree_when_the_deployed_sha_is_the_running_one(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    target = _target(tmp_path, launchd=launchd, running_sha=NEW)

    # Act
    target.execute()

    # Assert
    assert launchd.reloads == []


def test_should_reload_when_a_session_really_ended_at_the_old_tree(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    entry = _live(OLD)
    record = Record.create(
        "runner",
        "session.ended",
        session_end_request_id(entry),
        session_end_fields(entry, "window-closed", False),
        NOW,
    )
    records = FakeRecords({"agents/po/sessions.jsonl": [record]})
    registry = FakeRegistry([entry])
    target = _target(
        tmp_path, registry=registry, launchd=launchd, records=records, process=FakeProcess(alive=True)
    )

    # Act
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_reload_when_a_session_at_the_old_tree_has_no_process(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry([_live(OLD)])
    target = _target(tmp_path, registry=registry, launchd=launchd, process=FakeProcess(alive=False))

    # Act
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_keep_the_tree_when_ps_cannot_answer(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry([_live(OLD)])
    target = _target(tmp_path, registry=registry, launchd=launchd, process=FakeProcess(alive=None))

    # Act
    target.execute()

    # Assert
    assert launchd.reloads == []


def test_should_read_the_end_record_of_a_lab_agent(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    entry = make_session("lab-1-dev", Role.DEV, "s-dev", 4242, runtime_sha=OLD, status=SessionStatus.IDLE)
    record = Record.create(
        "runner",
        "session.ended",
        session_end_request_id(entry),
        session_end_fields(entry, "window-closed", False),
        NOW,
    )
    records = FakeRecords({"labs/lab-1/agents/lab-1-dev/sessions.jsonl": [record]})
    registry = FakeRegistry([entry])
    target = _target(
        tmp_path, registry=registry, launchd=launchd, records=records, process=FakeProcess(alive=True)
    )

    # Act
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_reload_when_the_restarted_lab_validator_ended_at_the_old_tree(tmp_path):
    # Arrange: a Lab App Validator held the old tree until the restart ended it.
    launchd = FakeLaunchd()
    entry = make_session(
        "lab-1-validator", Role.VALIDATOR, "s-validator", 9937, runtime_sha=OLD, status=SessionStatus.IDLE
    )
    record = Record.create(
        "runner",
        "session.ended",
        session_end_request_id(entry),
        session_end_fields(entry, "runtime-update", False),
        NOW,
    )
    records = FakeRecords({"labs/lab-1/agents/lab-1-validator/sessions.jsonl": [record]})
    registry = FakeRegistry([entry])
    target = _target(
        tmp_path, registry=registry, launchd=launchd, records=records, process=FakeProcess(alive=True)
    )

    # Act
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_wait_while_a_live_session_still_runs_the_old_tree(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry([_live(OLD)])
    target = _target(tmp_path, registry=registry, launchd=launchd)

    # Act
    target.execute()

    # Assert
    assert launchd.reloads == []


def test_should_not_reload_after_a_factory_stop(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    stop = FakeStop(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP))
    target = _target(tmp_path, launchd=launchd, stop=stop)

    # Act
    target.execute()

    # Assert
    assert launchd.reloads == []


def test_should_retry_the_reload_when_a_stop_lands_after_the_check(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    stop = SequencedStop(
        None,
        Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP),
        None,
    )
    target = _target(tmp_path, launchd=launchd, stop=stop)

    # Act
    target.execute()
    target.execute()

    # Assert
    assert len(launchd.reloads) == 2


def test_should_reload_when_a_finished_stop_record_is_left(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    stop = FakeStop(Shutdown(stopping=False, started_at=NOW, finished_at=NOW, mode=ShutdownMode.STOP))
    target = _target(tmp_path, launchd=launchd, stop=stop)

    # Act
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_reload_through_a_per_session_restart_record(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    stop = FakeStop(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.RESTART))
    target = _target(tmp_path, launchd=launchd, stop=stop)

    # Act
    target.execute()

    # Assert
    assert len(launchd.reloads) == 1


def test_should_keep_the_tree_when_the_registry_does_not_read(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    registry = FakeRegistry(error=FactoryError(ErrorCode.UNKNOWN, "sessions.json did not read"))
    target = _target(tmp_path, registry=registry, launchd=launchd)

    # Act
    target.execute()

    # Assert
    assert launchd.reloads == []


def test_should_keep_the_tree_when_the_recorded_folder_is_gone(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    home = FactoryHome(tmp_path)
    runtime = FakeRuntime(RuntimeDeploy(NEW, "d" * 64, NOW, home.runtime / NEW))
    target = _target(tmp_path, runtime=runtime, launchd=launchd)

    # Act
    target.execute()

    # Assert
    assert not (home.runtime / NEW).is_dir()
    assert launchd.reloads == []


def test_should_report_one_health_problem_when_the_reload_child_failed(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    health = FakeHealth()
    target = _target(tmp_path, launchd=launchd, health=health)
    home = FactoryHome(tmp_path)
    home.reload_file.parent.mkdir(parents=True)
    home.reload_file.write_text(f"{NEW}\n")

    # Act
    target.execute()
    target.execute()

    # Assert
    assert launchd.reloads == []
    assert list(health.problems) == [RELOAD_PROBLEM]
    assert NEW[:8] in health.problems[RELOAD_PROBLEM]


def test_should_clear_the_reload_record_and_row_when_the_runner_runs_the_deploy(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    health = FakeHealth()
    home = FactoryHome(tmp_path)
    target = _target(tmp_path, launchd=launchd, health=health, running_sha=NEW)
    home.reload_file.parent.mkdir(parents=True)
    home.reload_file.write_text(f"{NEW}\n")
    health.add(RELOAD_PROBLEM, "the runner could not reload", NOW)

    # Act
    target.execute()

    # Assert
    assert not home.reload_file.exists()
    assert health.problems == {}


def test_should_clear_a_failure_of_a_tree_that_is_no_longer_the_deploy(tmp_path):
    # Arrange
    launchd = FakeLaunchd()
    health = FakeHealth()
    home = FactoryHome(tmp_path)
    target = _target(tmp_path, launchd=launchd, health=health, running_sha=NEW)
    home.reload_file.parent.mkdir(parents=True)
    home.reload_file.write_text(f"{OLD}\n")
    health.add(RELOAD_PROBLEM, "an older failure", NOW)

    # Act
    target.execute()

    # Assert
    assert not home.reload_file.exists()
    assert health.problems == {}


def test_should_raise_cf601_and_reload_nothing_else_when_the_child_cannot_start(tmp_path):
    # Arrange
    launchd = FakeLaunchd(error=FactoryError(ErrorCode.RUNNER_UNAVAILABLE, "no fork"))
    target = _target(tmp_path, launchd=launchd)

    # Act
    act = target.execute

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
