from typing import TYPE_CHECKING

from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand

if TYPE_CHECKING:
    from celestia.modules.metering.usecases.record_run_cost_usecase import RecordRunCostUseCase


class RecordRunCostHandler:
    """Take the Story's `cost.reading` after a run-state move (Story 7.1, AD-13)."""

    command_type = RecordRunCostCommand

    def __init__(self, record: RecordRunCostUseCase) -> None:
        self._record = record

    def execute(self, command: RecordRunCostCommand) -> None:
        self._record.execute(command)
