import os
import plistlib
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.shared.api.impl import macos_launchd_api
from celestia.shared.api.impl.macos_launchd_api import LAUNCHER, MacosLaunchdApi
from celestia.shared.domain.apis.launchd_api import LaunchdJob
from celestia.shared.domain.entities.shutdown import Shutdown, ShutdownMode
from celestia.shared.files.repositories.json_stop_repository import JsonStopRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

LABEL = "dev.celestia.acme-shop.runner"
NOW = datetime(2026, 12, 5, tzinfo=UTC)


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


def _target(tmp_path, mock_run, clock=None, spawn=None, reload_file=None, stop_file=None):
    clock = clock or FakeClock()
    return MacosLaunchdApi(
        tmp_path,
        mock_run,
        uid=501,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        spawn=spawn or FakeSpawn(),
        reload_file=reload_file,
        stop_file=stop_file,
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
        "ProgramArguments": [*LAUNCHER, "/opt/uv", "run", "--no-project", "/r/celestia/apps/runner_app.py"],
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
    assert 'launchctl bootstrap "$3" "$5"' in argv[2]
    assert argv[4:] == [
        str(os.getpid()),
        f"gui/501/{LABEL}",
        "gui/501",
        str(tmp_path / "job.plist"),
        str(tmp_path / "job.plist.previous"),
        "",
        "",
        "",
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


def _runner_job(tmp_path, sha):
    return LaunchdJob(
        LABEL,
        (
            "/opt/uv",
            "run",
            "--no-project",
            str(tmp_path / "home" / "runtime" / sha / "celestia" / "apps" / "runner_app.py"),
            "--home",
            "/h",
            "--repo",
            "acme/shop",
        ),
        Path("/h/out.log"),
        Path("/h/err.log"),
        "/opt:/usr/bin:/bin",
    )


def _fake_commands(tmp_path, new_bootstrap_fails=True):
    """A `PATH` folder whose `launchctl` records its argv and whose `sleep` returns at once."""
    folder = tmp_path / "bin"
    folder.mkdir()
    calls = tmp_path / "calls.txt"
    launchctl = folder / "launchctl"
    launchctl.write_text(
        "#!/bin/sh\n"
        f'printf "%s\\n" "$*" >> "{calls}"\n'
        'if [ "$1" = print ]; then exit 1; fi\n'
        'if [ "$1" = bootstrap ]; then\n'
        '  case "$3" in\n'
        "    *.previous) exit 0 ;;\n"
        f"    *) exit {1 if new_bootstrap_fails else 0} ;;\n"
        "  esac\n"
        "fi\n"
        "exit 0\n"
    )
    launchctl.chmod(0o755)
    (folder / "sleep").write_text("#!/bin/sh\nexit 0\n")
    (folder / "sleep").chmod(0o755)
    return folder, calls


def _run_child(argv, bin_folder):
    return subprocess.run(
        argv,
        env={"PATH": f"{bin_folder}:/usr/bin:/bin"},
        check=False,
        capture_output=True,
        text=True,
    )


def test_should_fall_back_to_the_previous_plist_and_write_the_marker_when_every_bootstrap_fails(
    tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.setattr(macos_launchd_api.os, "getpid", lambda: 999999)
    mock_spawn = FakeSpawn()
    registry = tmp_path / "registry"
    registry.mkdir()
    marker = registry / "reload.json"
    target = _target(tmp_path, FakeRun(), spawn=mock_spawn, reload_file=marker)
    target.write_plist(_runner_job(tmp_path, "a" * 40))
    plist = target.write_plist(_runner_job(tmp_path, "b" * 40))
    bin_folder, calls = _fake_commands(tmp_path, new_bootstrap_fails=True)

    # Act
    target.reload_after_exit(LABEL, plist)
    completed = _run_child(mock_spawn.calls[0][0], bin_folder)

    # Assert
    assert completed.returncode == 0
    assert marker.read_text() == "b" * 40 + "\n"
    lines = calls.read_text().splitlines()
    bootstraps = [line for line in lines if line.startswith("bootstrap")]
    assert len(bootstraps) == 6
    assert bootstraps[-1].endswith(".previous")
    assert plist.read_bytes() == plist.with_name(plist.name + ".previous").read_bytes()
    assert lines.index(bootstraps[0]) > next(
        index for index, line in enumerate(lines) if line.startswith("bootout")
    )


def test_should_skip_the_bootstrap_when_a_stop_is_recorded(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(macos_launchd_api.os, "getpid", lambda: 999999)
    stop = tmp_path / "stop.json"
    JsonStopRepository(stop).save(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP))
    mock_spawn = FakeSpawn()
    marker = tmp_path / "reload.json"
    target = _target(tmp_path, FakeRun(), spawn=mock_spawn, reload_file=marker, stop_file=stop)
    plist = target.write_plist(_runner_job(tmp_path, "b" * 40))
    bin_folder, calls = _fake_commands(tmp_path)

    # Act
    target.reload_after_exit(LABEL, plist)
    completed = _run_child(mock_spawn.calls[0][0], bin_folder)

    # Assert
    assert completed.returncode == 0
    assert not calls.exists()
    assert not marker.exists()


def test_should_bootstrap_when_the_stop_record_is_finished(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(macos_launchd_api.os, "getpid", lambda: 999999)
    stop = tmp_path / "stop.json"
    JsonStopRepository(stop).save(
        Shutdown(stopping=False, started_at=NOW, finished_at=NOW, mode=ShutdownMode.STOP)
    )
    mock_spawn = FakeSpawn()
    target = _target(
        tmp_path, FakeRun(), spawn=mock_spawn, reload_file=tmp_path / "reload.json", stop_file=stop
    )
    plist = target.write_plist(_runner_job(tmp_path, "b" * 40))
    bin_folder, calls = _fake_commands(tmp_path, new_bootstrap_fails=False)

    # Act
    target.reload_after_exit(LABEL, plist)
    completed = _run_child(mock_spawn.calls[0][0], bin_folder)

    # Assert
    assert completed.returncode == 0
    assert f"bootstrap gui/501 {plist}" in calls.read_text().splitlines()


def test_should_drop_a_stale_previous_plist_when_the_label_is_not_loaded(tmp_path):
    # Arrange
    # 113 is launchctl's "Could not find service", the only answer that means "not loaded".
    target = _target(tmp_path, FakeRun(113))
    stale = tmp_path / f"{LABEL}.plist.previous"
    stale.write_text("an old job")

    # Act
    target.write_plist(_runner_job(tmp_path, "b" * 40))

    # Assert
    assert not stale.exists()


def test_should_keep_the_previous_plist_when_launchctl_answers_an_unknown_failure(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeRun(1))
    stale = tmp_path / f"{LABEL}.plist.previous"
    stale.write_text("an old job")

    # Act
    target.write_plist(_runner_job(tmp_path, "b" * 40))

    # Assert
    assert stale.exists()


def test_should_keep_the_previous_plist_when_the_label_is_still_loaded(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeRun(0))
    stale = tmp_path / f"{LABEL}.plist.previous"
    stale.write_text("an old job")

    # Act
    target.write_plist(_runner_job(tmp_path, "b" * 40))

    # Assert
    assert stale.exists()


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (0, True),
        (113, False),
        (1, True),
    ],
    ids=["loaded", "not-found", "unknown-failure"],
)
def test_should_read_loaded_from_launchctl_print_when_status_asks(tmp_path, answer, expected):
    # Arrange
    mock_run = FakeRun(answer)
    target = _target(tmp_path, mock_run)

    # Act
    result = target.is_loaded(LABEL)

    # Assert
    assert result is expected
    assert mock_run.calls[0] == ["launchctl", "print", f"gui/501/{LABEL}"]


def test_should_read_a_loaded_job_as_loaded_when_launchctl_cannot_run(tmp_path):
    # Arrange
    # A wedged or missing launchctl is unknown, so a running Factory is never called stopped.
    target = _target(tmp_path, FakeRun(OSError("launchctl did not run")))

    # Act
    result = target.is_loaded(LABEL)

    # Assert
    assert result is True


def test_should_clear_the_marker_when_the_new_plist_bootstraps(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(macos_launchd_api.os, "getpid", lambda: 999999)
    mock_spawn = FakeSpawn()
    registry = tmp_path / "registry"
    registry.mkdir()
    marker = registry / "reload.json"
    marker.write_text("a" * 40 + "\n")
    target = _target(tmp_path, FakeRun(), spawn=mock_spawn, reload_file=marker)
    plist = target.write_plist(_runner_job(tmp_path, "b" * 40))
    bin_folder, calls = _fake_commands(tmp_path, new_bootstrap_fails=False)

    # Act
    target.reload_after_exit(LABEL, plist)
    completed = _run_child(mock_spawn.calls[0][0], bin_folder)

    # Assert
    assert completed.returncode == 0
    assert not marker.exists()
    assert [line for line in calls.read_text().splitlines() if line.startswith("bootstrap")] == [
        f"bootstrap gui/501 {plist}"
    ]


def test_should_keep_the_loaded_plist_when_a_new_one_is_written(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeRun())
    target.write_plist(_runner_job(tmp_path, "a" * 40))

    # Act
    second = target.write_plist(_runner_job(tmp_path, "b" * 40))

    # Assert
    previous = plistlib.loads(second.with_name(second.name + ".previous").read_bytes())
    assert previous["ProgramArguments"][len(LAUNCHER) + 3].endswith(f"{'a' * 40}/celestia/apps/runner_app.py")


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
