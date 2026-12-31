from typing import Any

from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.models.requests.review_blueprint_request import ReviewBlueprintRequest
from celestia.modules.delivery.usecases.announce_release_usecase import AnnounceReleaseUseCase
from celestia.modules.delivery.usecases.announce_setup_ready_usecase import AnnounceSetupReadyUseCase
from celestia.modules.delivery.usecases.execute_request_usecase import BOARD_STATUS, ExecuteRequestUseCase
from celestia.modules.delivery.usecases.grade_readiness_usecase import GradeReadinessUseCase
from celestia.modules.delivery.usecases.read_build_result_usecase import ReadBuildResultUseCase
from celestia.modules.delivery.usecases.reconcile_runs_usecase import ReconcileRunsUseCase
from celestia.modules.delivery.usecases.refresh_worktrees_usecase import RefreshWorktreesUseCase
from celestia.modules.delivery.usecases.report_changes_usecase import ReportChangesUseCase
from celestia.modules.delivery.usecases.review_blueprint_usecase import ReviewBlueprintUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response


class DeliveryController:
    """JSON-RPC `agent.request`, `agent.board.status`, `agent.blueprint.review` and `hook.stop`; timers `loop`."""

    def __init__(
        self,
        execute_request: ExecuteRequestUseCase,
        reconcile_runs: ReconcileRunsUseCase,
        read_build_result: ReadBuildResultUseCase,
        refresh_worktrees: RefreshWorktreesUseCase,
        grade_readiness: GradeReadinessUseCase,
        announce_release: AnnounceReleaseUseCase,
        announce_setup_ready: AnnounceSetupReadyUseCase,
        report_changes: ReportChangesUseCase,
        review_blueprint: ReviewBlueprintUseCase,
    ) -> None:
        self._execute_request = execute_request
        self._reconcile_runs = reconcile_runs
        self._read_build_result = read_build_result
        self._refresh_worktrees = refresh_worktrees
        self._grade_readiness = grade_readiness
        self._announce_release = announce_release
        self._announce_setup_ready = announce_setup_ready
        self._report_changes = report_changes
        self._review_blueprint = review_blueprint

    def agent_request(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._execute_request.execute(ExecuteRequestRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_board_status(self, caller: Caller, params: dict[str, Any]) -> Response:
        """One Story's board column; the request carries the action, so the use case writes one record."""
        request = ExecuteRequestRequest.from_params({**params, "action": BOARD_STATUS}, caller)
        presenter = self._execute_request.execute(request)
        return Response.ok(presenter.message, presenter.to_data())

    def agent_blueprint_review(self, caller: Caller, params: dict[str, Any]) -> Response:
        """The Operations Director's review of one Blueprint change at one PR SHA (D34)."""
        presenter = self._review_blueprint.execute(ReviewBlueprintRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def hook_stop(self, caller: Caller, params: dict[str, Any]) -> Response:
        """A Dev Agent's turn ended; the answer is empty, because its records carry the result."""
        session_id = params.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "hook.stop: the input names no session_id")
        presenter = self._read_build_result.execute(session_id)
        return Response.ok("Done", presenter.to_data())

    def build_result(self) -> None:
        """Read every `building` Story and every `claimed` Story whose Dev is live; prove its PR and
        retry a lost `story-end`."""
        self._read_build_result.execute_loop()

    def setup_ready(self) -> None:
        """Assign and announce every validated Setup PR whose head still waits for the User (FR-27)."""
        self._announce_setup_ready.execute_loop()

    def changes(self) -> None:
        """Show each change merged without the User, and each Blueprint Change PR the User merged (D32)."""
        self._report_changes.execute()

    def worktrees(self) -> None:
        """Refresh `worktrees.json` from git; it runs first, and also while the Factory is paused."""
        self._refresh_worktrees.execute()

    def loop(self) -> None:
        """Re-dispatch a `claimed` or `building` Story whose Dev Agent session is gone."""
        self._reconcile_runs.execute()

    def readiness(self) -> None:
        """Grade the fetched `origin/staging` tip after a merge (FR-32)."""
        self._grade_readiness.execute_loop()

    def release(self) -> None:
        """Announce every work unit whose Stories are all done on the fetched `staging` (FR-13)."""
        self._announce_release.execute_loop()
