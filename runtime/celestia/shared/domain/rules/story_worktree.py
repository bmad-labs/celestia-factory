"""AD-8's Story worktree and AD-7's Story branch: the folder, the branch and the one reuse rule.

A Story worktree is `work/<lab-id>/story-<story-id>/` on `story/<story-id>-<slug>` (`github_writes.own_branch`
trusts that prefix). A later run cannot know the slug the first run chose, so reuse matches the prefix only:
trashing a worktree because its slug differs would throw away work the Lab already did (D1).
"""

import re
from pathlib import Path

from celestia.shared.domain.constants.branches import SETUP_BRANCH_PREFIX

STORY_FOLDER_PREFIX = "story-"
STORY_BRANCH_PREFIX = "story/"
_LAB_FOLDER = re.compile(r"lab-[1-9][0-9]*")
_NOT_SLUG = re.compile(r"[^a-z0-9]+")


def story_worktree(work: Path, lab_id: str, story_id: str) -> Path:
    """The one folder AD-8 gives a Story: `work/<lab-id>/story-<story-id>/`."""
    return work / lab_id / f"{STORY_FOLDER_PREFIX}{story_id}"


def story_id_of(path: Path) -> str:
    """The Story id a Lab worktree path carries, from its `story-<id>` folder below a `lab-<n>` folder.

    A Lab session writes only inside its own Story worktree, so the folder is the whole answer: it keeps
    the id whole, where the branch slug cannot be split off an id that holds hyphens or a dot (D2). A path
    that nests one worktree inside another answers the deepest pair, which is the one the write lands in.
    Any other layout answers "", which the guard reads as "no Story of its own" (fail closed).
    """
    parts = Path(path).parts
    found = ""
    for index in range(len(parts) - 1):
        if not _LAB_FOLDER.fullmatch(parts[index]):
            continue
        folder = parts[index + 1]
        if not folder.startswith(STORY_FOLDER_PREFIX):
            continue
        story_id = folder.removeprefix(STORY_FOLDER_PREFIX)
        if story_id:
            found = story_id
    return found


def story_branch(story_id: str, slug: str) -> str:
    """The one branch AD-7 gives a Story: `story/<story-id>-<slug>`."""
    return f"{STORY_BRANCH_PREFIX}{story_id}-{slug}"


def branch_is_ours(story_id: str, branch: str | None, setup: bool = False) -> bool:
    """True when `branch` is a branch of this Story; the slug the first run chose never has to match.

    `setup` also accepts a `setup/` branch, because a Setup Story starts on `main` and its name carries
    no Story id. Its own worktree is where the runner reads it, so no other Story's branch can answer.
    """
    if branch is None:
        return False
    if branch.startswith(f"{STORY_BRANCH_PREFIX}{story_id}-"):
        return True
    return setup and branch.startswith(SETUP_BRANCH_PREFIX)


def slug_of(title: str) -> str:
    """The slug of a Story title: its lowercase words joined by single hyphens."""
    return _NOT_SLUG.sub("-", title.casefold()).strip("-")
