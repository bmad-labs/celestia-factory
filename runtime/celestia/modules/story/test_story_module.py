from celestia.modules.story import story_module
from celestia.modules.story.models.presenters.run_state_presenter import RunStatePresenter
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.story_controller import StoryController
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller

DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


class StubSetRunState:
    def execute(self, request: SetRunStateRequest) -> RunStatePresenter:
        return RunStatePresenter("id-1", None, "claimed")


def test_should_hold_the_one_run_command_when_the_module_is_read():
    # Arrange
    target = story_module

    # Act
    methods = target.rpc_methods(StoryController(StubSetRunState()))

    # Assert
    assert list(methods) == ["agent.run.set"]


def test_should_answer_the_move_when_the_run_command_runs():
    # Arrange
    [run_set] = story_module.rpc_methods(StoryController(StubSetRunState())).values()

    # Act
    response = run_set(
        DM,
        {
            "request_id": "delivery-manager:run:4-2:claimed:1",
            "story_id": "4-2",
            "to": "claimed",
            "lab_id": "lab-1",
        },
    )

    # Assert
    assert response.data == {"record_id": "id-1", "from": None, "to": "claimed"}
