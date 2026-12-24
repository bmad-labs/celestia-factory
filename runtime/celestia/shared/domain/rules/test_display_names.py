from datetime import UTC, datetime
from types import SimpleNamespace

from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.display_names import (
    display_name_index,
    lab_member_names,
    message_recipient,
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


def test_should_answer_each_open_lab_members_own_name_when_labs_jsonl_is_read():
    # Arrange
    names = {"term_set": "teyvat", "dev_name": "Keqing", "validator_name": "Ganyu"}
    open_lab = _lab("lab.created", "lab-2", work_unit="epic-2", lab_name="Liyue", port_base=4200, **names)
    closed_lab = _lab("lab.created", "lab-1", work_unit="epic-1", lab_name="Inazuma", port_base=4100, **names)
    destroyed = _lab("lab.destroyed", "lab-1", work_unit="epic-1")

    # Act
    answer = lab_member_names([closed_lab, destroyed, open_lab])

    # Assert
    assert answer == {"lab-2-dev": "Keqing", "lab-2-validator": "Ganyu"}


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


DEV = SimpleNamespace(agent_id="lab-1-dev", session_id="8c1d2e3f-4a5b-4c6d-8e7f-90a1b2c3d4e5", pid=48211)
VALIDATOR = SimpleNamespace(
    agent_id="lab-1-validator", session_id="9d2e3f4a-5b6c-4d7e-8f90-a1b2c3d4e5f6", pid=48212
)


def test_should_resolve_a_display_name_when_only_the_name_matches():
    # Arrange
    target = message_recipient
    sessions = [DEV, VALIDATOR]

    # Act
    recipient = target("Nahida", {"Nahida": "po"}, sessions)

    # Assert
    assert recipient == "po"


def test_should_resolve_an_agent_id_when_it_is_given_whole():
    # Arrange
    target = message_recipient

    # Act
    recipient = target("lab-1-dev", {}, [DEV, VALIDATOR])

    # Assert
    assert recipient == "lab-1-dev"


def test_should_resolve_a_session_id_when_it_is_given_whole():
    # Arrange
    target = message_recipient

    # Act
    recipient = target(DEV.session_id, {}, [DEV, VALIDATOR])

    # Assert
    assert recipient == "lab-1-dev"


def test_should_resolve_the_pid_when_the_address_is_a_socket():
    # Arrange
    target = message_recipient

    # Act
    recipient = target("uds:/tmp/cc-socks/48212.sock", {}, [DEV, VALIDATOR])

    # Assert
    assert recipient == "lab-1-validator"


def test_should_resolve_a_unique_prefix_when_one_session_matches():
    # Arrange
    target = message_recipient

    # Act
    recipient = target("lab-1-va", {}, [DEV, VALIDATOR])

    # Assert
    assert recipient == "lab-1-validator"


def test_should_resolve_a_session_id_prefix_when_the_dashes_are_left_out():
    # Arrange
    target = message_recipient

    # Act
    recipient = target(DEV.session_id.replace("-", "")[:12], {}, [DEV, VALIDATOR])

    # Assert
    assert recipient == "lab-1-dev"


def test_should_answer_none_when_a_prefix_matches_two_sessions():
    # Arrange
    target = message_recipient

    # Act
    recipient = target("lab-1-", {}, [DEV, VALIDATOR])

    # Assert
    assert recipient is None


def test_should_prefer_the_display_name_when_a_name_and_an_id_match():
    # Arrange
    target = message_recipient

    # Act
    recipient = target("lab-1-dev", {"lab-1-dev": "po"}, [DEV])

    # Assert
    assert recipient == "po"


def test_should_answer_none_when_to_is_the_claude_subagent_id_a1f1fd86d406e0b51():
    # Arrange: probe 5's 17-hex Claude Code subagent id, which no registry field holds.
    target = message_recipient

    # Act
    recipient = target("a1f1fd86d406e0b51", {}, [DEV, VALIDATOR])

    # Assert
    assert recipient is None


def test_should_answer_none_when_the_socket_pid_is_unknown():
    # Arrange
    target = message_recipient

    # Act
    recipient = target("uds:/tmp/cc-socks/99999.sock", {}, [DEV, VALIDATOR])

    # Assert
    assert recipient is None


def test_should_answer_none_when_the_address_is_only_dashes():
    # Arrange: the dashless form of "-" is empty, and an empty prefix would match every session.
    target = message_recipient

    # Act
    recipient = target("-", {}, [DEV])

    # Assert
    assert recipient is None
