import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from celestia.apps.factory_exec import main
from celestia.shared.api.impl.flock_session_lock_api import FlockSessionLockApi
from celestia.shared.domain.types.factory_home import FactoryHome

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
SCRIPT = Path(__file__).resolve().parent / "factory_exec.py"


class FakeExecve:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def __call__(self, path, argv, environment):
        self.calls.append((path, argv, environment))
        if self.error is not None:
            raise self.error


def _env_file(tmp_path, environment) -> Path:
    path = tmp_path / "s.env"
    path.write_text(json.dumps(environment))
    return path


def test_should_lock_delete_the_env_file_and_exec_with_its_env_over_the_own_when_the_lock_is_free(tmp_path):
    # Arrange
    env_file = _env_file(tmp_path, {"FACTORY_HOME": str(tmp_path), "PATH": "/h/bin:/usr/bin"})
    own = {"TERM": "tmux-256color", "PATH": "/usr/bin", "SSH_AUTH_SOCK": "/tmp/agent", "ACME_KEY": "made-up"}
    mock_execve = FakeExecve()

    # Act
    result = main([SESSION, str(env_file), "--", "/tools/claude", "--session-id", SESSION], own, mock_execve)

    # Assert
    assert result == 0
    assert mock_execve.calls == [
        (
            "/tools/claude",
            ["/tools/claude", "--session-id", SESSION],
            {"TERM": "tmux-256color", "PATH": "/h/bin:/usr/bin", "FACTORY_HOME": str(tmp_path)},
        )
    ]
    assert not env_file.exists()
    assert FlockSessionLockApi(FactoryHome(tmp_path).session_lock).is_held(SESSION)


def test_should_refuse_with_exit_3_and_exec_nothing_when_another_process_holds_the_lock(tmp_path, capsys):
    # Arrange
    lock = FactoryHome(tmp_path).session_lock(SESSION)
    lock.parent.mkdir(parents=True)
    holder = os.open(lock, os.O_RDWR | os.O_CREAT)
    fcntl.flock(holder, fcntl.LOCK_EX)
    env_file = _env_file(tmp_path, {"FACTORY_HOME": str(tmp_path)})
    mock_execve = FakeExecve()

    # Act
    result = main([SESSION, str(env_file), "--", "/tools/claude"], {}, mock_execve)

    # Assert
    os.close(holder)
    assert result == 3
    assert mock_execve.calls == []
    assert capsys.readouterr().err == f"CF602 a live process already holds session {SESSION}\n"


def test_should_exit_2_with_the_reason_when_the_command_cannot_run(tmp_path, capsys):
    # Arrange
    env_file = _env_file(tmp_path, {"FACTORY_HOME": str(tmp_path)})
    mock_execve = FakeExecve(FileNotFoundError(2, "No such file or directory"))

    # Act
    result = main([SESSION, str(env_file), "--", "/tools/claude"], {}, mock_execve)

    # Assert
    assert result == 2
    assert capsys.readouterr().err.startswith("factory-exec: cannot run /tools/claude:")


@pytest.mark.parametrize(
    ("argv", "content"),
    [
        ([SESSION, "ENV", "--"], {"FACTORY_HOME": "/h"}),
        ([SESSION, "ENV", "x", "claude"], {"FACTORY_HOME": "/h"}),
        (["../../etc", "ENV", "--", "claude"], {"FACTORY_HOME": "/h"}),
        ([SESSION, "ENV", "--", "claude"], {}),
        ([SESSION, "ENV", "--", "claude"], None),
    ],
    ids=["no-command", "no-separator", "bad-id", "no-home", "no-file"],
)
def test_should_exit_2_and_exec_nothing_when_the_arguments_are_wrong(tmp_path, argv, content):
    # Arrange
    env_file = tmp_path / "s.env"
    if content is not None:
        env_file.write_text(json.dumps(content))
    arguments = [str(env_file) if word == "ENV" else word for word in argv]
    mock_execve = FakeExecve()

    # Act
    result = main(arguments, {}, mock_execve)

    # Assert
    assert result == 2
    assert mock_execve.calls == []


def test_should_hold_the_lock_while_the_command_runs_when_run_as_a_script(tmp_path):
    # Arrange
    env_file = _env_file(tmp_path, {"FACTORY_HOME": str(tmp_path)})
    locks = FlockSessionLockApi(FactoryHome(tmp_path).session_lock)

    # Act
    process = subprocess.Popen([sys.executable, str(SCRIPT), SESSION, str(env_file), "--", "/bin/sleep", "2"])
    deadline = time.monotonic() + 5
    while not locks.is_held(SESSION) and time.monotonic() < deadline and process.poll() is None:
        time.sleep(0.01)
    held = locks.is_held(SESSION)
    process.kill()
    process.wait()

    # Assert
    assert held is True
    assert not env_file.exists()


def test_should_exit_2_when_run_as_a_script_with_bad_arguments():
    # Arrange
    argv = [sys.executable, str(SCRIPT), "nope"]

    # Act
    completed = subprocess.run(argv, capture_output=True, text=True, timeout=10, check=False)

    # Assert
    assert completed.returncode == 2
    assert completed.stderr.startswith("usage: factory-exec")
