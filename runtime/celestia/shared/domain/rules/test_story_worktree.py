from pathlib import Path

import pytest

from celestia.shared.domain.rules.setup_worktree import recorded_worktree_branch
from celestia.shared.domain.rules.story_worktree import (
    branch_is_ours,
    slug_of,
    story_branch,
    story_id_of,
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
    ("path", "story_id"),
    [
        (f"{WORK}/lab-1/story-4-3", "4-3"),
        (f"{WORK}/lab-12/story-1-2", "1-2"),
        (f"{WORK}/lab-1/story-add-login.1", "add-login.1"),
        (f"{WORK}/lab-1/story-4-3/", "4-3"),
        (f"{WORK}/lab-1/story-4-3/src/auth/lock.py", "4-3"),
        (f"{WORK}/lab-1/story-4-3/nested/lab-2/story-9-9", "9-9"),
        (f"{WORK}/lab-1/story-4-3/nested/lab-2/story-9-9/src/a.py", "9-9"),
        (f"{WORK}/lab-1/story-4-3/nested/lab-2", "4-3"),
        ("work/lab-1/story-4-3", "4-3"),
        (WORK, ""),
        (f"{WORK}/story-4-3", ""),
        (f"{WORK}/lab-1/not-a-story", ""),
        (f"{WORK}/lab-x/story-4-3", ""),
        (f"{WORK}/lab-0/story-4-3", ""),
        (f"{WORK}/lab-1/story-", ""),
        (f"{WORK}/lab-1/story-4-3-src", "4-3-src"),
    ],
)
def test_should_read_the_story_id_when_the_path_is_a_lab_story_worktree(path, story_id):
    # Arrange
    given = Path(path)

    # Act
    answer = story_id_of(given)

    # Assert
    assert answer == story_id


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


def test_should_accept_only_the_recorded_setup_branch_when_a_setup_branch_is_asked_about():
    # Arrange
    target = branch_is_ours

    # Act
    answers = (
        target("4-3", "setup/ci-workflow", "setup/ci-workflow"),
        target("4-3", "setup/other-workflow", "setup/ci-workflow"),
        target("4-3", "setup/ci-workflow"),
    )

    # Assert
    assert answers == (True, False, False)


@pytest.mark.parametrize(
    ("entry", "branch"),
    [
        (
            {"path": f"{WORK}/lab-1/story-4-3", "kind": "story", "branch": "story/4-3-build"},
            "story/4-3-build",
        ),
        ({"path": f"{WORK}/lab-1/story-4-3", "kind": "setup", "branch": "setup/ci"}, "setup/ci"),
        ({"path": f"{WORK}/lab-1/story-4-3", "kind": "story", "branch": ""}, None),
        ({"path": f"{WORK}/lab-1/story-4-3", "kind": "story", "branch": 7}, None),
        ({"path": f"{WORK}/lab-1/story-4-3", "kind": "story"}, None),
        ({"path": f"{WORK}/lab-2/story-4-3", "kind": "story", "branch": "story/4-3-build"}, None),
    ],
)
def test_should_answer_the_recorded_branch_when_the_worktrees_entry_names_one(entry, branch):
    # Arrange
    target = recorded_worktree_branch
    document = {"worktrees": [entry]}
    worktree = Path(f"{WORK}/lab-1/story-4-3")

    # Act
    answer = target(document, worktree)

    # Assert
    assert answer == branch


def test_should_answer_no_branch_when_the_worktrees_record_is_not_a_document():
    # Arrange
    target = recorded_worktree_branch

    # Act
    answer = target(None, Path(f"{WORK}/lab-1/story-4-3"))

    # Assert
    assert answer is None
