from typing import Protocol

from celestia.shared.domain.entities.compaction_state import CompactionState


class CompactionStateRepository(Protocol):
    """`meter/<session_id>.state.json`: one session's compaction step (D23).

    The runner writes it (`CompactSessionUseCase`, `RegisterSessionStartUseCase`) and both the runner and
    the `PostToolUse` hook read it; `reading` writes the one transition its served read proves.
    """

    def read(self, session_id: str) -> CompactionState | None:
        """The state of this session, or None when it never had one or its file does not read."""
        ...

    def save(self, state: CompactionState) -> None:
        """Replace this session's file whole: a reader sees the old or the new state."""
        ...
