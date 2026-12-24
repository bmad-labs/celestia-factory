import fcntl
import os
import stat
from collections.abc import Callable
from pathlib import Path


class FlockSessionLockApi:
    """Probes `registry/locks/<session-id>.lock`, which `factory-exec` holds with `flock`."""

    def __init__(self, lock_path: Callable[[str], Path]) -> None:
        self._lock_path = lock_path

    def is_held(self, session_id: str) -> bool:
        """True while a `factory-exec` process holds the lock; a lock this probe cannot read raises.

        The caller decides what an unknown answer means: `start` refuses loudly, and a replay that must
        never launch twice reads it as held.
        """
        try:
            descriptor = os.open(self._lock_path(session_id), os.O_RDONLY)
        except FileNotFoundError:
            # No file means no process ever took the lock of this session id.
            return False
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            os.close(descriptor)
            raise OSError(f"{self._lock_path(session_id)} is not a regular lock file")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        finally:
            # Closing the descriptor also drops a lock this probe took.
            os.close(descriptor)
        return False
