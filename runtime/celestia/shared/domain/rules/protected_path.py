"""AD-9, AD-23: the Protected paths a Role may write in its own worktree.

The Role picks the AD-23 row; the worktree's branch narrows it: `setup/*` adds the Setup row's globs,
and every other branch, including none, keeps the Role's own row.
"""

import posixpath
from pathlib import Path, PurePosixPath

from celestia.shared.domain.enums.role import Role

BLUEPRINT = ".ai-aftifacts/planning-artifacts"
IMPLEMENTATION = ".ai-aftifacts/implementation-artifacts"

# AD-9.
PROTECTED = (
    f"{BLUEPRINT}/intent/**",
    f"{BLUEPRINT}/prds/**",
    f"{BLUEPRINT}/architecture/**",
    f"{BLUEPRINT}/design/**",
    f"{BLUEPRINT}/holdouts/**",
    ".factory-runtime/**",
    ".claude/**",
    ".mcp.json",
    "_bmad/custom/**",
    ".github/workflows/**",
)

# The live guard: refused to every Role, because a session runs an edited `--settings` file at once (AD-9).
# The rest of `.factory-runtime/` stays inside the Operations Director's Proposal row.
GUARD_FILES = (".claude/settings*.json",)

# AD-23 rows; only the Protected globs above change an answer. The Ticket Tree entries are not Protected,
# so every Role reaches them with the second half of `may_write`.
WRITABLE: dict[Role, tuple[str, ...]] = {
    Role.PO: (
        "epics.md",
        f"{BLUEPRINT}/epics.md",
        ".ai-aftifacts/specs/**",
        f"{IMPLEMENTATION}/spec-*.md",
        f"{IMPLEMENTATION}/sprint-status.yaml",
        f"{IMPLEMENTATION}/epic-*-context.md",
        f"{IMPLEMENTATION}/factory-plan.yaml",
        f"{BLUEPRINT}/intent/**",
        f"{BLUEPRINT}/prds/**",
        f"{BLUEPRINT}/holdouts/**",
    ),
    Role.ARCHITECT: (f"{BLUEPRINT}/architecture/**", f"{BLUEPRINT}/design/**"),
    Role.DELIVERY_MANAGER: (
        f"{IMPLEMENTATION}/epic-*-retro-*.md",
        ".ai-aftifacts/specs/*/RETROSPECTIVE.md",
        f"{IMPLEMENTATION}/sprint-status.yaml",
    ),
    Role.REVIEW_LEAD: (),
    Role.VALIDATOR: (),
    Role.OPERATIONS_DIRECTOR: (
        ".factory-runtime/**",
        ".claude/**",
        "_bmad/custom/**",
        ".github/workflows/**",
    ),
    Role.DEV: (),
}

# AD-23 Setup row: "as Story, plus `.github/workflows/**` and `.factory-runtime/config/**`". Only the
# Dev Agent authors a setup Story, so only its row grows.
SETUP = "setup/"
SETUP_WRITABLE: dict[Role, tuple[str, ...]] = {
    Role.DEV: (".github/workflows/**", ".factory-runtime/config/**"),
}


def may_write(
    role: Role,
    worktree: Path,
    path: Path,
    priorities: str,
    wiki: str,
    branch: str = "",
) -> bool:
    """True when `role` may write `path` inside `worktree` (AD-9, AD-23).

    `priorities` and `wiki` are the required config paths (`user_priorities_path`, `factory_wiki_path`,
    `""` for a key the config leaves empty); both are refused to every Role. A path outside `worktree`
    is refused: a session writes only its own worktree. `branch` is the worktree's branch; an unknown
    or empty branch keeps the Role's row, which is the fail-closed answer.
    """
    relative = _relative(worktree, path)
    if relative is None or _matches(relative, GUARD_FILES):
        return False
    if _matches(relative, _path_globs(priorities)) or _matches(relative, _path_globs(wiki)):
        return False
    if not _matches(relative, PROTECTED):
        return True
    return _matches(relative, _row(role, branch))


def _row(role: Role, branch: str) -> tuple[str, ...]:
    """The AD-23 row the branch selects: `setup/*` adds the Setup globs, any other branch adds none."""
    writable = WRITABLE.get(role, ())
    if branch.startswith(SETUP):
        return writable + SETUP_WRITABLE.get(role, ())
    return writable


def _relative(worktree: Path, path: Path) -> PurePosixPath | None:
    """`path` below `worktree`, case-folded; None when it is outside."""
    root = PurePosixPath(posixpath.normpath(str(worktree)))
    candidate = PurePosixPath(posixpath.normpath(str(root / str(path))))
    try:
        below = candidate.relative_to(root)
    except ValueError:
        return None
    # APFS ignores case, so `.Claude/settings.json` is the guard file too.
    return PurePosixPath(below.as_posix().casefold())


def _matches(relative: PurePosixPath, globs: tuple[str, ...]) -> bool:
    return any(relative.full_match(glob) for glob in globs)


def _path_globs(path: str) -> tuple[str, ...]:
    """The globs of one config path: the path itself and everything under it, case-folded as the path is."""
    if not path.strip():
        return ()
    normal = PurePosixPath(posixpath.normpath(path)).as_posix().casefold()
    return (normal, f"{normal}/**")
