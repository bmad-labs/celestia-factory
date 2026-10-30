from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.first_prompt import first_prompt


def test_should_name_the_role_skill_when_the_first_prompt_is_built():
    # Arrange
    role = Role.DELIVERY_MANAGER

    # Act
    result = first_prompt(role)

    # Assert
    assert result == "Load the factory-delivery-manager skill and follow its boot read order."
