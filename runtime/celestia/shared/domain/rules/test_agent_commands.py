import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.agent_commands import (
    COMMANDS,
    command_at,
    field_of,
    flag,
    may_call,
)


def test_should_read_every_agent_command_of_the_api_when_the_catalog_loads():
    # Arrange
    methods = {command.method for command in COMMANDS}

    # Act
    count = len(COMMANDS)

    # Assert
    assert count == 35
    assert "agent.diary.add" in methods
    assert "control.start" not in methods


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["memory", "add", "--text", "note"], "celestia memory add"),
        (["memory", "retire", "--id", "x"], "celestia memory retire"),
        (["records", "tail", "--record", "diary"], "celestia records tail"),
        (["records", "search", "--record", "diary"], "celestia records search"),
        (["help-request", "open"], "celestia help-request open"),
        (["final-save"], "celestia final-save"),
        (["inbox"], "celestia inbox"),
    ],
)
def test_should_find_the_longest_command_when_two_commands_share_their_first_word(argv, expected):
    # Arrange
    words = argv

    # Act
    command = command_at(words)

    # Assert
    assert command is not None
    assert command.command == expected


@pytest.mark.parametrize("argv", [["status"], ["start", "blueprint"], ["bogus"], []])
def test_should_find_no_command_when_the_words_start_no_agent_command(argv):
    # Arrange
    words = argv

    # Act
    command = command_at(words)

    # Assert
    assert command is None


@pytest.mark.parametrize(
    ("role", "method", "expected"),
    [
        (Role.DELIVERY_MANAGER, "agent.contacts.set", True),
        (Role.DEV, "agent.contacts.set", False),
        (Role.VALIDATOR, "agent.holdout.result", True),
        (Role.DEV, "agent.holdout.result", False),
        (Role.OPERATIONS_DIRECTOR, "agent.session-log", True),
        (Role.REVIEW_LEAD, "agent.session-log", False),
        (Role.OPERATIONS_DIRECTOR, "agent.wiki.decline", True),
        (Role.DELIVERY_MANAGER, "agent.wiki.decline", False),
        (Role.PO, "agent.inbox", True),
    ],
)
def test_should_answer_the_api_role_list_when_a_role_asks_for_a_method(role, method, expected):
    # Arrange
    caller_role = role

    # Act
    allowed = may_call(caller_role, method)

    # Assert
    assert allowed is expected


@pytest.mark.parametrize("role", [*Role, None])
def test_should_allow_no_role_when_the_method_is_not_in_the_catalog(role):
    # Arrange
    method = "agent.unknown"

    # Act
    allowed = may_call(role, method)

    # Assert
    assert allowed is False


def test_should_map_a_field_to_its_dashed_flag_when_the_name_has_underscores():
    # Arrange
    field = "agent_id"

    # Act
    name = flag(field)

    # Assert
    assert name == "--agent-id"


def test_should_map_a_dashed_flag_back_to_its_field_when_the_flag_has_dashes():
    # Arrange
    name = "--request-id"

    # Act
    field = field_of(name)

    # Assert
    assert field == "request_id"
