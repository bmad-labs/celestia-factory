"""AD-8's Story worktree and AD-7's Story branch: the folder, the branch and the one reuse rule.

A Story worktree is `work/<lab-id>/story-<story-id>/` on `story/<story-id>-<slug>` (`github_writes.own_branch`
trusts that prefix). A later run cannot know the slug the first run chose, so reuse matches the prefix only:
trashing a worktree because its slug differs would throw away work the Lab already did (D1).
"""

import re
from pathlib import Path

STORY_FOLDER_PREFIX = "story-"
STORY_BRANCH_PREFIX = "story/"
_NOT_SLUG = re.compile(r"[^a-z0-9]+")


def story_worktree(work: Path, lab_id: str, story_id: str) -> Path:
    """The one folder AD-8 gives a Story: `work/<lab-id>/story-<story-id>/`."""
    return work / lab_id / f"{STORY_FOLDER_PREFIX}{story_id}"


def story_branch(story_id: str, slug: str) -> str:
    """The one branch AD-7 gives a Story: `story/<story-id>-<slug>`."""
    return f"{STORY_BRANCH_PREFIX}{story_id}-{slug}"


def branch_is_ours(story_id: str, branch: str | None) -> bool:
    """True when `branch` is a branch of this Story; the slug the first run chose never has to match."""
    return branch is not None and branch.startswith(f"{STORY_BRANCH_PREFIX}{story_id}-")


def slug_of(title: str) -> str:
    """The slug of a Story title: its lowercase words joined by single hyphens."""
    return _NOT_SLUG.sub("-", title.casefold()).strip("-")
