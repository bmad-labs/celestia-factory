import pytest

from celestia.modules.delivery.delivery_controller import DeliveryController
from celestia.modules.delivery.models.presenters.blueprint_review_presenter import BlueprintReviewPresenter
from celestia.modules.delivery.models.presenters.request_presenter import RequestPresenter
from celestia.modules.delivery.models.requests.execute_request_request import ExecuteRequestRequest
from celestia.modules.delivery.models.requests.review_blueprint_request import ReviewBlueprintRequest
from celestia.modules.delivery.models.responses.build_result_response import BuildResultResponse
from celestia.modules.delivery.models.responses.reconcile_response import ReconcileResponse
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
HARNESS = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "delivery-manager:request:merge:51:3f9a",
    "action": "merge",
    "pr": 51,
    "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "work_unit": "epic-3",
}
RECORD = "0199a6f0-0400-7000-8000-000000000400"
STOP = {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"}


class StubReconcile:
    """The loop entry as the controller sees it: one call, and the stories it dispatched."""

    def __init__(self) -> None:
        self.calls = 0

    def execute(self):
        self.calls += 1
        return ReconcileResponse()


class StubBuildResult:
    """The result read as the controller sees it: the hook's session ids, and the loop's calls."""

    def __init__(self) -> None:
        self.sessions: list[str] = []
        self.loops = 0

    def execute(self, session_id: str) -> BuildResultResponse:
        self.sessions.append(session_id)
        return BuildResultResponse()

    def execute_loop(self) -> BuildResultResponse:
        self.loops += 1
        return BuildResultResponse()


class StubWorktrees:
    """The refresh as the controller sees it: one call per loop."""

    def __init__(self) -> None:
        self.calls = 0

    def execute(self) -> None:
        self.calls += 1


class StubReadiness:
    """The readiness grade as the controller sees it: one loop call."""

    def __init__(self) -> None:
        self.loops = 0

    def execute_loop(self) -> None:
        self.loops += 1


class StubRelease:
    """The Release report as the controller sees it: one loop call."""

    def __init__(self) -> None:
        self.loops = 0

    def execute_loop(self) -> None:
        self.loops += 1


class StubSetupReady:
    """The Setup-ready announce as the controller sees it: one loop call."""

    def __init__(self) -> None:
        self.loops = 0

    def execute_loop(self) -> None:
        self.loops += 1


class StubRequest:
    """The use case as the controller sees it: one call in, the presenter it was built with out."""

    def __init__(self, presenter: RequestPresenter | None = None) -> None:
        self.presenter = presenter or RequestPresenter(RECORD, "accepted", outcome="merged")
        self.requests: list[ExecuteRequestRequest] = []

    def execute(self, request: ExecuteRequestRequest) -> RequestPresenter:
        self.requests.append(request)
        return self.presenter


class StubReview:
    """The Blueprint review as the controller sees it: the request in, one answer out."""

    def __init__(self) -> None:
        self.requests: list[ReviewBlueprintRequest] = []

    def execute(self, request: ReviewBlueprintRequest) -> BlueprintReviewPresenter:
        self.requests.append(request)
        return BlueprintReviewPresenter(
            request.pr, request.sha, "https://github.com/acme/shop/pull/141", "gold"
        )


class StubChanges:
    def __init__(self) -> None:
        self.runs = 0

    def execute(self) -> None:
        self.runs += 1


def _target(
    request=None,
    reconcile=None,
    build_result=None,
    worktrees=None,
    readiness=None,
    release=None,
    setup_ready=None,
    changes=None,
    review=None,
):
    return DeliveryController(
        request or StubRequest(),
        reconcile or StubReconcile(),
        build_result or StubBuildResult(),
        worktrees or StubWorktrees(),
        readiness or StubReadiness(),
        release or StubRelease(),
        setup_ready or StubSetupReady(),
        changes or StubChanges(),
        review or StubReview(),
    )


def test_should_answer_the_request_record_and_the_outcome_when_the_method_runs():
    # Arrange
    use_case = StubRequest()
    target = _target(use_case)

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


def test_should_answer_the_grade_and_the_link_when_the_director_reviews_a_blueprint_change():
    # Arrange
    use_case = StubReview()
    target = _target(review=use_case)
    caller = Caller("operations-director", Role.OPERATIONS_DIRECTOR, DM.session_id)
    params = {
        "request_id": "operations-director:blueprint-review:141:3f9a1c2b7d4e",
        "pr": 141,
        "sha": PARAMS["sha"],
        "result": "fits",
        "before": "A lock had no end.",
        "after": "A lock ends after 15 minutes.",
        "why": "You asked for it.",
        "diagram": "flowchart LR\n    A --> B",
    }

    # Act
    response = target.agent_blueprint_review(caller, params)

    # Assert
    assert response.data == {
        "pr": 141,
        "sha": PARAMS["sha"],
        "url": "https://github.com/acme/shop/pull/141",
        "grade": "gold",
    }
    assert use_case.requests[0].review.after == "A lock ends after 15 minutes."


def test_should_answer_the_refusal_code_when_the_runner_refused_the_action():
    # Arrange
    use_case = StubRequest(RequestPresenter(RECORD, "accepted", code="CF401"))
    target = _target(use_case)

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
    target = _target(use_case)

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
    target = _target(reconcile=reconcile)

    # Act
    target.loop()

    # Assert
    assert reconcile.calls == 1


def test_should_answer_an_empty_object_when_the_stop_hook_names_the_session():
    # Arrange
    build_result = StubBuildResult()
    target = _target(build_result=build_result)

    # Act
    response = target.hook_stop(HARNESS, STOP)

    # Assert
    assert response.to_dict() == {"status": "ok", "code": "CF000", "message": "Done", "data": {}}
    assert build_result.sessions == [STOP["session_id"]]


def test_should_refuse_cf101_before_the_read_when_the_stop_names_no_session():
    # Arrange
    build_result = StubBuildResult()
    target = _target(build_result=build_result)

    # Act
    act = lambda: target.hook_stop(HARNESS, {})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert build_result.sessions == []


def test_should_run_the_worktree_refresh_when_its_loop_entry_fires():
    # Arrange
    worktrees = StubWorktrees()
    target = _target(worktrees=worktrees)

    # Act
    target.worktrees()

    # Assert
    assert worktrees.calls == 1


def test_should_run_the_build_result_pass_when_its_loop_entry_fires():
    # Arrange
    build_result = StubBuildResult()
    target = _target(build_result=build_result)

    # Act
    target.build_result()

    # Assert
    assert build_result.loops == 1


def test_should_run_the_readiness_grade_when_its_loop_entry_fires():
    # Arrange
    readiness = StubReadiness()
    target = _target(readiness=readiness)

    # Act
    target.readiness()

    # Assert
    assert readiness.loops == 1


def test_should_run_the_release_report_when_its_loop_entry_fires():
    # Arrange
    release = StubRelease()
    target = _target(release=release)

    # Act
    target.release()

    # Assert
    assert release.loops == 1


def test_should_run_the_setup_ready_announce_when_its_loop_entry_fires():
    # Arrange
    setup_ready = StubSetupReady()
    target = _target(setup_ready=setup_ready)

    # Act
    target.setup_ready()

    # Assert
    assert setup_ready.loops == 1


def test_should_report_the_changes_when_the_loop_entry_runs():
    # Arrange
    changes = StubChanges()
    target = _target(changes=changes)

    # Act
    target.changes()

    # Assert
    assert changes.runs == 1
