from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.story.models.presenters.holdout_result_presenter import HoldoutResultPresenter
from celestia.modules.story.models.requests.holdout_result_request import (
    STORY_TARGET,
    HoldoutResultRequest,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import lab_of, record_source
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

HOLDOUTS = "holdouts"
STAGING_HOLDOUTS = "staging-holdouts"
RUN_STATE = "run-state"
HOLDOUT_RESULT = "holdout.result"


class RecordHoldoutResultUseCase:
    """`agent.holdout.result`: one Holdout Scenario run on one SHA (AD-10, AD-11, `modules.md:284`).

    The record holds `{target, scenario_id or criterion, sha, result}` and, for a Story run, `story_id`:
    ids and one result, never Scenario text, which the schema has no field for. A Story no Holdout
    Scenario covers records each proven acceptance criterion instead. A Story run appends to that Story's
    `runs/<id>/holdouts.jsonl`, and a `staging` run to `grades/staging-holdouts.jsonl`, which the Readiness
    Grade reads (AD-20 `:523`). The store answers a repeated `request_id` with the first record and refuses
    the same id with other fields as `CF104`, so a retry after a cut call writes nothing twice.

    A Story result belongs to a Story this Validator's Lab holds (AD-11). The Lab is checked on every
    call, including a re-run after `fail → claimed → building`; the run's state is not, because a
    Validator records its result after the run has left `validating`.

    The Role is not checked here: `may_call` refuses a Role the catalog omits with `CF201` before the
    handler lookup (D4).
    """

    def __init__(
        self, records: RecordRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: HoldoutResultRequest) -> HoldoutResultPresenter:
        path = self._path(request)
        asked = Record.create(
            request.agent_id,
            HOLDOUT_RESULT,
            request.request_id,
            _fields(request),
            self._now(),
        )
        earlier = self._records.find_by_request_id(path, request.request_id)
        if earlier is not None:
            return self._answer_again(earlier, asked)
        self._check_story(request)
        record = self._records.append(path, asked)
        return HoldoutResultPresenter(record.id)

    def _path(self, request: HoldoutResultRequest) -> str:
        """The one log this result belongs in, by the run it is about; a name the catalog lacks is `CF102`."""
        source = HOLDOUTS if request.target == STORY_TARGET else STAGING_HOLDOUTS
        path = record_source(source, story_id=request.story_id)
        if path is None:
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                f"{source}: the record catalog holds no file for this result; the Factory needs a restart",
            )
        return path

    def _check_story(self, request: HoldoutResultRequest) -> None:
        """The Story is this Lab's; a `staging` result names no Story, so it reads no run.

        The state is not checked: a Validator records its result after the run left `validating`, and a
        re-run after `fail → claimed → building` is legitimate. Ownership still is, so a result for
        another Lab's Story changes nothing.
        """
        if request.target != STORY_TARGET:
            return
        run_path = record_source(RUN_STATE, story_id=request.story_id)
        records = self._records.records(run_path) if run_path is not None else []
        run = Run.from_records(records)
        lab = lab_of(request.agent_id)
        if run.lab_id is None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"story_id: Story {request.story_id} is not held by a Lab; take it with `celestia run set` "
                "`to: validating` first",
            )
        if run.lab_id != lab:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"story_id: Story {request.story_id} is held by {run.lab_id}, not {lab}; that Lab's App "
                "Validator records its result",
            )

    def _answer_again(self, earlier: Record, asked: Record) -> HoldoutResultPresenter:
        """The first record of this request id; the same id with other input is `CF104`."""
        if not earlier.same_content(asked):
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"request_id: {asked.request_id} was used with other input; use a new request id",
            )
        return HoldoutResultPresenter(earlier.id)


def _fields(request: HoldoutResultRequest) -> dict[str, Any]:
    """The record's fields, with exactly one of `scenario_id` and `criterion` as the proven fact."""
    fields: dict[str, Any] = {
        "target": request.target,
        "sha": request.sha,
        "result": request.result,
    }
    key = "scenario_id" if request.scenario_id is not None else "criterion"
    fields[key] = request.scenario_id if request.scenario_id is not None else request.criterion
    if request.story_id is not None:
        fields["story_id"] = request.story_id
    return fields
