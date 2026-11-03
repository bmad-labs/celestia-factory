import pytest

from celestia.shared.domain.rules.app_environment import app_env_text, is_env_name


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("shop", "DATABASE_URL=shop\n"),
        ("shop two", "DATABASE_URL='shop two'\n"),
        ("it's", "DATABASE_URL='it'\"'\"'s'\n"),
        ("$HOME/shop", "DATABASE_URL='$HOME/shop'\n"),
        ("", "DATABASE_URL=''\n"),
    ],
)
def test_should_quote_the_value_as_one_assignment_when_the_app_env_is_written(value, expected):
    # Arrange
    values = {"DATABASE_URL": value}

    # Act
    result = app_env_text(values)

    # Assert
    assert result == expected


def test_should_write_one_line_per_key_when_several_keys_are_loaded():
    # Arrange
    values = {"DATABASE_URL": "shop", "REDIS_URL": "redis://localhost:4100/0"}

    # Act
    result = app_env_text(values)

    # Assert
    assert result.splitlines() == ["DATABASE_URL=shop", "REDIS_URL=redis://localhost:4100/0"]


def test_should_answer_no_text_when_no_key_is_loaded():
    # Arrange
    values = {}

    # Act
    result = app_env_text(values)

    # Assert
    assert result == ""


@pytest.mark.parametrize("name", ["DATABASE_URL", "_KEY", "A", "URL_2", "REDIS2_URL"])
def test_should_accept_the_name_when_the_shell_can_assign_it(name):
    # Arrange
    candidate = name

    # Act
    accepted = is_env_name(candidate)

    # Assert
    assert accepted is True


@pytest.mark.parametrize(
    "name",
    ["", "database_url", "DB URL", "DB-URL", "2DB", "$(touch /tmp/pwned)", "DB;rm", "DB=$(id)"],
)
def test_should_refuse_the_name_when_the_shell_cannot_assign_it(name):
    # Arrange
    candidate = name

    # Act
    accepted = is_env_name(candidate)

    # Assert
    assert accepted is False
