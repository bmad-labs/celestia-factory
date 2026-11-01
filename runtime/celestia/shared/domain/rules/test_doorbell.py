import pytest

from celestia.shared.domain.rules.doorbell import (
    carried_line,
    checkpoint_message,
    is_line,
    line,
    restore_message,
    restore_message_without_checkpoint,
)


def test_should_word_the_doorbell_exactly_when_a_wake_id_is_given():
    # Arrange
    wake_id = "w-7"

    # Act
    result = line(wake_id)

    # Assert
    assert result == (
        "[factory-wake id=w-7] New work is waiting. Run `celestia inbox`. Do not reply to this message."
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (line("w-7"), True),
        (line("w-0031"), True),
        ("[factory-wake id=w-7] New work is waiting.", False),
        ("[factory-wake] New work is waiting. Run `celestia inbox`. Do not reply to this message.", False),
        ("New work is waiting. Run `celestia inbox`.", False),
        ("", False),
    ],
    ids=["new-work", "another-wake", "no-tail", "no-id", "plain-text", "empty"],
)
def test_should_tell_a_doorbell_from_other_bell_text_when_a_line_is_checked(text, expected):
    # Arrange
    target = is_line

    # Act
    result = target(text)

    # Assert
    assert result is expected


def test_should_word_the_checkpoint_doorbell_exactly_when_the_body_is_read():
    # Arrange
    target = checkpoint_message

    # Act
    result = target()

    # Assert
    assert result == (
        "Your context is near its compaction point. Save a state checkpoint with "
        "`celestia handover write --scope checkpoint`, then stop. Do not reply to this message."
    )


def test_should_word_the_restore_message_exactly_when_a_checkpoint_id_is_given():
    # Arrange
    checkpoint_id, agent_id = "0199a6f0-0800-7000-8000-000000000800", "delivery-manager"

    # Act
    result = restore_message(checkpoint_id, agent_id)

    # Assert
    assert result == (
        "This session was just compacted. Restore your state: read checkpoint "
        "0199a6f0-0800-7000-8000-000000000800 with `celestia records show --record handover --id "
        "0199a6f0-0800-7000-8000-000000000800` and your recent Diary with `celestia records tail --record "
        "diary --agent-id delivery-manager --n 20`, then continue your task. Do not reply to this message."
    )


def test_should_word_the_restore_message_without_a_checkpoint_when_the_note_names_no_id():
    # Arrange
    agent_id = "lab-1-dev"

    # Act
    result = restore_message_without_checkpoint(agent_id)

    # Assert
    assert result == (
        "This session was just compacted. Restore your state: read your recent Diary with "
        "`celestia records tail --record diary --agent-id lab-1-dev --n 20` and your Handover Note with "
        "`celestia records tail --record handover --agent-id lab-1-dev --n 1`, then continue your task. "
        "Do not reply to this message."
    )


def test_should_put_the_wake_id_in_front_when_a_body_is_carried():
    # Arrange
    message = checkpoint_message()

    # Act
    result = carried_line("w-31", message)

    # Assert
    assert result.startswith("[factory-wake id=w-31] Your context is near")
    assert is_line(result)


def test_should_tell_the_two_carried_lines_from_other_bell_text_when_a_line_is_checked():
    # Arrange
    lines = [
        carried_line("w-31", checkpoint_message()),
        carried_line("w-33", restore_message("0199a6f0-0800-7000-8000-000000000800", "po")),
        carried_line("w-34", restore_message_without_checkpoint("lab-1-dev")),
        "[factory-wake id=w-31] Your context is near its compaction point.",
    ]

    # Act
    results = [is_line(text) for text in lines]

    # Assert
    assert results == [True, True, True, False]
