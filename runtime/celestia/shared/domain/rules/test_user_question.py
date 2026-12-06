"""Story 9.19: a question the Agent wrote in its pane (FR-17)."""

import pytest

from celestia.shared.domain.rules.user_question import QUESTION_PHRASES, asks_the_user


def test_should_find_a_question_when_the_last_paragraph_ends_with_a_question_mark():
    # Arrange
    text = "I validated todo-cli.1 at d049ace and the README is next.\n\nThe Review Lead owns it; shall we\nwait for the verdict?**"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_it_says_should_i():
    # Arrange
    text = "The held-out check is stale. Should I rerun it before the verdict?"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_nothing_when_the_question_mark_is_inside_a_code_fence():
    # Arrange
    text = "The guard printed this:\n\n```\nIs the branch clean?\n```"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False


def test_should_find_nothing_when_the_question_is_in_a_quoted_message():
    # Arrange
    text = "The DM sent this earlier:\n\n> Should I park todo-cli.1?\n\nI answered it."

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False


def test_should_find_nothing_when_the_text_is_a_report():
    # Arrange
    text = 'The run moved to reviewing. Earlier the DM asked "why?" and I answered with the verdict.'

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False


@pytest.mark.parametrize(
    "phrase",
    QUESTION_PHRASES,
    ids=[phrase.replace(" ", "-") for phrase in QUESTION_PHRASES],
)
def test_should_find_a_question_when_the_paragraph_holds_a_handoff_phrase(phrase):
    # Arrange
    text = f"The build is green. {phrase.capitalize()} this one with the Release Lead."

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_nothing_when_the_text_is_empty():
    # Arrange
    text = "\n\n"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False
