from typing import TYPE_CHECKING

from celestia.modules.delivery.commands.park_story_command import ParkStoryCommand

if TYPE_CHECKING:
    from celestia.modules.delivery.usecases.park_story_usecase import ParkStoryUseCase


class ParkStoryHandler:
    """Park a Story: keep its worktree and end its Dev Agent session (AD-20, AD-1)."""

    command_type = ParkStoryCommand

    def __init__(self, park: ParkStoryUseCase) -> None:
        self._park = park

    def execute(self, command: ParkStoryCommand) -> None:
        self._park.execute(command)
