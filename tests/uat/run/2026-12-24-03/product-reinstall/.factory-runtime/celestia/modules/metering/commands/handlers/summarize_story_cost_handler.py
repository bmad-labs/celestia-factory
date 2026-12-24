from typing import TYPE_CHECKING

from celestia.modules.metering.commands.summarize_story_cost_command import SummarizeStoryCostCommand

if TYPE_CHECKING:
    from celestia.modules.metering.usecases.summarize_story_cost_usecase import (
        SummarizeStoryCostUseCase,
    )


class SummarizeStoryCostHandler:
    """Write the merged Story's `cost.summary` (Story 7.1, AD-13)."""

    command_type = SummarizeStoryCostCommand

    def __init__(self, summarize: SummarizeStoryCostUseCase) -> None:
        self._summarize = summarize

    def execute(self, command: SummarizeStoryCostCommand) -> None:
        self._summarize.execute(command)
