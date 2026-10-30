import fcntl
import os
from collections.abc import Callable
from pathlib import Path


class FlockSessionLockApi:
    """Probes `registry/locks/<session-id>.lock`, which `factory-exec` holds with `flock`."""

    def __init__(self, lock_path: Callable[[str], Path]) -> None:
        self._lock_path = lock_path

    def is_held(self, session_id: str) -> bool:
        try:
            descriptor = os.open(self._lock_path(session_id), os.O_RDONLY)
        except FileNotFoundError:
            return False
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        finally:
            # Closing the descriptor also drops a lock this probe took.
            os.close(descriptor)
        return False
