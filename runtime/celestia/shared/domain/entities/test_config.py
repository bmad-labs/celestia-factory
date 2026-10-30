import dataclasses
from types import MappingProxyType

import pytest

from celestia.shared.domain.entities.config import TermSet

TEYVAT_NAMES = {
    "factory": "Celestia Factory",
    "operations-director": "Asmoday",
    "review-lead": "Neuvillette",
    "delivery-manager": "Domain Keeper",
    "po": "Nahida",
    "architect": "Zhongli",
    "user": "Phanes",
    "lab": "Domain",
    "factory-wiki": "Irminsul",
}


@pytest.fixture
def target() -> TermSet:
    return TermSet(name="teyvat", lab_naming_prompt="Name this Domain.", names=MappingProxyType(TEYVAT_NAMES))


@pytest.mark.parametrize(
    ("fixed_id", "expected"),
    [
        ("po", "Nahida"),
        ("architect", "Zhongli"),
        ("delivery-manager", "Domain Keeper"),
        ("review-lead", "Neuvillette"),
        ("operations-director", "Asmoday"),
        ("lab", "Domain"),
    ],
)
def test_should_return_the_term_set_name_when_a_shared_role_or_term_is_asked(target, fixed_id, expected):
    # Arrange
    lab_names = None

    # Act
    name = target.display_name(fixed_id, lab_names)

    # Assert
    assert name == expected


@pytest.mark.parametrize(
    ("fixed_id", "expected"),
    [("lab-1-dev", "Domain 1 Dev Agent"), ("lab-12-validator", "Domain 12 App Validator")],
)
def test_should_build_the_name_from_the_lab_term_when_a_lab_member_has_no_generated_name(
    target, fixed_id, expected
):
    # Arrange
    lab_names = {"lab-2-dev": "Kaveh"}

    # Act
    name = target.display_name(fixed_id, lab_names)

    # Assert
    assert name == expected


def test_should_return_the_generated_name_when_a_lab_member_has_one(target):
    # Arrange
    lab_names = {"lab-1-validator": "Cyno"}

    # Act
    name = target.display_name("lab-1-validator", lab_names)

    # Assert
    assert name == "Cyno"


@pytest.mark.parametrize("fixed_id", ["lab-1-reviewer", "lab-0-dev", "lab-01-dev", "lab-1-dev\n"])
def test_should_raise_when_the_id_is_not_a_fixed_id(target, fixed_id):
    # Arrange
    lab_names = None

    # Act
    act = lambda: target.display_name(fixed_id, lab_names)

    # Assert
    with pytest.raises(ValueError, match="is not a fixed id"):
        act()


def test_should_refuse_a_change_when_a_term_set_is_built(target):
    # Arrange
    new_name = "enterprise"

    # Act
    act = lambda: setattr(target, "name", new_name)

    # Assert
    with pytest.raises(dataclasses.FrozenInstanceError):
        act()
