from typing import Protocol


class DoorbellApi(Protocol):
    """`registry/doorbell/<fixed id>.bell`: the wake line a session's `FileChanged` hook reads (AD-12)."""

    def ring(self, agent_id: str, line: str) -> None:
        """Append one line to the Agent's bell, so its hook wakes the idle session."""
        ...

    def last_line(self, agent_id: str) -> str | None:
        """The last line of the Agent's bell, or None when it has no bell or an empty one."""
        ...
