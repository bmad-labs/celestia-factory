from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules import github_writes
from celestia.shared.domain.rules.role_title import ROLE_TITLES, role_title


def test_should_name_every_role_with_its_glossary_title_when_the_title_is_read():
    # Arrange
    titles = {role: role_title(role) for role in Role}

    # Assert
    assert titles == {
        Role.PO: "PO",
        Role.ARCHITECT: "Architect",
        Role.DELIVERY_MANAGER: "Delivery Manager",
        Role.REVIEW_LEAD: "Review Lead",
        Role.OPERATIONS_DIRECTOR: "Operations Director",
        Role.DEV: "Dev Agent",
        Role.VALIDATOR: "App Validator",
    }


def test_should_share_one_role_title_map_when_a_github_body_names_a_role():
    # Arrange
    target = github_writes.ROLE_TITLES

    # Act
    shared = target is ROLE_TITLES

    # Assert
    assert shared


def test_should_answer_no_title_when_the_session_has_no_role():
    # Act
    title = role_title(None)

    # Assert
    assert title is None
