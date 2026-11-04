from celestia.modules.story import story_module
from celestia.modules.story.models.presenters.holdout_result_presenter import HoldoutResultPresenter
from celestia.modules.story.models.presenters.run_state_presenter import RunStatePresenter
from celestia.modules.story.models.presenters.worktree_list_presenter import WorktreeListPresenter
from celestia.modules.story.models.requests.holdout_result_request import HoldoutResultRequest
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.story_controller import StoryController
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller

DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")


class StubSetRunState:
    def execute(self, request: SetRunStateRequest) -> RunStatePresenter:
        return RunStatePresenter("id-1", None, "claimed")


class StubRecordHoldoutResult:
    def execute(self, request: HoldoutResultRequest) -> HoldoutResultPresenter:
        return HoldoutResultPresenter("id-2")


class StubListWorktrees:
    def execute(self, lab_id=None) -> WorktreeListPresenter:
        return WorktreeListPresenter([])


def _controller() -> StoryController:
    return StoryController(StubSetRunState(), StubRecordHoldoutResult(), StubListWorktrees())


def test_should_hold_the_three_commands_in_catalog_order_when_the_module_is_read():
    # Arrange
    target = story_module

    # Act
    methods = target.rpc_methods(_controller())

    # Assert
    assert list(methods) == ["agent.run.set", "agent.holdout.result", "agent.worktree.list"]


def test_should_answer_the_move_when_the_run_command_runs():
    # Arrange
    run_set = story_module.rpc_methods(_controller())["agent.run.set"]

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


def test_should_answer_the_record_id_when_the_holdout_command_runs():
    # Arrange
    holdout_result = story_module.rpc_methods(_controller())["agent.holdout.result"]

    # Act
    response = holdout_result(
        VALIDATOR,
        {
            "request_id": "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e",
            "target": "story",
            "story_id": "4-7",
            "scenario_id": "HS-07",
            "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
            "result": "pass",
        },
    )

    # Assert
    assert response.data == {"record_id": "id-2"}


def test_should_answer_the_worktree_list_when_the_list_command_runs():
    # Arrange
    worktree_list = story_module.rpc_methods(_controller())["agent.worktree.list"]

    # Act
    response = worktree_list(DM, {"lab_id": "lab-1"})

    # Assert
    assert response.data == {"worktrees": []}
