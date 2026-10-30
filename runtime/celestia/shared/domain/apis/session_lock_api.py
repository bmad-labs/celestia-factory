from typing import Protocol


class SessionLockApi(Protocol):
    def is_held(self, session_id: str) -> bool:
        """True while a `factory-exec` process holds the lock of this session id (AD-1)."""
        ...
