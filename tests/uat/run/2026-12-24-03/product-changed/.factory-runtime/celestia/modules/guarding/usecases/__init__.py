from celestia.modules.guarding.usecases.answer_permission_request_usecase import (
    AnswerPermissionRequestUseCase,
)
from celestia.modules.guarding.usecases.check_session_start_usecase import CheckSessionStartUseCase
from celestia.modules.guarding.usecases.check_tool_use_usecase import CheckToolUseUseCase
from celestia.modules.guarding.usecases.ring_doorbell_usecase import RingDoorbellUseCase
from celestia.modules.guarding.usecases.watch_doorbell_usecase import WatchDoorbellUseCase

USE_CASES = [
    CheckSessionStartUseCase,
    CheckToolUseUseCase,
    AnswerPermissionRequestUseCase,
    WatchDoorbellUseCase,
    RingDoorbellUseCase,
]
