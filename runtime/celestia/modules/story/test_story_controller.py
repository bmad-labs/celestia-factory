import pytest

from celestia.modules.story.models.presenters.holdout_result_presenter import HoldoutResultPresenter
from celestia.modules.story.models.presenters.run_state_presenter import RunStatePresenter
from celestia.modules.story.models.presenters.verdict_presenter import VerdictPresenter
from celestia.modules.story.models.presenters.worktree_list_presenter import WorktreeListPresenter
from celestia.modules.story.models.requests.holdout_result_request import HoldoutResultRequest
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.models.requests.submit_verdict_request import SubmitVerdictRequest
from celestia.modules.story.story_controller import StoryController
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")
PARAMS = {
    "request_id": "delivery-manager:run:4-2:claimed:1",
    "story_id": "4-2",
    "to": "claimed",
    "lab_id": "lab-1",
}
RECORD = "0199a6f0-0400-7000-8000-000000000400"
HOLDOUT = "0199a6f0-0470-7000-8000-000000000470"
VERDICT_PATH = "reviews/42/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345.json"
REVIEW_URL = "https://github.com/acme/shop/pull/42#pullrequestreview-1000"
VERDICT_PARAMS = {
    "request_id": "review-lead:verdict:42:3f9a1c2b7d4e",
    "story_id": "4-2",
    "pr": 42,
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "verdict": "approve",
    "summary": "Approve.",
    "findings": [],
}
HOLDOUT_PARAMS = {
    "request_id": "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e",
    "target": "story",
    "story_id": "4-7",
    "scenario_id": "HS-07",
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "result": "pass",
}


class StubSetRunState:
    """The use case as the controller sees it: one call in, the presenter it was built with out."""

    def __init__(self, presenter: RunStatePresenter | None = None) -> None:
        self.presenter = presenter or RunStatePresenter(RECORD, None, "claimed")
        self.requests: list[SetRunStateRequest] = []

    def execute(self, request: SetRunStateRequest) -> RunStatePresenter:
        self.requests.append(request)
        return self.presenter


class StubRecordHoldoutResult:
    """The holdout use case as the controller sees it: one call in, one `record_id` out."""

    def __init__(self) -> None:
        self.requests: list[HoldoutResultRequest] = []

    def execute(self, request: HoldoutResultRequest) -> HoldoutResultPresenter:
        self.requests.append(request)
        return HoldoutResultPresenter(HOLDOUT)


class StubListWorktrees:
    """The list use case as the controller sees it: the lab it was asked for, and the entries it answers."""

    def __init__(self, worktrees: list | None = None) -> None:
        self.worktrees = worktrees if worktrees is not None else []
        self.labs: list[str | None] = []

    def execute(self, lab_id=None) -> WorktreeListPresenter:
        self.labs.append(lab_id)
        return WorktreeListPresenter(self.worktrees)


class StubSubmitVerdict:
    """The verdict use case as the controller sees it: one call in, the two fields out."""

    def __init__(self) -> None:
        self.requests: list[SubmitVerdictRequest] = []

    def execute(self, request: SubmitVerdictRequest) -> VerdictPresenter:
        self.requests.append(request)
        return VerdictPresenter(VERDICT_PATH, REVIEW_URL)


def _target(set_run_state=None, holdout=None, list_worktrees=None, verdict=None) -> StoryController:
    return StoryController(
        set_run_state or StubSetRunState(),
        holdout or StubRecordHoldoutResult(),
        verdict or StubSubmitVerdict(),
        list_worktrees or StubListWorktrees(),
    )


def test_should_answer_the_record_and_both_states_when_the_move_runs():
    # Arrange
    use_case = StubSetRunState()
    target = _target(use_case)

    # Act
    response = target.run_set(DM, PARAMS)

    # Assert
    assert response.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {"record_id": RECORD, "from": None, "to": "claimed"},
    }
    [request] = use_case.requests
    assert (request.agent_id, request.role, request.to, request.lab_id) == (
        "delivery-manager",
        Role.DELIVERY_MANAGER,
        RunState.CLAIMED,
        "lab-1",
    )


def test_should_refuse_cf101_when_the_move_names_no_run_state():
    # Arrange
    target = _target()

    # Act
    act = lambda: target.run_set(DM, {**PARAMS, "to": "shipped"})

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "to" in refused.value.message) == (ErrorCode.INPUT_INVALID, True)


def test_should_refuse_cf207_when_the_caller_is_not_inside_a_factory_session():
    # Arrange
    target = _target()

    # Act
    act = lambda: target.run_set(Caller(), PARAMS)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_answer_the_holdout_record_when_the_validator_records_a_scenario():
    # Arrange
    use_case = StubRecordHoldoutResult()
    target = _target(holdout=use_case)

    # Act
    response = target.holdout_result(VALIDATOR, HOLDOUT_PARAMS)

    # Assert
    assert response.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {"record_id": HOLDOUT},
    }
    [request] = use_case.requests
    assert (request.agent_id, request.role, request.target, request.story_id) == (
        "lab-1-validator",
        Role.VALIDATOR,
        "story",
        "4-7",
    )


def test_should_refuse_cf101_when_a_story_result_names_no_story():
    # Arrange
    target = _target()

    # Act
    act = lambda: target.holdout_result(VALIDATOR, {**HOLDOUT_PARAMS, "story_id": None})

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "story_id" in refused.value.message) == (
        ErrorCode.INPUT_INVALID,
        True,
    )


def test_should_refuse_cf101_when_the_target_is_neither_story_nor_staging():
    # Arrange
    target = _target()

    # Act
    act = lambda: target.holdout_result(VALIDATOR, {**HOLDOUT_PARAMS, "target": "lab"})

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "target" in refused.value.message) == (
        ErrorCode.INPUT_INVALID,
        True,
    )


def test_should_refuse_cf207_when_a_holdout_result_comes_from_no_session():
    # Arrange
    target = _target()

    # Act
    act = lambda: target.holdout_result(Caller(), HOLDOUT_PARAMS)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SESSION_NOT_FACTORY


WORKTREE = {
    "path": "/home/.celestia/shop/work/lab-1/story-4-7",
    "owner": "lab-1-dev",
    "lab_id": "lab-1",
    "story_id": "4-7",
    "branch": "story/4-7-login-lockout",
    "head": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "dirty": False,
}


def test_should_answer_the_worktrees_when_the_shared_agent_lists_them():
    # Arrange
    use_case = StubListWorktrees([WORKTREE])
    target = _target(list_worktrees=use_case)

    # Act
    response = target.worktree_list(DM, {"lab_id": "lab-1"})

    # Assert
    assert response.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {"worktrees": [WORKTREE]},
    }
    assert use_case.labs == ["lab-1"]


def test_should_read_every_lab_when_the_call_names_none():
    # Arrange
    use_case = StubListWorktrees()
    target = _target(list_worktrees=use_case)

    # Act
    response = target.worktree_list(DM, {})

    # Assert
    assert response.data == {"worktrees": []}
    assert use_case.labs == [None]


def test_should_answer_the_verdict_path_and_the_review_url_when_the_verdict_runs():
    # Arrange
    use_case = StubSubmitVerdict()
    target = _target(verdict=use_case)
    review_lead = Caller("review-lead", Role.REVIEW_LEAD, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")

    # Act
    response = target.review_verdict(review_lead, VERDICT_PARAMS)

    # Assert
    assert response.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {"verdict_path": VERDICT_PATH, "review_url": REVIEW_URL},
    }
    [request] = use_case.requests
    assert (request.agent_id, request.verdict, request.findings) == ("review-lead", "approve", ())
