from pathlib import Path

import pytest

from celestia.modules.guarding.models.requests.doorbell_request import DoorbellRequest
from celestia.modules.guarding.usecases.fakes import FakeRegistry
from celestia.modules.guarding.usecases.watch_doorbell_usecase import WatchDoorbellUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"


def _use_case(sessions=None):
    registered = [make_session("po", Role.PO, SESSION, 1001)] if sessions is None else sessions
    return WatchDoorbellUseCase(FakeRegistry(registered), FactoryHome(Path("/h")))


def test_should_answer_the_bell_of_the_session_agent_when_the_cwd_changes():
    # Arrange
    target = _use_case()

    # Act
    decision = target.execute(DoorbellRequest(SESSION))

    # Assert
    assert (decision.exit_code, decision.stdout) == (
        0,
        {
            "hookSpecificOutput": {
                "hookEventName": "CwdChanged",
                "watchPaths": ["/h/registry/doorbell/po.bell"],
            }
        },
    )


def test_should_answer_nothing_when_the_session_is_not_registered():
    # Arrange
    target = _use_case(sessions=[])

    # Act
    decision = target.execute(DoorbellRequest(SESSION))

    # Assert
    assert (decision.exit_code, decision.stdout, decision.stderr) == (0, None, None)


@pytest.mark.parametrize(
    "hook_input", [{}, {"session_id": ""}, {"session_id": 7}], ids=["none", "empty", "number"]
)
def test_should_refuse_with_cf101_when_the_input_names_no_session(hook_input):
    # Arrange
    target = DoorbellRequest

    # Act
    act = lambda: target.from_hook_input(hook_input)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
