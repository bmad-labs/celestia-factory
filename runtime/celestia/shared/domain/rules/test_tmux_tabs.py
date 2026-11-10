"""D26: every Role lands in one of two tabs, so the view never grows past two tabs."""

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.tmux_tabs import FACTORY_TAB, LABS_TAB, tab_of


@pytest.mark.parametrize(
    "role",
    [Role.PO, Role.ARCHITECT, Role.DELIVERY_MANAGER, Role.REVIEW_LEAD, Role.OPERATIONS_DIRECTOR],
)
def test_should_put_a_shared_role_in_the_factory_tab_when_it_launches(role):
    # Arrange
    expected = FACTORY_TAB

    # Act
    found = tab_of(role)

    # Assert
    assert found == expected


@pytest.mark.parametrize("role", [Role.DEV, Role.VALIDATOR])
def test_should_put_a_lab_role_in_the_labs_tab_when_it_launches(role):
    # Arrange
    expected = LABS_TAB

    # Act
    found = tab_of(role)

    # Assert
    assert found == expected
