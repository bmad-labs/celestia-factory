from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.enums.role import SHARED_ROLES, Role
from celestia.shared.domain.rules.contacts_seed import lab_lists, seed_lists

TERM_SET = TermSet(
    "teyvat",
    "Name this Domain.",
    {
        "factory": "Celestia Factory",
        "operations-director": "Asmoday",
        "review-lead": "Neuvillette",
        "delivery-manager": "Domain Keeper",
        "po": "Nahida",
        "architect": "Zhongli",
        "user": "Phanes",
        "lab": "Domain",
        "factory-wiki": "Irminsul",
    },
)


def test_should_list_every_other_started_role_when_the_seed_reads_the_role_map():
    # Arrange
    target = seed_lists

    # Act
    lists = target(TERM_SET, SHARED_ROLES)

    # Assert
    assert list(lists) == [role.value for role in SHARED_ROLES]
    assert lists["po"] == ["architect", "delivery-manager", "review-lead", "operations-director"]
    assert all(role not in members for role, members in lists.items())


def test_should_store_fixed_ids_when_the_active_term_set_names_differ():
    # Arrange
    term_set = TermSet("other", "Name this Domain.", {"po": "Fu", "architect": "Ren"})
    target = seed_lists

    # Act
    lists = target(term_set, SHARED_ROLES)

    # Assert
    assert lists == {"po": ["architect"], "architect": ["po"]}


def test_should_list_only_the_roles_that_started_when_the_court_names_two():
    # Arrange
    target = seed_lists

    # Act
    lists = target(TERM_SET, (Role.PO, Role.ARCHITECT))

    # Assert
    assert lists == {"po": ["architect"], "architect": ["po"]}


def test_should_add_the_lab_members_and_the_dm_when_a_lab_is_created():
    # Arrange
    target = lab_lists

    # Act
    lists = target(TERM_SET, "lab-1", "Alhaitham", "Kaveh")

    # Assert
    assert lists == {
        "lab-1-dev": ["lab-1-validator", "delivery-manager"],
        "lab-1-validator": ["lab-1-dev", "delivery-manager"],
        "delivery-manager": ["lab-1-dev", "lab-1-validator"],
    }
