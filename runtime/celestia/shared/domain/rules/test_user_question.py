"""Story 9.19: a question the Agent wrote in its pane (FR-17)."""

import pytest

from celestia.shared.domain.rules.user_question import asks_the_user, cut_for_turn

PHRASES = (
    "should i",
    "shall i",
    "do you want",
    "would you like",
    "let me know",
    "please confirm",
    "can you confirm",
    "your call",
    "which do you prefer",
)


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
    text = "The DM sent this earlier:\n\n> Should I park todo-cli.1?"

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


def test_should_find_a_question_when_a_prose_line_holds_a_pipe():
    # Arrange
    text = "I can run `gh pr list | jq .` for you. Should I do that?"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_nested_list_item_holds_it():
    # Arrange
    text = "- Decide next:\n    - Should I park it?"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_heading_closes_with_hashes():
    # Arrange
    text = "The verdict is in.\n\n## Ready to merge? ##"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_footnote_continuation_is_lazy():
    # Arrange
    text = "Should I wait for the verdict?\n\n[^1]: the run log at 02:41\ncontinued here"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_the_question_mark_closes_an_inline_quote():
    # Arrange
    text = 'May I tag it "v1.2.3?"'

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


@pytest.mark.parametrize(
    "phrase",
    PHRASES,
    ids=[phrase.replace(" ", "-") for phrase in PHRASES],
)
def test_should_find_a_question_when_the_paragraph_holds_a_handoff_phrase(phrase):
    # Arrange
    text = f"The build is green. {phrase.capitalize()} this one with the Release Lead."

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_horizontal_rule_follows_it():
    # Arrange
    text = "Should I wait for the verdict?\n\n---"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_footnote_definition_follows_it():
    # Arrange
    text = "Should I wait for the verdict?\n\n[^1]: the run log at 02:41."

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_table_follows_it():
    # Arrange
    text = "Should I wait for the verdict?\n\n| Story | State |\n| --- | --- |\n| todo-cli.1 | reviewing |"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_table_without_outer_pipes_follows_it():
    # Arrange
    text = "Should I wait for the verdict?\n\nStory | State\n--- | ---\ntodo-cli.1 | reviewing"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_footnote_with_a_continuation_follows_it():
    # Arrange
    text = "Should I wait for the verdict?\n\n[^1]: the run log at 02:41\n    and the DM's turn after it"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_a_tilde_fence_follows_it():
    # Arrange
    text = "Should I wait for the verdict?\n\n~~~bash\ncelestia inbox\n~~~"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_a_question_when_an_indented_code_block_follows_it():
    # Arrange
    text = "Should I wait for the verdict?\n\n    celestia inbox\n    celestia records tail"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_nothing_when_the_question_is_inside_a_tilde_fence():
    # Arrange
    text = "~~~\nShould I park it?\n~~~"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False


def test_should_find_nothing_when_the_question_is_inside_indented_code():
    # Arrange
    text = "Done.\n\n    should i retry"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False


def test_should_find_nothing_when_the_question_is_inside_an_inline_quote():
    # Arrange
    text = 'I answered: "Should I park it?" is not a question for me.'

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False


def test_should_find_a_question_when_the_last_block_is_a_heading():
    # Arrange
    text = "The verdict is in.\n\n## Should I park it?"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_move_the_tail_past_a_split_fence_when_the_message_is_cut():
    # Arrange
    text = "x" * 1000 + "\n```\n" + "y" * 25000 + "\n```\n\nShould I park it?"

    # Act
    result = cut_for_turn(text, 20000)

    # Assert
    assert len(result) <= 20000
    assert asks_the_user(result) is True


def test_should_find_nothing_when_the_text_is_empty():
    # Arrange
    text = "\n\n"

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False


def test_should_find_a_question_when_the_question_paragraph_is_followed_by_a_closing_sentence():
    # Arrange
    text = (
        "Should I review the next Story PR **fast** or **slow**? I'm waiting for your answer before I "
        "review it.\n\nWhen you answer, I'll record your words exactly with `celestia decision record`."
    )

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is True


def test_should_find_nothing_when_every_question_is_in_a_quote_or_fence():
    # Arrange
    text = (
        "The DM asked:\n\n> Should I park it?\n\n```\nWhich do you prefer?\n```\n\n"
        "I answered both in the issue."
    )

    # Act
    result = asks_the_user(text)

    # Assert
    assert result is False
