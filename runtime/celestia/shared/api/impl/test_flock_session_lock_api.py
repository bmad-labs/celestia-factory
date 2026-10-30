import fcntl
import os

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
