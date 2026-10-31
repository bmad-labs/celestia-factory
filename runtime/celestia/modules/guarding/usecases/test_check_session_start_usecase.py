from celestia.modules.guarding.models.requests.check_session_start_request import (
    CheckSessionStartRequest,
)
from celestia.modules.guarding.usecases.check_session_start_usecase import CheckSessionStartUseCase
from celestia.modules.guarding.usecases.fakes import FakeRegistry
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
INPUT = {"session_id": SESSION, "cwd": "/Users/u/.celestia/acme-shop/work/po", "source": "startup"}


def _use_case(marker="n-1"):
    return CheckSessionStartUseCase(FakeRegistry([make_session("po", Role.PO, SESSION, 1001, marker=marker)]))


def test_should_allow_the_session_when_the_marker_matches_the_registry_entry():
    # Arrange
    target = _use_case("n-1")

    # Act
    decision = target.execute(
        CheckSessionStartRequest.from_hook_input(INPUT, {"FACTORY_SETTINGS_MARKER": "n-1"})
    )

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)


def test_should_end_the_session_when_the_registry_holds_another_marker():
    # Arrange
    target = _use_case("n-2")

    # Act
    decision = target.execute(
        CheckSessionStartRequest.from_hook_input(INPUT, {"FACTORY_SETTINGS_MARKER": "n-1"})
    )

    # Assert
    assert decision.stdout == {
        "continue": False,
        "stopReason": f"CF207 {ErrorCode.SESSION_NOT_FACTORY.message}",
    }


def test_should_end_the_session_when_the_environment_holds_no_marker():
    # Arrange
    target = _use_case("n-1")

    # Act
    decision = target.execute(CheckSessionStartRequest.from_hook_input(INPUT, {}))

    # Assert
    assert decision.stdout is not None
    assert decision.stdout["continue"] is False


def test_should_allow_the_session_when_the_registry_has_no_entry_yet():
    # Arrange
    target = CheckSessionStartUseCase(FakeRegistry([]))

    # Act
    decision = target.execute(
        CheckSessionStartRequest.from_hook_input(INPUT, {"FACTORY_SETTINGS_MARKER": "n-1"})
    )

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)


def test_should_allow_the_session_when_another_session_id_is_registered():
    # Arrange
    other = make_session("architect", Role.ARCHITECT, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e", 1002)
    target = CheckSessionStartUseCase(FakeRegistry([other]))

    # Act
    decision = target.execute(
        CheckSessionStartRequest.from_hook_input(INPUT, {"FACTORY_SETTINGS_MARKER": "n-2"})
    )

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)
