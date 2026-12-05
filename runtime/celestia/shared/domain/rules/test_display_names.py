from datetime import UTC, datetime

from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.display_names import (
    display_name_index,
    lab_pronouns,
    user_pronouns,
)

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


def test_should_read_both_pronouns_when_a_lab_is_open():
    # Arrange
    lab = _lab(
        "lab.created",
        "lab-2",
        work_unit="epic-2",
        term_set="teyvat",
        lab_name="Liyue",
        dev_name="Keqing",
        dev_pronouns="she/her",
        validator_name="Ganyu",
        validator_pronouns="she/her",
        port_base=4200,
    )

    # Act
    pronouns = lab_pronouns([lab])

    # Assert
    assert pronouns == {"Keqing": "she/her", "Ganyu": "she/her"}


def test_should_read_they_them_when_a_lab_member_has_no_pronouns():
    # Arrange
    lab = _lab(
        "lab.created",
        "lab-1",
        work_unit="epic-1",
        term_set="teyvat",
        lab_name="Mondstadt",
        dev_name="Amber",
        validator_name="Lisa",
        port_base=4100,
    )

    # Act
    pronouns = lab_pronouns([lab])

    # Assert
    assert pronouns == {"Amber": "they/them", "Lisa": "they/them"}


def test_should_forget_lab_pronouns_when_its_lab_is_destroyed():
    # Arrange
    created = _lab(
        "lab.created",
        "lab-1",
        work_unit="epic-1",
        term_set="teyvat",
        lab_name="Mondstadt",
        dev_name="Amber",
        dev_pronouns="she/her",
        validator_name="Lisa",
        validator_pronouns="she/her",
        port_base=4100,
    )
    destroyed = _lab("lab.destroyed", "lab-1", work_unit="epic-1")

    # Act
    pronouns = lab_pronouns([created, destroyed])

    # Assert
    assert pronouns == {}


def test_should_read_the_users_pronouns_when_the_term_set_names_them():
    # Arrange
    term_set = TermSet(
        "teyvat",
        "Name this Domain.",
        {"user": {"name": "Phanes", "pronouns": "she/her"}},
    )

    # Act
    pronouns = user_pronouns(term_set)

    # Assert
    assert pronouns == "she/her"


def test_should_read_they_them_when_the_user_entry_has_no_pronouns():
    # Arrange
    term_set = TermSet("teyvat", "Name this Domain.", {"user": "Phanes"})

    # Act
    pronouns = user_pronouns(term_set)

    # Assert
    assert pronouns == "they/them"
