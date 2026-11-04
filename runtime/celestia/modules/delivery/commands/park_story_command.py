from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class ParkStoryCommand(Command):
    """Park one Story: keep its worktree and end its Dev Agent session (AD-20, AD-1)."""

    story_id: str
    lab_id: str
