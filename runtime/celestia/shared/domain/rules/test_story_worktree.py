from pathlib import Path

import pytest

from celestia.shared.domain.rules.story_worktree import (
    branch_is_ours,
    slug_of,
    story_branch,
    story_worktree,
)

WORK = "/home/.celestia/acme-shop/work"


@pytest.mark.parametrize(
    ("lab_id", "story_id", "path"),
    [
        ("lab-1", "4-3", f"{WORK}/lab-1/story-4-3"),
        ("lab-12", "1-2", f"{WORK}/lab-12/story-1-2"),
        ("lab-1", "add-login.1", f"{WORK}/lab-1/story-add-login.1"),
    ],
)
def test_should_name_the_story_folder_when_a_lab_and_story_are_given(lab_id, story_id, path):
    # Arrange
    work = Path(WORK)

    # Act
    answer = story_worktree(work, lab_id, story_id)

    # Assert
    assert answer.as_posix() == path


@pytest.mark.parametrize(
    ("story_id", "slug", "branch"),
    [
        ("4-3", "dispatch-a-fresh-dev-agent-per-story", "story/4-3-dispatch-a-fresh-dev-agent-per-story"),
        ("1-2", "login-lockout", "story/1-2-login-lockout"),
        ("add-login.1", "add-login", "story/add-login.1-add-login"),
    ],
)
def test_should_name_the_story_branch_when_a_story_and_slug_are_given(story_id, slug, branch):
    # Arrange
    given = (story_id, slug)

    # Act
    answer = story_branch(*given)

    # Assert
    assert answer == branch


@pytest.mark.parametrize(
    ("story_id", "branch", "ours"),
    [
        ("4-3", "story/4-3-dispatch-a-fresh-dev-agent-per-story", True),
        ("4-3", "story/4-3", False),
        ("4-3", "story/4-30-other", False),
        ("4-3", "story/4-2-claim", False),
        ("4-3", "staging", False),
        ("4-3", None, False),
    ],
)
def test_should_match_only_the_story_prefix_when_a_branch_is_asked_about(story_id, branch, ours):
    # Arrange
    given = (story_id, branch)

    # Act
    answer = branch_is_ours(*given)

    # Assert
    assert answer is ours


@pytest.mark.parametrize(
    ("title", "slug"),
    [
        ("Dispatch a fresh Dev Agent per Story", "dispatch-a-fresh-dev-agent-per-story"),
        ("Create and close named Labs", "create-and-close-named-labs"),
        ("Fix: the `login` lockout!", "fix-the-login-lockout"),
        ("  Two  spaces  ", "two-spaces"),
        ("4.3 already has a number", "4-3-already-has-a-number"),
        ("", ""),
    ],
)
def test_should_slugify_the_title_when_a_story_branch_is_built(title, slug):
    # Arrange
    given = title

    # Act
    answer = slug_of(given)

    # Assert
    assert answer == slug
