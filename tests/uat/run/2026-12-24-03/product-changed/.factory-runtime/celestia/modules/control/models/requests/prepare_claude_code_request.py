from dataclasses import dataclass


@dataclass(frozen=True)
class PrepareClaudeCodeRequest:
    """`control.start` prepares the pinned Claude Code before it launches anything; it takes no field."""
