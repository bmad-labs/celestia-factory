import pytest

from celestia.modules.story.models.presenters.run_state_presenter import RunStatePresenter
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.story_controller import StoryController
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "delivery-manager:run:4-2:claimed:1",
    "story_id": "4-2",
    "to": "claimed",
    "lab_id": "lab-1",
}
RECORD = "0199a6f0-0400-7000-8000-000000000400"


class StubSetRunState:
    """The use case as the controller sees it: one call in, the presenter it was built with out."""

    def __init__(self, presenter: RunStatePresenter | None = None) -> None:
        self.presenter = presenter or RunStatePresenter(RECORD, None, "claimed")
        self.requests: list[SetRunStateRequest] = []

    def execute(self, request: SetRunStateRequest) -> RunStatePresenter:
        self.requests.append(request)
        return self.presenter


def test_should_answer_the_record_and_both_states_when_the_move_runs():
    # Arrange
    use_case = StubSetRunState()
    target = StoryController(use_case)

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
    target = StoryController(StubSetRunState())

    # Act
    act = lambda: target.run_set(DM, {**PARAMS, "to": "shipped"})

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "to" in refused.value.message) == (ErrorCode.INPUT_INVALID, True)


def test_should_refuse_cf207_when_the_caller_is_not_inside_a_factory_session():
    # Arrange
    target = StoryController(StubSetRunState())

    # Act
    act = lambda: target.run_set(Caller(), PARAMS)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SESSION_NOT_FACTORY
