import pytest

from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.bind_caller import bind_caller
from celestia.shared.domain.types.caller import Caller

SESSIONS = [
    make_session("po", Role.PO, "s-po", 300),
    make_session("lab-1-dev", Role.DEV, "s-dev", 500),
]


@pytest.mark.parametrize(
    ("chain", "expected"),
    [
        ([900, 500, 300, 1], Caller("lab-1-dev", Role.DEV, "s-dev")),
        ([300, 1], Caller("po", Role.PO, "s-po")),
        ([900, 800, 1], Caller()),
        ([], None),
    ],
)
def test_should_bind_nearest_registered_session_when_chain_is_walked(chain, expected):
    # Arrange
    target = bind_caller

    # Act
    result = target(chain, SESSIONS)

    # Assert
    assert result == expected
