"""AD-9, AD-23: the Protected paths a Role may write in its own worktree.

The Role picks the AD-23 row; the worktree's branch narrows it: `setup/*` adds the Setup row's globs,
`blueprint/*` allows the Blueprint Change row's globs and nothing else, and every other branch,
including none, keeps the Role's own row. Ticket Tree files are not Protected, so the `blueprint/*`
rule answers before the Protected check.

A Lab Role -- `Role.DEV` or `Role.VALIDATOR` -- writes no Ticket Tree file but its own Story's spec,
`epic-*-context.md` included (AD-9, R56). The Story id comes from the `story-<id>` folder of the
worktree, and a path with no such folder keeps no Story of its own, so every Ticket Tree path is
refused (fail closed).
"""

import posixpath
import re
from pathlib import Path, PurePosixPath

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.story_spec import (
    PROJECT_FLOW,
    QUICK_FLOW,
    spec_folder,
    spec_pattern,
)
from celestia.shared.domain.rules.story_worktree import story_id_of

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

# AD-9, AD-23 Blueprint Change row: the PO writes scope, the Architect writes design. `WRITABLE` names
# the shared tuples, so a change to a row happens once.
PO_SCOPE = (f"{BLUEPRINT}/intent/**", f"{BLUEPRINT}/prds/**")
# `bmad-correct-course` writes its proposal at the Blueprint root, on whichever Role runs it.
CHANGE_PROPOSAL = f"{BLUEPRINT}/sprint-change-proposal-*.md"
PO_BLUEPRINT = (*PO_SCOPE, f"{BLUEPRINT}/holdouts/**", CHANGE_PROPOSAL)
ARCHITECT_BLUEPRINT = (f"{BLUEPRINT}/architecture/**", f"{BLUEPRINT}/design/**", CHANGE_PROPOSAL)

# AD-9: the Ticket Tree files of the PO's rows. They are not Protected, so `may_write` reaches them before
# its Protected check; this tuple composes the PO's row, and a Blueprint Change PR never gets them.
TICKET_TREE = (
    "epics.md",
    f"{BLUEPRINT}/epics.md",
    ".ai-aftifacts/specs/**",
    f"{IMPLEMENTATION}/spec-*.md",
    f"{IMPLEMENTATION}/sprint-status.yaml",
    f"{IMPLEMENTATION}/epic-*-context.md",
    f"{IMPLEMENTATION}/factory-plan.yaml",
)

# AD-23 Retro row: the three outputs a Retro PR carries, and the two of them that are the document itself.
DM_RETRO_DOCUMENTS = (
    f"{IMPLEMENTATION}/epic-*-retro-*.md",
    ".ai-aftifacts/specs/*/RETROSPECTIVE.md",
)
DM_SPRINT_STATUS = f"{IMPLEMENTATION}/sprint-status.yaml"
DM_RETRO_OUTPUTS = (*DM_RETRO_DOCUMENTS, DM_SPRINT_STATUS)

# AD-23 rows; only the Protected globs above change an answer. The Ticket Tree entries are not Protected,
# so every Role reaches them with the second half of `may_write`.
WRITABLE: dict[Role, tuple[str, ...]] = {
    Role.PO: (*TICKET_TREE, *PO_SCOPE),
    Role.ARCHITECT: ARCHITECT_BLUEPRINT,
    Role.DELIVERY_MANAGER: DM_RETRO_OUTPUTS,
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

# AD-23 Blueprint Change row: the Blueprint globs alone. No other Role has a row, so it writes none of them.
BLUEPRINT_BRANCH = "blueprint/"
BLUEPRINT_WRITABLE: dict[Role, tuple[str, ...]] = {
    Role.PO: PO_BLUEPRINT,
    Role.ARCHITECT: ARCHITECT_BLUEPRINT,
}

# AD-9: the two Roles that run in a Lab. They hold no AD-23 Ticket Tree row, so the guard reads their own
# Story spec instead; the PO and the Delivery Manager keep theirs.
LAB_ROLES = (Role.DEV, Role.VALIDATOR)
# Claude Code's scratchpad folder slug: every non-alphanumeric becomes `-`, and a slug past this length
# is cut and suffixed with `-<hash>` (BH F2, measured on the 2.1.308 bundle).
SCRATCHPAD_SLUG_LIMIT = 200
_NOT_ALPHANUMERIC = re.compile(r"[^A-Za-z0-9]")


def _scratchpad_slug(cwd: str) -> str:
    """The folder Claude Code derives from a session's working directory."""
    return _NOT_ALPHANUMERIC.sub("-", cwd)


def inside_worktree(worktree: Path, path: Path) -> bool:
    """True when `path` is below `worktree`, as written or once resolved (AD-9)."""
    return _relative(worktree, path) is not None


def is_own_scratchpad(path: Path, cwd: Path, session_id: str, root: Path) -> bool:
    """True when `path` sits under the session's own Claude Code scratchpad folder (R4).

    Claude Code names that folder `<root>/<slug of cwd>/<session_id>/scratchpad`, where the slug turns
    every character outside `[A-Za-z0-9]` into `-` and cuts a slug longer than 200 characters with a
    hash suffix (BH F2/F4). Anything below the folder belongs to the session. Both the path and the root
    are resolved, so a `/var` ↔ `/private/var` difference and a symlink out of the folder compare as the
    filesystem does (BH F3).
    """
    base = root.resolve(strict=False)
    candidate = Path(path).resolve(strict=False)
    if not candidate.is_relative_to(base):
        return False
    parts = candidate.relative_to(base).parts
    # `<slug>/<session_id>/scratchpad/<at least one file>`: anything below the scratchpad is the session's.
    if len(parts) < 4 or parts[1] != session_id or parts[2] != "scratchpad":
        return False
    slug = _scratchpad_slug(str(cwd))
    if len(slug) <= SCRATCHPAD_SLUG_LIMIT:
        return parts[0] == slug
    return parts[0].startswith(f"{slug[:SCRATCHPAD_SLUG_LIMIT]}-")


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
    or empty branch keeps the Role's row, which is the fail-closed answer, and a `blueprint/*` branch
    allows the Role's Blueprint globs and nothing else. A Lab Role reaches no Ticket Tree file but the spec
    of the Story its worktree folder names, and no folder means none.
    """
    relative = _relative(worktree, path)
    if relative is None:
        return False
    return _allowed(
        relative,
        story_id_of(worktree.resolve(strict=False)),
        role,
        priorities,
        wiki,
        branch,
        setup_spec=True,
    )


def story_pr_offenders(
    paths: tuple[str, ...] | list[str],
    story_id: str,
    branch: str,
    priorities: str,
    wiki: str,
) -> tuple[str, ...]:
    """Every path a Story PR changes that the Dev Agent's AD-23 row refuses, in the order given.

    The grade reads this over the PR's changed paths, so a Protected path outside the row makes it Bronze
    before the merge path ever runs. A path outside the repository, or an empty one, is refused too.
    """
    offenders = []
    for path in paths:
        relative = _relative_text(path)
        if relative is None or not _allowed(
            relative, story_id, Role.DEV, priorities, wiki, branch, setup_spec=False
        ):
            offenders.append(path)
    return tuple(offenders)


def setup_pr_offenders(paths: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """Every path that is a Ticket Tree file, in the order given (AD-23).

    A Setup PR carries product files only, so any Ticket Tree path refuses the push. A path outside the
    repository, or an empty one, is refused too.
    """
    offenders = []
    for path in paths:
        relative = _relative_text(path)
        if relative is None or _matches(relative, TICKET_TREE):
            offenders.append(path)
    return tuple(offenders)


def _allowed(
    relative: PurePosixPath,
    story_id: str,
    role: Role,
    priorities: str,
    wiki: str,
    branch: str,
    setup_spec: bool,
) -> bool:
    """One relative path against the guard, the configured paths and the Role's AD-23 row.

    `setup_spec` separates the write from the PR: a Dev Agent may write its own Story spec in a setup
    worktree (the flip stays uncommitted), while a setup PR still carries product files only (AD-23, J13).
    """
    if _matches(relative, GUARD_FILES):
        return False
    if _matches(relative, _path_globs(priorities)) or _matches(relative, _path_globs(wiki)):
        return False
    # A Blueprint Change PR writes Blueprint globs only (AD-23): the row answers here, before the
    # Protected check can pass a Ticket Tree or any other plain file.
    if branch.casefold().startswith(BLUEPRINT_BRANCH):
        return _matches(relative, BLUEPRINT_WRITABLE.get(role, ()))
    if not _matches(relative, PROTECTED):
        # A Lab run writes no Ticket Tree file but its own Story spec (AD-9, R56). A Setup PR carries
        # product files only, so the grade still refuses a committed spec (AD-23, J13); the write itself
        # is allowed, because the build flips the spec in the worktree and never commits it.
        if role in LAB_ROLES and _matches(relative, TICKET_TREE):
            own = _own_spec(relative, story_id)
            return own and (setup_spec or not branch.casefold().startswith(SETUP))
        return True
    return _matches(relative, _row(role, branch))


def _own_spec(relative: PurePosixPath, story_id: str) -> bool:
    """True when `relative` is the spec of `story_id`, in the layout `story_spec` names for its flow.

    A quick-flow Story id is `<spec-slug>.<id>`, so its unit folder is `spec-<spec-slug>` and its file
    starts `<id>-`: both halves come from `story_spec`, so neither rule can drift from the other.
    """
    if not story_id:
        return False
    own = story_id.casefold()
    # Only a quick-flow Story id holds the dot that separates its unit from its number (AD-6).
    layouts = [(PROJECT_FLOW, own)]
    if "." in own:
        layouts.append((QUICK_FLOW, f"spec-{own.split('.', 1)[0]}"))
    return any(
        relative.full_match((spec_folder(flow, unit_id) / spec_pattern(flow, own)).as_posix())
        for flow, unit_id in layouts
    )


def _row(role: Role, branch: str) -> tuple[str, ...]:
    """The AD-23 row the branch selects: `setup/*` adds the Setup globs, any other branch adds none."""
    writable = WRITABLE.get(role, ())
    if branch.startswith(SETUP):
        return writable + SETUP_WRITABLE.get(role, ())
    return writable


def _relative(worktree: Path, path: Path) -> PurePosixPath | None:
    """`path` below `worktree`, case-folded; None when it is outside, as written or once resolved.

    A symlink the worktree holds must not reach a file the Role may not write, so the resolved target
    answers, and the path as written stays a second guard.
    """
    written = _below(worktree, path)
    resolved = _below(worktree.resolve(strict=False), (worktree / path).resolve(strict=False))
    return resolved if written is not None and resolved is not None else None


def _relative_text(path: str) -> PurePosixPath | None:
    """A repository-relative path as the globs compare it; None when it escapes the repository."""
    candidate = PurePosixPath(posixpath.normpath(path))
    if candidate.is_absolute() or ".." in candidate.parts or candidate.as_posix() == ".":
        return None
    return PurePosixPath(candidate.as_posix().casefold())


def _below(worktree: Path, path: Path) -> PurePosixPath | None:
    """`path` below `worktree` as text, case-folded; None when it is outside."""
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
