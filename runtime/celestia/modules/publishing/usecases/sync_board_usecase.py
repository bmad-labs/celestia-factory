import logging

from celestia.modules.publishing.commands.sync_board_command import SyncBoardCommand
from celestia.modules.publishing.models.responses.publish_response import PublishResponse
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.constants.requests import REQUESTS_LOG
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.board import (
    BOARD,
    BOARD_PROBLEM,
    board_is_behind,
    board_owner_of,
    cache_synced_at,
    last_plan_merge,
)

logger = logging.getLogger(__name__)


class SyncBoardUseCase:
    """Timer `loop`: hand the board a sync when it is behind the last Plan merge (AD-11, FR-6).

    The merge path never sends it: a board write runs about one per second, and a Plan merge has to
    answer inside the runner's answer timeout. A sync that failed leaves `synced_at` where it was, so
    the next loop sends the command again.
    """

    def __init__(
        self,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        health: HealthProblemRepository,
        bus: CommandBus,
    ) -> None:
        self._records = records
        self._snapshots = snapshots
        self._config = config
        self._health = health
        self._bus = bus

    def execute(self) -> PublishResponse:
        """`board-off` when the product runs without a board: no sync, no call, no health row (RD-13)."""
        settings = self._config.load().factory
        if settings.board_project_number == 0:
            self._health.remove(BOARD_PROBLEM)
            return PublishResponse("board-off")
        owner = board_owner_of(settings.board_owner, settings.user_github_login)
        synced_at = cache_synced_at(self._snapshots.read(BOARD), owner, settings.board_project_number)
        if not board_is_behind(synced_at, last_plan_merge(self._records.records(REQUESTS_LOG))):
            return PublishResponse("board-current")
        logger.info("the board is behind the last Plan merge; syncing it")
        self._bus.execute(SyncBoardCommand())
        return PublishResponse("board-synced")
