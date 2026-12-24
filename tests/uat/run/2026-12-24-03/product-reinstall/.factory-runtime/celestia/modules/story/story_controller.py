from typing import Any

from celestia.modules.story.models.requests.holdout_result_request import HoldoutResultRequest
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.models.requests.submit_verdict_request import SubmitVerdictRequest
from celestia.modules.story.usecases.list_worktrees_usecase import ListWorktreesUseCase
from celestia.modules.story.usecases.record_holdout_result_usecase import RecordHoldoutResultUseCase
from celestia.modules.story.usecases.set_run_state_usecase import SetRunStateUseCase
from celestia.modules.story.usecases.submit_verdict_usecase import SubmitVerdictUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class StoryController:
    """JSON-RPC `agent.run.set`, `agent.holdout.result`, `agent.review.verdict` and `agent.worktree.list`:
    a Story's run, its holdout results, its verdict and the Lab worktrees a shared Agent reads (AD-11,
    `modules.md`)."""

    def __init__(
        self,
        set_run_state: SetRunStateUseCase,
        record_holdout_result: RecordHoldoutResultUseCase,
        submit_verdict: SubmitVerdictUseCase,
        list_worktrees: ListWorktreesUseCase,
    ) -> None:
        self._set_run_state = set_run_state
        self._record_holdout_result = record_holdout_result
        self._submit_verdict = submit_verdict
        self._list_worktrees = list_worktrees

    def run_set(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._set_run_state.execute(SetRunStateRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def holdout_result(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._record_holdout_result.execute(HoldoutResultRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def review_verdict(self, caller: Caller, params: dict[str, Any]) -> Response:
        """One verdict of one PR SHA; the citations and the summary line come before any GitHub call."""
        presenter = self._submit_verdict.execute(SubmitVerdictRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def worktree_list(self, caller: Caller, params: dict[str, Any]) -> Response:
        """The Lab worktrees `worktrees.json` holds; the schema check and `CF201` come before this (D4)."""
        presenter = self._list_worktrees.execute(params.get("lab_id"))
        return Response.ok(presenter.message, presenter.to_data())
