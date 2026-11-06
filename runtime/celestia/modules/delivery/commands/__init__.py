from celestia.modules.delivery.commands.handlers.announce_retro_handler import AnnounceRetroHandler
from celestia.modules.delivery.commands.handlers.dispatch_story_handler import DispatchStoryHandler
from celestia.modules.delivery.commands.handlers.grade_readiness_handler import GradeReadinessHandler
from celestia.modules.delivery.commands.handlers.park_story_handler import ParkStoryHandler
from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler

COMMAND_HANDLERS = [
    SyncStagingHandler,
    GradeReadinessHandler,
    DispatchStoryHandler,
    ParkStoryHandler,
    AnnounceRetroHandler,
]
