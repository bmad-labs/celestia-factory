from datetime import UTC, datetime

import pytest

from celestia.modules.control.control_controller import ControlController
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

USER = Caller()
SINCE = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


class FakeHealth:
    def __init__(self, *problems):
        self._problems = list(problems)

    def problems(self):
        return self._problems


def _controller(*problems):
    health = FakeHealth(*problems)
    return ControlController(StartFactoryUseCase(health), GetStatusUseCase(health))


def test_should_answer_running_with_no_agent_when_status_is_asked():
    # Arrange
    target = _controller()

    # Act
    result = target.status(USER, {})

    # Assert
    assert result.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {
            "state": "running",
            "summary": "Running. No Agent runs yet. No health problem.",
            "agents": [],
            "budget_used": 0.0,
            "open_escalations": 0,
        },
    }


def test_should_name_open_health_problems_when_status_is_asked():
    # Arrange
    target = _controller(
        HealthProblem("config", "factory.toml: required settings are empty: budget_usd_per_day", SINCE)
    )

    # Act
    result = target.status(USER, {})

    # Assert
    assert result.data["summary"] == (
        "Running. No Agent runs yet. "
        "Health problems: factory.toml: required settings are empty: budget_usd_per_day."
    )


def test_should_name_blueprint_when_start_is_called():
    # Arrange
    target = _controller()

    # Act
    result = target.start(USER, {"blueprint_path": ".ai-aftifacts/planning-artifacts"})

    # Assert
    assert result.data["summary"].startswith("Started on .ai-aftifacts/planning-artifacts.")


@pytest.mark.parametrize(
    ("method", "params"),
    [
        ("start", {}),
        ("start", {"blueprint_path": ""}),
        ("start", {"blueprint_path": 3}),
        ("start", {"blueprint_path": "x", "extra": 1}),
        ("status", {"extra": 1}),
    ],
)
def test_should_raise_cf101_when_params_do_not_match_the_schema(method, params):
    # Arrange
    target = _controller()

    # Act
    act = lambda: getattr(target, method)(USER, params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
