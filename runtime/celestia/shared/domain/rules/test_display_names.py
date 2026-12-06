from datetime import UTC, datetime

from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.display_names import display_name_index

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
TERM_SET = TermSet(
    "teyvat",
    "Name this Domain.",
    {
        "factory": "Celestia Factory",
        "user": "Phanes",
        "lab": "Domain",
        "delivery-manager": "Domain Keeper",
        "review-lead": "Neuvillette",
        "po": "Nahida",
    },
)


def _lab(kind, lab_id, **fields):
    return Record.create("runner", kind, f"runner:{kind}:{lab_id}", {"lab_id": lab_id, **fields}, NOW)


def test_should_map_every_shared_name_when_the_term_set_names_it():
    # Arrange
    target = display_name_index

    # Act
    names = target(TERM_SET, [])

    # Assert
    assert names == {"Domain Keeper": "delivery-manager", "Neuvillette": "review-lead", "Nahida": "po"}


def test_should_leave_the_user_and_the_factory_out_when_they_are_named_but_are_no_agents():
    # Arrange
    target = display_name_index

    # Act
    names = target(TERM_SET, [])

    # Assert
    assert "Phanes" not in names
    assert "Celestia Factory" not in names


def test_should_map_the_lab_member_names_when_labs_jsonl_holds_the_lab():
    # Arrange
    lab = _lab(
        "lab.created",
        "lab-2",
        work_unit="epic-2",
        term_set="teyvat",
        lab_name="Liyue",
        dev_name="Keqing",
        validator_name="Ganyu",
        port_base=4200,
    )

    # Act
    names = display_name_index(TERM_SET, [lab])

    # Assert
    assert (names["Keqing"], names["Ganyu"]) == ("lab-2-dev", "lab-2-validator")


def test_should_forget_a_lab_name_when_its_lab_is_destroyed():
    # Arrange
    created = _lab(
        "lab.created",
        "lab-1",
        work_unit="epic-1",
        term_set="teyvat",
        lab_name="Mondstadt",
        dev_name="Amber",
        validator_name="Lisa",
        port_base=4100,
    )
    destroyed = _lab("lab.destroyed", "lab-1", work_unit="epic-1")

    # Act
    names = display_name_index(TERM_SET, [created, destroyed])

    # Assert
    assert "Amber" not in names
    assert "Nahida" in names


def test_should_map_the_termsets_lab_title_when_a_session_lists_under_it():
    # Arrange
    lab = _lab(
        "lab.created",
        "lab-1",
        work_unit="epic-1",
        term_set="teyvat",
        lab_name="Liyue",
        dev_name="Xiangling",
        validator_name="Keqing",
        port_base=4100,
    )

    # Act
    names = display_name_index(TERM_SET, [lab])

    # Assert
    assert names["Domain 1 App Validator"] == "lab-1-validator"
    assert names["Domain 1 Dev Agent"] == "lab-1-dev"


def test_should_answer_no_id_when_the_name_is_not_in_the_term_set_or_the_labs():
    # Arrange
    target = display_name_index

    # Act
    names = target(TERM_SET, [])

    # Assert
    assert names.get("Sucrose") is None


def test_should_read_the_name_when_a_term_set_value_is_an_object():
    # Arrange
    term_set = TermSet(
        "teyvat",
        "Name this Domain.",
        {"po": {"name": "Nahida", "pronouns": "she/her"}},
    )

    # Act
    names = display_name_index(term_set, [])

    # Assert
    assert names == {"Nahida": "po"}
