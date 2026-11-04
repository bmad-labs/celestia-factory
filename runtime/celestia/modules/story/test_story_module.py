from celestia.modules.story import story_module
from celestia.modules.story.models.presenters.holdout_result_presenter import HoldoutResultPresenter
from celestia.modules.story.models.presenters.run_state_presenter import RunStatePresenter
from celestia.modules.story.models.presenters.verdict_presenter import VerdictPresenter
from celestia.modules.story.models.presenters.worktree_list_presenter import WorktreeListPresenter
from celestia.modules.story.models.requests.holdout_result_request import HoldoutResultRequest
from celestia.modules.story.models.requests.set_run_state_request import SetRunStateRequest
from celestia.modules.story.models.requests.submit_verdict_request import SubmitVerdictRequest
from celestia.modules.story.story_controller import StoryController
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller

DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")
REVIEW_LEAD = Caller("review-lead", Role.REVIEW_LEAD, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")


class StubSetRunState:
    def execute(self, request: SetRunStateRequest) -> RunStatePresenter:
        return RunStatePresenter("id-1", None, "claimed")


class StubRecordHoldoutResult:
    def execute(self, request: HoldoutResultRequest) -> HoldoutResultPresenter:
        return HoldoutResultPresenter("id-2")


class StubSubmitVerdict:
    def execute(self, request: SubmitVerdictRequest) -> VerdictPresenter:
        return VerdictPresenter("reviews/42/sha.json", "https://github.com/acme/shop/pull/42#x")


class StubListWorktrees:
    def execute(self, lab_id=None) -> WorktreeListPresenter:
        return WorktreeListPresenter([])


def _controller() -> StoryController:
    return StoryController(
        StubSetRunState(), StubRecordHoldoutResult(), StubSubmitVerdict(), StubListWorktrees()
    )


def test_should_hold_the_four_commands_in_catalog_order_when_the_module_is_read():
    # Arrange
    target = story_module

    # Act
    methods = target.rpc_methods(_controller())

    # Assert
    assert list(methods) == [
        "agent.run.set",
        "agent.holdout.result",
        "agent.review.verdict",
        "agent.worktree.list",
    ]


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


def test_should_answer_the_verdict_when_the_verdict_command_runs():
    # Arrange
    review_verdict = story_module.rpc_methods(_controller())["agent.review.verdict"]

    # Act
    response = review_verdict(
        REVIEW_LEAD,
        {
            "request_id": "review-lead:verdict:42:3f9a1c2b7d4e",
            "story_id": "4-2",
            "pr": 42,
            "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
            "verdict": "send-back",
            "summary": "Send back: 1 finding.",
            "findings": [
                {
                    "path": "src/auth/lock.py",
                    "line": 18,
                    "severity": "blocking",
                    "cites": "PRD FR-12 AC2",
                    "text": "The lock never ends.",
                }
            ],
        },
    )

    # Assert
    assert response.data == {
        "verdict_path": "reviews/42/sha.json",
        "review_url": "https://github.com/acme/shop/pull/42#x",
    }


def test_should_answer_the_worktree_list_when_the_list_command_runs():
    # Arrange
    worktree_list = story_module.rpc_methods(_controller())["agent.worktree.list"]

    # Act
    response = worktree_list(DM, {"lab_id": "lab-1"})

    # Assert
    assert response.data == {"worktrees": []}
