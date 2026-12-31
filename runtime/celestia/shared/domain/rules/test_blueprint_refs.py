import pytest

from celestia.shared.domain.rules.blueprint_refs import same_but_hashes, with_new_hashes

OLD = "a" * 64
NEW = "b" * 64


def _plan(story_id='id: "1-1"'):
    return (
        "version: 1\n"
        "stories:\n"
        f"  - {story_id}\n"
        "    blueprint_refs:\n"
        f"      - sha256: {OLD}  # the sign-in section\n"
        "  - id: 1-2\n"
        "    blueprint_refs:\n"
        f"      - sha256: {OLD}\n"
    )


@pytest.mark.parametrize("story_id", ["id: 1-1", 'id: "1-1"', "id: '1-1'"])
def test_should_replace_the_hash_inside_the_named_story_only_when_another_holds_the_same(story_id):
    # Arrange
    text = _plan(story_id)

    # Act
    written = with_new_hashes(text, "1-1", {OLD: NEW})

    # Assert
    assert written == text.replace(OLD, NEW, 1)


def test_should_answer_none_when_the_plan_has_no_entry_of_the_story():
    # Arrange
    text = _plan()

    # Act
    written = with_new_hashes(text, "9-9", {OLD: NEW})

    # Assert
    assert written is None


@pytest.mark.parametrize(
    ("after", "expected"),
    [
        (_plan().replace(OLD, NEW), True),
        (_plan().replace("sign-in", "login"), False),
        (_plan() + "\n", False),
    ],
    ids=["a hash", "a comment", "a line"],
)
def test_should_tell_whether_only_hashes_differ_when_a_plan_was_rewritten(after, expected):
    # Arrange
    before = _plan()

    # Act
    result = same_but_hashes(before, after)

    # Assert
    assert result is expected
