from typing import Protocol


class SessionLockApi(Protocol):
    def is_held(self, session_id: str) -> bool:
        """True while a `factory-exec` process holds the lock of this session id (AD-1).

        A lock file that exists but cannot be read raises `OSError`: the caller decides whether an
        unknown answer refuses a start or counts as held.
        """
        ...
