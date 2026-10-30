import pytest

from celestia.shared.domain.types.version import Version


@pytest.mark.parametrize(
    ("output", "expected_numbers", "expected_letter", "expected_text"),
    [
        ("uv 0.11.21 (Homebrew 2026-06-11 aarch64-apple-darwin)", (0, 11, 21), "", "0.11.21"),
        ("tmux 3.6b", (3, 6), "b", "3.6b"),
        ("tmux next-3.7", (3, 7), "", "3.7"),
        ("uv-aarch64 0.10.9", (0, 10, 9), "", "0.10.9"),
        ("git version 2.54.0", (2, 54), "", "2.54.0"),
        (
            "gh version 2.103.0 (2026-10-21)\nhttps://github.com/cli/cli/releases/tag/v2.103.0",
            (2, 103),
            "",
            "2.103.0",
        ),
        ("2.1.308 (Claude Code)", (2, 1, 308), "", "2.1.308"),
    ],
)
def test_should_read_first_version_when_output_holds_one(
    output, expected_numbers, expected_letter, expected_text
):
    # Arrange
    target = Version.parse

    # Act
    result = target(output)

    # Assert
    assert result is not None
    assert result.numbers == expected_numbers
    assert result.letter == expected_letter
    assert str(result) == expected_text


def test_should_return_none_when_output_has_no_version():
    # Arrange
    output = "command not understood"

    # Act
    result = Version.parse(output)

    # Assert
    assert result is None


@pytest.mark.parametrize(
    ("lower", "higher"),
    [
        ("3.6", "3.6a"),
        ("3.6a", "3.6b"),
        ("3.6b", "3.8"),
        ("0.9", "0.11"),
        ("0.11", "0.11.1"),
        ("2.102.9", "2.103"),
    ],
)
def test_should_order_versions_when_compared(lower, higher):
    # Arrange
    target = Version.parse(lower)

    # Act
    result = target < Version.parse(higher)

    # Assert
    assert result


def test_should_be_equal_when_versions_differ_only_by_trailing_zeros():
    # Arrange
    target = Version.parse("2.103")

    # Act
    result = target == Version.parse("2.103.0")

    # Assert
    assert result
