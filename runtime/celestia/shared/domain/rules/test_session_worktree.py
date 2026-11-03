from pathlib import Path

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.session_worktree import session_worktree

WORK = Path("/home/.celestia/acme-shop/work")


@pytest.mark.parametrize(
    ("agent_id", "role", "path"),
    [
        ("po", Role.PO, WORK / "po"),
        ("delivery-manager", Role.DELIVERY_MANAGER, WORK / "delivery-manager"),
        ("lab-1-validator", Role.VALIDATOR, WORK / "lab-1" / "validator"),
        ("lab-12-validator", Role.VALIDATOR, WORK / "lab-12" / "validator"),
        ("lab-1-dev", Role.DEV, None),
    ],
)
def test_should_name_the_resume_folder_when_a_session_is_asked_about(agent_id, role, path):
    # Arrange
    given = (agent_id, role)

    # Act
    answer = session_worktree(WORK, *given)

    # Assert
    assert answer == path
