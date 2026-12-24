from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class DispatchStoryCommand(Command):
    """Start one claimed Story: its worktree, its epic context and its Dev Agent session (AD-8, AD-1)."""

    story_id: str
    lab_id: str
