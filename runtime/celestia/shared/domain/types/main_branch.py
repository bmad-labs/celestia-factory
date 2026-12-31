import re
from dataclasses import dataclass

from celestia.shared.domain.constants.branches import (
    DEFAULT_MAIN_BRANCH,
    PLAN_BRANCH_PREFIX,
    RETRO_BRANCH_PREFIX,
    SETUP_BRANCH_PREFIX,
    STAGING_BRANCH,
    STATE_BRANCH,
)

# Each `/` part starts with a letter, digit or `_`, so no part is `.`-hidden and the name never reads as
# an option; the character set also keeps the name safe in a URL path and in workflow YAML.
_PART = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
_NAME = re.compile(rf"{_PART}(?:/{_PART})*")
# The Factory's own branches (AD-4, AD-8, AD-23): the main branch is the User's, never one of these.
# Git keeps a ref `a/b` as a file under a folder `a`, so a name that equals, holds or sits under one of
# them cannot exist next to it; macOS folds case in ref paths, so the compare folds case too.
_FACTORY_BRANCHES = (STAGING_BRANCH, STATE_BRANCH, "HEAD")
_FACTORY_FOLDERS = (
    "story",
    SETUP_BRANCH_PREFIX.rstrip("/"),
    PLAN_BRANCH_PREFIX.rstrip("/"),
    RETRO_BRANCH_PREFIX.rstrip("/"),
    "blueprint",
    "proposal",
    "wiki",
)


@dataclass(frozen=True)
class MainBranch:
    """The product branch that plays the role of `main`: `factory.toml` `main_branch` (default `main`).

    Every AD that says `main` means this branch. The Factory deploys from it, cuts and syncs `staging` from
    it, bases Blueprint, Proposal and Setup PRs on it, and watches its head. The User merges into it, and the
    runner does where AD-9 and AD-16 allow.
    """

    name: str = DEFAULT_MAIN_BRANCH

    def __post_init__(self) -> None:
        problem = _problem(self.name)
        if problem is not None:
            raise ValueError(problem)

    @property
    def remote(self) -> str:
        """`origin/<name>`, as the gate and work clones fetch it."""
        return f"origin/{self.name}"

    @property
    def remote_ref(self) -> str:
        """`refs/remotes/origin/<name>`: the full ref, which no local branch name can shadow."""
        return f"refs/remotes/{self.remote}"

    def __str__(self) -> str:
        return self.name


def _problem(name: str) -> str | None:
    """Why `name` cannot be the main branch, or None when it can."""
    if not _NAME.fullmatch(name) or ".." in name or name.endswith((".", ".lock")) or ".lock/" in name:
        return f"{name!r} is not a branch name; use letters, digits, `_`, `.`, `-` and `/` parts"
    if _is_factory_branch(name.casefold()):
        return f"{name!r} is a Factory branch; name the product branch the User merges releases into"
    return None


def _is_factory_branch(folded: str) -> bool:
    for branch in (branch.casefold() for branch in _FACTORY_BRANCHES):
        if folded == branch or folded.startswith(f"{branch}/") or branch.startswith(f"{folded}/"):
            return True
    return any(folded == folder or folded.startswith(f"{folder}/") for folder in _FACTORY_FOLDERS)
