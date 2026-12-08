from collections.abc import Callable
from pathlib import Path

from celestia.modules.guarding.guarding_controller import GuardingController
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.modules.guarding.usecases.answer_permission_request_usecase import (
    AnswerPermissionRequestUseCase,
)
from celestia.modules.guarding.usecases.check_session_start_usecase import CheckSessionStartUseCase
from celestia.modules.guarding.usecases.check_tool_use_usecase import CheckToolUseUseCase
from celestia.modules.guarding.usecases.note_checkpoint_due_usecase import NoteCheckpointDueUseCase
from celestia.modules.guarding.usecases.report_message_sent_usecase import ReportMessageSentUseCase
from celestia.modules.guarding.usecases.report_pre_compact_usecase import ReportPreCompactUseCase
from celestia.modules.guarding.usecases.report_stop_failure_usecase import ReportStopFailureUseCase
from celestia.modules.guarding.usecases.report_stop_usecase import ReportStopUseCase
from celestia.modules.guarding.usecases.ring_doorbell_usecase import RingDoorbellUseCase
from celestia.modules.guarding.usecases.watch_doorbell_usecase import WatchDoorbellUseCase
from celestia.modules.guarding.write_guard import WriteGuard
from celestia.shared.domain.apis.doorbell_api import DoorbellApi
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.shared.domain.apis.spool_api import SpoolApi
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)
from celestia.utils.error_codes import ErrorCode

# The events whose answer refuses a tool call; SessionStart ends a session.
TOOL_EVENTS = frozenset({"pre-tool-use"})
# The events whose answer is a `PermissionRequest` decision, not a tool-call answer: the schema requires
# `hookSpecificOutput.decision` (hook-io.schema.json `permissionDecision`).
PERMISSION_EVENTS = frozenset({"permission-request"})
# The events that only report or answer: a failure of one never blocks a tool call or a session.
REPORT_EVENTS = frozenset(
    {"cwd-changed", "file-changed", "stop", "stop-failure", "pre-compact", "post-tool-use"}
)


def controller(
    registry: RegistryRepository,
    runner: RunnerApi,
    spool: SpoolApi,
    paths: GuardPaths,
    home: FactoryHome,
    doorbell: DoorbellApi,
    branch_of: Callable[[Path], str],
    scratchpad_root: Path,
) -> GuardingController:
    """The controller of one hook process, with the stores the Role hooks read and write."""
    guard = WriteGuard(
        runner,
        spool,
        paths,
        branch_of=branch_of,
        scratchpad_root=scratchpad_root,
    )
    return GuardingController(
        CheckSessionStartUseCase(registry, runner, home),
        CheckToolUseUseCase(guard),
        AnswerPermissionRequestUseCase(guard),
        WatchDoorbellUseCase(registry, home),
        RingDoorbellUseCase(registry, doorbell),
        ReportStopFailureUseCase(runner),
        ReportPreCompactUseCase(runner),
        ReportMessageSentUseCase(runner),
        NoteCheckpointDueUseCase(JsonCompactionStateRepository(home.meter)),
        ReportStopUseCase(runner),
    )


def refused(event: str) -> HookDecisionResponse:
    """The answer when the hook cannot decide: deny the tool call, end the session, or nothing (AD-9)."""
    if event in PERMISSION_EVENTS:
        return HookDecisionResponse.permission_deny(
            f"{ErrorCode.GUARD_UNPARSEABLE.code} {ErrorCode.GUARD_UNPARSEABLE.message}"
        )
    if event in TOOL_EVENTS:
        return HookDecisionResponse.denied(ErrorCode.PROTECTED_PATH)
    if event in REPORT_EVENTS:
        return HookDecisionResponse.allow()
    return HookDecisionResponse.stopped(ErrorCode.SESSION_NOT_FACTORY)
