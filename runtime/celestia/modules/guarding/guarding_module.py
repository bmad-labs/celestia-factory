from celestia.modules.guarding.guarding_controller import GuardingController
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.modules.guarding.usecases.check_session_start_usecase import CheckSessionStartUseCase
from celestia.modules.guarding.usecases.check_tool_use_usecase import CheckToolUseUseCase
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.shared.domain.apis.spool_api import SpoolApi
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.utils.error_codes import ErrorCode

# The events whose answer refuses a tool call; every other event ends a session.
TOOL_EVENTS = frozenset({"pre-tool-use"})


def controller(
    registry: RegistryRepository,
    runner: RunnerApi,
    spool: SpoolApi,
    paths: GuardPaths,
) -> GuardingController:
    """The controller of one hook process, with the stores the two Role hooks read and write."""
    return GuardingController(
        CheckSessionStartUseCase(registry),
        CheckToolUseUseCase(runner, spool, paths),
    )


def refused(event: str) -> HookDecisionResponse:
    """The answer when the hook cannot decide: deny the tool call, or end the session (AD-9)."""
    if event in TOOL_EVENTS:
        return HookDecisionResponse.denied(ErrorCode.PROTECTED_PATH)
    return HookDecisionResponse.stopped(ErrorCode.SESSION_NOT_FACTORY)
