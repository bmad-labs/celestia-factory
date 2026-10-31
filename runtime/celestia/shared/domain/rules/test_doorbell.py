import pytest

from celestia.shared.domain.rules.doorbell import is_line, line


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
