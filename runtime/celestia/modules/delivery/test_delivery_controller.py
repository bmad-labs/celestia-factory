from celestia.modules.delivery.delivery_controller import DeliveryController
from celestia.modules.delivery.models.presenters.request_presenter import RequestPresenter
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller

DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "delivery-manager:request:merge:51:3f9a",
    "action": "merge",
    "pr": 51,
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "work_unit": "epic-3",
}
RECORD = "0199a6f0-0400-7000-8000-000000000400"


class StubReconcile:
    """The loop entry as the controller sees it: one call, and the stories it dispatched."""

    def __init__(self) -> None:
        self.calls = 0

    def execute(self):
        self.calls += 1


class StubRequest:
    """The use case as the controller sees it: one call in, the presenter it was built with out."""

    def __init__(self, presenter: RequestPresenter | None = None) -> None:
        self.presenter = presenter or RequestPresenter(RECORD, "accepted", outcome="merged")
        self.requests: list[ExecuteRequestRequest] = []

    def execute(self, request: ExecuteRequestRequest) -> RequestPresenter:
        self.requests.append(request)
        return self.presenter


def test_should_answer_the_request_record_and_the_outcome_when_the_method_runs():
    # Arrange
    use_case = StubRequest()
    target = DeliveryController(use_case, StubReconcile())

    # Act
    response = target.agent_request(DM, PARAMS)

    # Assert
    assert response.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {"request_record_id": RECORD, "state": "accepted", "outcome": "merged"},
    }
    assert (use_case.requests[0].pr, use_case.requests[0].work_unit) == (51, "epic-3")


def test_should_answer_the_refusal_code_when_the_runner_refused_the_action():
    # Arrange
    use_case = StubRequest(RequestPresenter(RECORD, "accepted", code="CF401"))
    target = DeliveryController(use_case, StubReconcile())

    # Act
    response = target.agent_request(DM, PARAMS)

    # Assert
    assert response.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {"request_record_id": RECORD, "state": "accepted", "code": "CF401"},
    }
    assert len(use_case.requests) == 1


BOARD_PARAMS = {
    "request_id": "delivery-manager:board:1-2:in-review",
    "story_id": "1-2",
    "board_status": "In review",
}


def test_should_answer_the_request_record_when_the_dm_sets_a_story_column():
    # Arrange
    use_case = StubRequest(
        RequestPresenter(RECORD, "accepted", outcome="Story 1-2 is In review on the board")
    )
    target = DeliveryController(use_case, StubReconcile())

    # Act
    response = target.agent_board_status(DM, BOARD_PARAMS)

    # Assert
    assert response.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {
            "request_record_id": RECORD,
            "state": "accepted",
            "outcome": "Story 1-2 is In review on the board",
        },
    }
    assert (use_case.requests[0].action, use_case.requests[0].board_status) == (
        "board-status",
        "In review",
    )


def test_should_run_the_reconcile_when_the_loop_entry_fires():
    # Arrange
    reconcile = StubReconcile()
    target = DeliveryController(StubRequest(), reconcile)

    # Act
    target.loop()

    # Assert
    assert reconcile.calls == 1
