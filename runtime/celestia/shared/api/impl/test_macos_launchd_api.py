import os
import plistlib
import subprocess
from pathlib import Path

import pytest

from celestia.shared.api.impl.macos_launchd_api import MacosLaunchdApi
from celestia.shared.domain.apis.launchd_api import LaunchdJob
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

LABEL = "dev.celestia.acme-shop.runner"


class FakeRun:
    """Answers each launchctl call with the next return code (or raises it) and records the argv."""

    def __init__(self, *return_codes):
        self.return_codes = list(return_codes)
        self.calls = []

    def __call__(self, argv, **options):
        self.calls.append(argv)
        answer = self.return_codes.pop(0) if self.return_codes else 0
        if isinstance(answer, BaseException):
            raise answer
        return subprocess.CompletedProcess(argv, answer, "", "Bootstrap failed: 5")


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeSpawn:
    """Records each `Popen` and answers a plain object; `error` is raised instead."""

    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def __call__(self, argv, **options):
        self.calls.append((argv, options))
        if self.error is not None:
            raise self.error
        return object()


def _target(tmp_path, mock_run, clock=None, spawn=None):
    clock = clock or FakeClock()
    return MacosLaunchdApi(
        tmp_path,
        mock_run,
        uid=501,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        spawn=spawn or FakeSpawn(),
    )


def test_should_write_keep_alive_job_with_logs_when_plist_is_written(tmp_path):
    # Arrange
    job = LaunchdJob(
        LABEL,
        ("/opt/uv", "run", "--no-project", "/r/celestia/apps/runner_app.py"),
        Path("/h/logs/runner.out.log"),
        Path("/h/logs/runner.err.log"),
        "/opt:/usr/bin:/bin",
    )
    target = _target(tmp_path / "LaunchAgents", FakeRun())

    # Act
    plist = target.write_plist(job)

    # Assert
    assert plist == tmp_path / "LaunchAgents" / f"{LABEL}.plist"
    assert plistlib.loads(plist.read_bytes()) == {
        "Label": LABEL,
        "ProgramArguments": ["/opt/uv", "run", "--no-project", "/r/celestia/apps/runner_app.py"],
        "KeepAlive": True,
        "RunAtLoad": True,
        "StandardOutPath": "/h/logs/runner.out.log",
        "StandardErrorPath": "/h/logs/runner.err.log",
        "EnvironmentVariables": {"PATH": "/opt:/usr/bin:/bin"},
    }


def test_should_merge_the_extra_environment_when_the_job_carries_one(tmp_path):
    # Arrange
    job = LaunchdJob(
        LABEL,
        ("/opt/uv", "run"),
        Path("/h/out.log"),
        Path("/h/err.log"),
        "/opt:/usr/bin:/bin",
        environment=(("SSL_CERT_FILE", "/etc/ssl/cert.pem"),),
    )
    target = _target(tmp_path / "LaunchAgents", FakeRun())

    # Act
    plist = target.write_plist(job)

    # Assert
    assert plistlib.loads(plist.read_bytes())["EnvironmentVariables"] == {
        "PATH": "/opt:/usr/bin:/bin",
        "SSL_CERT_FILE": "/etc/ssl/cert.pem",
    }


def test_should_leave_one_detached_child_to_reload_after_the_runner_exits(tmp_path):
    # Arrange
    mock_run, mock_spawn = FakeRun(), FakeSpawn()
    target = _target(tmp_path, mock_run, spawn=mock_spawn)

    # Act
    target.reload_after_exit(LABEL, tmp_path / "job.plist")

    # Assert
    assert mock_run.calls == []
    [(argv, options)] = mock_spawn.calls
    assert argv[:2] == ["/bin/sh", "-c"]
    assert 'kill -TERM "$1"' in argv[2]
    assert "kill -0" in argv[2]
    assert 'launchctl bootout "$2"' in argv[2]
    assert "launchctl print" in argv[2]
    assert 'launchctl bootstrap "$3" "$4"' in argv[2]
    assert argv[4:] == [
        str(os.getpid()),
        f"gui/501/{LABEL}",
        "gui/501",
        str(tmp_path / "job.plist"),
    ]
    assert options["start_new_session"] is True


def test_should_refuse_cf601_when_the_reload_child_cannot_start(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeRun(), spawn=FakeSpawn(error=OSError("no fork")))

    # Act
    act = lambda: target.reload_after_exit(LABEL, tmp_path / "job.plist")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert "will not reload" in raised.value.message


def test_should_boot_out_wait_until_unloaded_then_bootstrap_when_job_is_restarted(tmp_path):
    # Arrange
    mock_run = FakeRun(0, 0, 113, 0)
    target = _target(tmp_path, mock_run)

    # Act
    target.restart(LABEL, tmp_path / "job.plist")

    # Assert
    assert mock_run.calls == [
        ["launchctl", "bootout", f"gui/501/{LABEL}"],
        ["launchctl", "print", f"gui/501/{LABEL}"],
        ["launchctl", "print", f"gui/501/{LABEL}"],
        ["launchctl", "bootstrap", "gui/501", str(tmp_path / "job.plist")],
    ]


@pytest.mark.parametrize(
    ("return_codes", "reason"),
    [
        ((3, 113, 5), "Bootstrap failed: 5"),
        ((0, *[0] * 100), "did not unload the old Factory runner within 5 s"),
        ((subprocess.TimeoutExpired(["launchctl"], 30),), "launchctl bootout did not run"),
        ((3, 113, FileNotFoundError("launchctl")), "launchctl bootstrap did not run"),
    ],
)
def test_should_raise_cf601_with_reason_when_restart_fails(tmp_path, return_codes, reason):
    # Arrange
    target = _target(tmp_path, FakeRun(*return_codes))

    # Act
    act = lambda: target.restart(LABEL, tmp_path / "job.plist")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert reason in raised.value.message


def test_should_boot_out_and_wait_until_unloaded_when_the_job_is_stopped(tmp_path):
    # Arrange
    mock_run = FakeRun(0, 0, 113)
    target = _target(tmp_path, mock_run)

    # Act
    target.bootout(LABEL)

    # Assert
    assert mock_run.calls == [
        ["launchctl", "bootout", f"gui/501/{LABEL}"],
        ["launchctl", "print", f"gui/501/{LABEL}"],
        ["launchctl", "print", f"gui/501/{LABEL}"],
    ]


@pytest.mark.parametrize(
    ("return_codes", "reason"),
    [
        ((3,), "launchd did not unload the Factory runner: Bootstrap failed: 5"),
        ((0, *[0] * 100), "did not unload the old Factory runner within 5 s"),
        ((subprocess.TimeoutExpired(["launchctl"], 30),), "launchctl bootout did not run"),
    ],
)
def test_should_raise_cf601_with_reason_when_the_bootout_fails(tmp_path, return_codes, reason):
    # Arrange
    target = _target(tmp_path, FakeRun(*return_codes))

    # Act
    act = lambda: target.bootout(LABEL)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert reason in raised.value.message
