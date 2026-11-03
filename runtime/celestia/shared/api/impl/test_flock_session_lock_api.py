import fcntl
import os

import pytest

from celestia.shared.api.impl.flock_session_lock_api import FlockSessionLockApi


def test_should_report_held_when_another_descriptor_holds_the_lock(tmp_path):
    # Arrange
    lock = tmp_path / "s-1.lock"
    holder = os.open(lock, os.O_RDWR | os.O_CREAT)
    fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
    target = FlockSessionLockApi(lambda session_id: tmp_path / f"{session_id}.lock")

    # Act
    result = target.is_held("s-1")

    # Assert
    os.close(holder)
    assert result is True


def test_should_report_free_and_release_the_probe_when_no_process_holds_the_lock(tmp_path):
    # Arrange
    (tmp_path / "s-1.lock").touch()
    target = FlockSessionLockApi(lambda session_id: tmp_path / f"{session_id}.lock")

    # Act
    result = [target.is_held("s-1"), target.is_held("s-1"), target.is_held("s-2")]

    # Assert
    assert result == [False, False, False]


def test_should_raise_when_the_lock_path_is_not_a_file(tmp_path):
    # Arrange
    (tmp_path / "s-1.lock").mkdir()
    target = FlockSessionLockApi(lambda session_id: tmp_path / f"{session_id}.lock")

    # Act
    act = lambda: target.is_held("s-1")

    # Assert
    with pytest.raises(OSError):
        act()


def test_should_raise_when_the_lock_file_refuses_to_open(tmp_path):
    # Arrange
    lock = tmp_path / "s-1.lock"
    lock.touch()
    lock.chmod(0o000)
    target = FlockSessionLockApi(lambda session_id: tmp_path / f"{session_id}.lock")

    # Act
    act = lambda: target.is_held("s-1")

    # Assert
    try:
        with pytest.raises(PermissionError):
            act()
    finally:
        lock.chmod(0o600)
