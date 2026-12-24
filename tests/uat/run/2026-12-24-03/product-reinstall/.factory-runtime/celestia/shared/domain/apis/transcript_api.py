from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class SubagentUsage:
    """One subagent a session started: the prompt that set its task and the input it read."""

    prompt: str
    input_tokens: int


class TranscriptApi(Protocol):
    """The subagent transcripts of one Claude Code session (AD-13, FR-23).

    The Review Lead reviews every Story from one long-lived session, so its subagent transcripts are
    the only place that says which review spent the money.
    """

    def subagents(self, transcript: Path) -> tuple[SubagentUsage, ...]:
        """Every subagent of one session transcript, oldest first; a session with none answers ().

        Raises `OSError` when a subagent file exists and cannot be read: the caller then splits an
        overlapping window equally instead of guessing which review spent it.
        """
        ...

    def running_subagents(self, transcript: Path) -> int:
        """How many subagent calls the transcript's tail starts and never sees end.

        Raises `OSError` when the file exists and cannot be read; the caller prints `0 sub`.
        """
        ...
