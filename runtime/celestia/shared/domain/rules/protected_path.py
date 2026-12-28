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
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.story_spec import (
    PROJECT_FLOW,
    QUICK_FLOW,
    spec_folder,
    spec_pattern,
)
from celestia.shared.domain.rules.story_worktree import STORY_BRANCH_PREFIX, story_id_of
from celestia.shared.domain.types.product_layout import ProductLayout

# AD-9: the Protected globs beside the Blueprint's, which `ProductLayout.protected_blueprint` names.
FACTORY_PROTECTED = (
    ".factory-runtime/**",
    ".claude/**",
    ".mcp.json",
    "_bmad/custom/**",
    ".github/workflows/**",
)

# The live guard: refused to every Role, because a session runs an edited `--settings` file at once (AD-9).
# The rest of `.factory-runtime/` stays inside the Operations Director's Proposal row.
GUARD_FILES = (".claude/settings*.json",)

# AD-23 Setup row: "as Story, plus `.github/workflows/**` and `.factory-runtime/config/**`". Only the
# Dev Agent authors a setup Story, so only its row grows.
SETUP = "setup/"
SETUP_WRITABLE: dict[Role, tuple[str, ...]] = {
    Role.DEV: (".github/workflows/**", ".factory-runtime/config/**"),
}

BLUEPRINT_BRANCH = "blueprint/"
PROPOSAL_BRANCH = "proposal/"
RUNTIME = (".factory-runtime/**",)

# AD-9: the only part of the repository a Proposal may change without the User.
PROPOSAL_FREE = (*RUNTIME, ".claude/**", "_bmad/custom/**")

# AD-9: the merge, approval, guard, budget, token and deploy code, and every setting. A change here could
# take a decision away from the User, so it never merges without them.
USER_ONLY = (
    ".github/workflows/**",
    *GUARD_FILES,
    ".mcp.json",
    ".factory-runtime/config/**",
    ".factory-runtime/settings/**",
    ".factory-runtime/sandbox/**",
    *(
        f".factory-runtime/celestia/{path}"
        for path in (
            "apps/factory_exec.py",
            "apps/hook_app.py",
            "modules/guarding/**",
            "modules/control/**",
            "modules/metering/**",
            "modules/help/usecases/record_decision_usecase.py",
            "modules/help/models/requests/record_decision_request.py",
            "modules/publishing/commands/handlers/publish_wiki_handler.py",
            "modules/sessions/commands/handlers/launch_session_handler.py",
            "modules/delivery/commands/handlers/sync_staging_handler.py",
            "modules/delivery/usecases/execute_request_usecase.py",
            "modules/delivery/usecases/merge_proposal_usecase.py",
            "modules/delivery/usecases/pr_merge.py",
            "modules/delivery/usecases/report_changes_usecase.py",
            "modules/story/usecases/submit_verdict_usecase.py",
            "shared/config/**",
            "shared/transports/hooks/**",
            "shared/transports/rpc/rpc_server.py",
            "shared/api/impl/claude_cli_process_api.py",
            "shared/domain/constants/limits.py",
            "shared/domain/entities/budget.py",
            "shared/api/impl/github_app_token_api.py",
            "shared/api/impl/macos_launchd_api.py",
            "shared/api/impl/runtime_start_check.py",
            "shared/files/repositories/file_runtime_repository.py",
            "shared/domain/rules/agent_command_catalog.py",
            "shared/domain/rules/agent_commands.py",
            "shared/domain/rules/diff_paths.py",
            "shared/domain/rules/done_commit.py",
            "shared/domain/rules/protected_path.py",
            "shared/domain/rules/holdout_path.py",
            "shared/domain/rules/gh_write_command.py",
            "shared/domain/rules/kill_by_name.py",
            "shared/domain/rules/whole_disk_search.py",
            "shared/domain/rules/plan_pr_only.py",
            "shared/domain/rules/retro_pr_only.py",
            "shared/domain/types/guard_paths.py",
            "shared/domain/types/product_layout.py",
            "shared/domain/rules/pr_grade.py",
            "shared/domain/rules/risk_flags.py",
            "shared/domain/rules/decision.py",
            "shared/domain/rules/plan_change.py",
            "shared/domain/rules/approved_by.py",
            "shared/domain/rules/budget_guard.py",
            "shared/domain/rules/can_claim.py",
            "shared/domain/rules/quality_contract.py",
            "shared/domain/rules/render_settings.py",
            "shared/domain/rules/session_environment.py",
            "shared/domain/rules/staging_move.py",
            "shared/domain/rules/bind_caller.py",
            "shared/domain/rules/github_writes.py",
            "shared/domain/rules/review_verdict.py",
            "shared/domain/rules/review_packet.py",
        )
    ),
)


def protected(layout: ProductLayout) -> tuple[str, ...]:
    """AD-9: the Protected globs, the layout's Blueprint globs first."""
    return (*layout.protected_blueprint, *FACTORY_PROTECTED)


def blueprint_writable(role: Role, layout: ProductLayout) -> tuple[str, ...]:
    """AD-9, AD-23 Blueprint Change row: the PO writes scope and holdouts, the Architect writes design.

    `bmad-correct-course` writes its proposal at the planning root, on whichever Role runs it. No other
    Role has a row, so it writes none of the Blueprint globs.
    """
    if role is Role.PO:
        return (*layout.scope_globs, f"{layout.holdouts_folder}/**", layout.change_proposal)
    if role is Role.ARCHITECT:
        return (*layout.design_globs, layout.change_proposal)
    return ()


def retro_documents(layout: ProductLayout) -> tuple[str, ...]:
    """AD-23 Retro row: the two outputs that are the retrospective document itself."""
    return (layout.epic_retro, layout.quick_retro)


def retro_outputs(layout: ProductLayout) -> tuple[str, ...]:
    """AD-23 Retro row: the three outputs a Retro PR carries."""
    return (*retro_documents(layout), layout.sprint_status)


def writable(role: Role, layout: ProductLayout) -> tuple[str, ...]:
    """AD-23 rows; only the Protected globs change an answer.

    The Ticket Tree entries are not Protected, so every Role reaches them with the second half of
    `may_write`; the PO's row names them, and a Blueprint Change PR never gets them.
    """
    if role is Role.PO:
        return (*layout.ticket_tree, *layout.scope_globs)
    if role is Role.ARCHITECT:
        return blueprint_writable(role, layout)
    if role is Role.DELIVERY_MANAGER:
        return retro_outputs(layout)
    if role is Role.OPERATIONS_DIRECTOR:
        return (".factory-runtime/**", ".claude/**", "_bmad/custom/**", ".github/workflows/**")
    return ()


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
    *,
    layout: ProductLayout,
) -> bool:
    """True when `role` may write `path` inside `worktree` (AD-9, AD-23).

    `priorities` and `wiki` are the required config paths (`user_priorities_path`, `factory_wiki_path`,
    `""` for a key the config leaves empty); both are refused to every Role. A path outside `worktree`
    is refused: a session writes only its own worktree. `branch` is the worktree's branch; an unknown
    or empty branch keeps the Role's row, which is the fail-closed answer, and a `blueprint/*` branch
    allows the Role's Blueprint globs and nothing else. A Lab Role reaches no Ticket Tree file but the spec
    of the Story its worktree folder names, and no folder means none. On a `story/*` branch the Dev Agent
    also writes the technical design: the hook has no YAML reader for the Story's `touches`, so the grade
    holds the PR to them.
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
        layout,
        setup_spec=True,
        touches=("**",),
    )


def story_pr_offenders(
    paths: tuple[str, ...] | list[str],
    story_id: str,
    branch: str,
    priorities: str,
    wiki: str,
    layout: ProductLayout,
    touches: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Every path a Story PR changes that the Dev Agent's AD-23 row refuses, in the order given.

    The grade reads this over the PR's changed paths, so a Protected path outside the row makes it Bronze
    before the merge path ever runs. A path outside the repository, or an empty one, is refused too.
    `touches` is the Story's plan entry: a technical design file passes only where it names that file.
    """
    offenders = []
    for path in paths:
        relative = _relative_text(path)
        if relative is None or not _allowed(
            relative,
            story_id,
            Role.DEV,
            priorities,
            wiki,
            branch,
            layout,
            setup_spec=False,
            touches=touches,
        ):
            offenders.append(path)
    return tuple(offenders)


def is_blueprint_file(path: str, layout: ProductLayout) -> bool:
    """True when `path` is a repo-relative file the Protected Blueprint globs match (AD-9).

    The guard's own match decides, case-folded; a path with a `..` part is never one, even when it
    normalizes back into the Blueprint.
    """
    if ".." in PurePosixPath(path).parts:
        return False
    relative = _relative_text(path)
    return relative is not None and _matches(relative, layout.protected_blueprint)


def user_only_path(branch: str, paths: Sequence[str], layout: ProductLayout) -> str | None:
    """The first path of a Proposal or a Blueprint Change that only the User may merge, or None (AD-9).

    A Proposal is free inside the Factory's own folders, a Blueprint Change inside the design. The scope
    and the holdouts stay with the User also when a configured design folder holds them. Any other branch
    is the User's whole.
    """
    for path in paths:
        relative = _relative_text(path)
        if relative is None:
            return path
        if branch.startswith(PROPOSAL_BRANCH):
            free = _matches(relative, PROPOSAL_FREE) and not _matches(relative, USER_ONLY)
        elif branch.startswith(BLUEPRINT_BRANCH):
            scope = (*layout.scope_globs, f"{layout.holdouts_folder}/**")
            free = _matches(relative, (*layout.design_globs, layout.change_proposal)) and not _matches(
                relative, scope
            )
        else:
            free = False
        if not free:
            return path
    return None


def changes_runtime(paths: Sequence[str]) -> bool:
    """True when a path is part of the runtime the runner deploys, so it needs a start check (AD-9)."""
    return any(_matches(PurePosixPath(path.casefold()), RUNTIME) for path in paths)


def setup_pr_offenders(paths: tuple[str, ...] | list[str], layout: ProductLayout) -> tuple[str, ...]:
    """Every path that is a Ticket Tree file, in the order given (AD-23).

    A Setup PR carries product files only, so any Ticket Tree path refuses the push. A path outside the
    repository, or an empty one, is refused too.
    """
    offenders = []
    for path in paths:
        relative = _relative_text(path)
        if relative is None or _matches(relative, layout.ticket_tree):
            offenders.append(path)
    return tuple(offenders)


def _allowed(
    relative: PurePosixPath,
    story_id: str,
    role: Role,
    priorities: str,
    wiki: str,
    branch: str,
    layout: ProductLayout,
    setup_spec: bool,
    touches: tuple[str, ...],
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
        return _matches(relative, blueprint_writable(role, layout))
    if not _matches(relative, protected(layout)):
        # A Lab run writes no Ticket Tree file but its own Story spec (AD-9, R56). A Setup PR carries
        # product files only, so the grade still refuses a committed spec (AD-23, J13); the write itself
        # is allowed, because the build flips the spec in the worktree and never commits it.
        if role in LAB_ROLES and _matches(relative, layout.ticket_tree):
            own = _own_spec(relative, story_id, layout)
            return own and (setup_spec or not branch.casefold().startswith(SETUP))
        return True
    if role is Role.DEV and branch.startswith(STORY_BRANCH_PREFIX):
        named = tuple(glob for entry in touches for glob in _path_globs(entry))
        if _matches(relative, layout.technical_design) and _matches(relative, named):
            return True
    return _matches(relative, _row(role, branch, layout))


def _own_spec(relative: PurePosixPath, story_id: str, layout: ProductLayout) -> bool:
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
        relative.full_match(
            (spec_folder(flow, unit_id, layout) / spec_pattern(flow, own, layout)).as_posix().casefold()
        )
        for flow, unit_id in layouts
    )


def _row(role: Role, branch: str, layout: ProductLayout) -> tuple[str, ...]:
    """The AD-23 row the branch selects: `setup/*` adds the Setup globs, any other branch adds none."""
    row = writable(role, layout)
    if branch.startswith(SETUP):
        return row + SETUP_WRITABLE.get(role, ())
    return row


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
    """`relative` is case-folded, as APFS compares names, so each glob is folded too."""
    return any(relative.full_match(glob.casefold()) for glob in globs)


def _path_globs(path: str) -> tuple[str, ...]:
    """The globs of one config path: the path itself and everything under it, case-folded as the path is."""
    if not path.strip():
        return ()
    normal = PurePosixPath(posixpath.normpath(path)).as_posix().casefold()
    return (normal, f"{normal}/**")
