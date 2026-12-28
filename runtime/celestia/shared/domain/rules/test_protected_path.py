from pathlib import Path

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.protected_path import (
    USER_ONLY,
    changes_runtime,
    inside_worktree,
    is_own_scratchpad,
    may_write,
    setup_pr_offenders,
    story_pr_offenders,
    user_only_path,
)
from celestia.shared.domain.rules.story_spec import spec_folder, spec_pattern
from celestia.shared.domain.rules.story_worktree import story_branch, story_worktree
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout

WORKTREE = Path("/Users/u/.celestia/acme-shop/work/review-lead")
PRIORITIES = "docs/priorities.md"
WIKI = "docs/wiki/"
IN_WORKTREE = WORKTREE / "epics.md"
LAB = WORKTREE.parent / "lab-1" / "story-4-4"
QUICK_LAB = WORKTREE.parent / "lab-1" / "story-password-reset.1"


@pytest.mark.parametrize(
    ("role", "path", "expected"),
    [
        (Role.PO, "epics.md", True),
        (Role.PO, ".ai-aftifacts/planning-artifacts/epics.md", True),
        (Role.PO, ".ai-aftifacts/implementation-artifacts/factory-plan.yaml", True),
        (Role.PO, ".ai-aftifacts/implementation-artifacts/epic-2-context.md", True),
        (Role.PO, ".ai-aftifacts/planning-artifacts/intent/i.md", True),
        (Role.PO, ".ai-aftifacts/planning-artifacts/prds/prd.md", True),
        (Role.PO, ".ai-aftifacts/planning-artifacts/holdouts/HS-7.md", False),
        (Role.PO, ".ai-aftifacts/planning-artifacts/architecture/a.md", False),
        (Role.PO, ".github/workflows/ci.yml", False),
        (Role.ARCHITECT, ".ai-aftifacts/planning-artifacts/architecture/a.md", True),
        (Role.ARCHITECT, ".ai-aftifacts/planning-artifacts/design/d.md", True),
        (Role.ARCHITECT, "src/auth/lock.py", True),
        (Role.ARCHITECT, ".ai-aftifacts/planning-artifacts/intent/i.md", False),
        (Role.DELIVERY_MANAGER, ".ai-aftifacts/implementation-artifacts/epic-1-retro-2026-10-31.md", True),
        (Role.DELIVERY_MANAGER, ".ai-aftifacts/specs/cart/RETROSPECTIVE.md", True),
        (Role.DELIVERY_MANAGER, ".ai-aftifacts/implementation-artifacts/sprint-status.yaml", True),
        (Role.DELIVERY_MANAGER, ".github/workflows/ci.yml", False),
        (Role.OPERATIONS_DIRECTOR, ".github/workflows/ci.yml", True),
        (Role.OPERATIONS_DIRECTOR, "_bmad/custom/bmad-build-auto.toml", True),
        (Role.OPERATIONS_DIRECTOR, ".claude/skills/factory-po/SKILL.md", True),
        (Role.OPERATIONS_DIRECTOR, ".claude/settings.json", False),
        (Role.OPERATIONS_DIRECTOR, ".factory-runtime/config/factory.toml", True),
        (Role.REVIEW_LEAD, ".factory-runtime/config/factory.toml", False),
        (Role.REVIEW_LEAD, ".github/workflows/ci.yml", False),
        (Role.REVIEW_LEAD, ".ai-aftifacts/planning-artifacts/intent/i.md", False),
        (Role.VALIDATOR, ".ai-aftifacts/planning-artifacts/holdouts/HS-7.md", False),
        (Role.DEV, ".ai-aftifacts/planning-artifacts/architecture/a.md", False),
        (Role.DEV, "src/auth/lock.py", True),
        (Role.DEV, "docs/priorities.md", False),
        (Role.DEV, "docs/wiki/index.md", False),
        (Role.PO, "docs/wiki/index.md", False),
    ],
)
def test_should_answer_the_role_row_when_a_path_inside_the_worktree_is_checked(role, path, expected):
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is expected


@pytest.mark.parametrize(
    "path",
    [
        ".claude/settings.json",
        ".claude/settings.local.json",
        ".CLAUDE/settings.json",
        ".claude/settings.bak.json",
    ],
)
def test_should_refuse_a_guard_file_to_every_role_when_the_path_is_a_guard(path):
    # Arrange
    roles = list(Role)
    worktree = WORKTREE

    # Act
    answers = [
        may_write(role, worktree, worktree / path, PRIORITIES, WIKI, layout=DEFAULT_LAYOUT) for role in roles
    ]

    # Assert
    assert answers == [False] * len(roles)


@pytest.mark.parametrize(
    "path",
    ["/etc/passwd", "/Users/u/.celestia/acme-shop/work/po/epics.md", "..", "../po/epics.md"],
)
def test_should_refuse_a_path_outside_the_worktree_when_it_escapes(path):
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(Role.PO, worktree, Path(path), PRIORITIES, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


def test_should_refuse_a_relative_path_outside_the_worktree_when_it_walks_up():
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(Role.PO, worktree, Path("../../po/epics.md"), PRIORITIES, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


@pytest.mark.parametrize(
    ("worktree", "path", "expected"),
    [
        (WORKTREE, WORKTREE / "src/a.py", True),
        (WORKTREE, Path("src/a.py"), True),
        (WORKTREE, WORKTREE / "../po/epics.md", False),
        (WORKTREE, Path("../po/epics.md"), False),
        (WORKTREE, Path("/Users/u/.celestia/acme-shop/work/po/epics.md"), False),
        (WORKTREE, Path("/Users/u/.celestia/acme-shop/work/review-lead-2/a.py"), False),
        (Path("work/review-lead"), Path("src/a.py"), True),
    ],
)
def test_should_answer_whether_the_path_is_inside_the_worktree_when_it_is_checked(worktree, path, expected):
    # Arrange
    tree = worktree

    # Act
    result = inside_worktree(tree, path)

    # Assert
    assert result is expected


SCRATCHPAD_ROOT = Path("/private/tmp/claude-501")
SCRATCHPAD_CWD = Path("/Users/admin/.celestia/bmad-labs/work/operations-director")
SESSION = "b44ce126-d1a5-4465-898a-43a8c562a7ea"
SCRATCHPAD_SLUG = "-Users-admin--celestia-bmad-labs-work-operations-director"


def test_should_allow_a_write_when_the_path_is_the_sessions_own_scratchpad():
    # Arrange
    path = SCRATCHPAD_ROOT / SCRATCHPAD_SLUG / SESSION / "scratchpad" / "report-2026-12-06.md"

    # Act
    result = is_own_scratchpad(path, SCRATCHPAD_CWD, SESSION, SCRATCHPAD_ROOT)

    # Assert
    assert result is True


def test_should_allow_a_nested_write_when_it_stays_under_the_sessions_scratchpad():
    # Arrange
    path = SCRATCHPAD_ROOT / SCRATCHPAD_SLUG / SESSION / "scratchpad" / "sub" / "deep.md"

    # Act
    result = is_own_scratchpad(path, SCRATCHPAD_CWD, SESSION, SCRATCHPAD_ROOT)

    # Assert
    assert result is True


def test_should_refuse_a_nested_write_when_the_scratchpad_belongs_to_another_session():
    # Arrange
    path = SCRATCHPAD_ROOT / SCRATCHPAD_SLUG / ("0" * 8) / "scratchpad" / "sub" / "deep.md"

    # Act
    result = is_own_scratchpad(path, SCRATCHPAD_CWD, SESSION, SCRATCHPAD_ROOT)

    # Assert
    assert result is False


def test_should_refuse_a_write_when_the_scratchpad_belongs_to_another_session():
    # Arrange
    path = SCRATCHPAD_ROOT / SCRATCHPAD_SLUG / ("0" * 8) / "scratchpad" / "report-2026-12-06.md"

    # Act
    result = is_own_scratchpad(path, SCRATCHPAD_CWD, SESSION, SCRATCHPAD_ROOT)

    # Assert
    assert result is False


@pytest.mark.parametrize(
    ("priorities", "wiki", "path"),
    [
        ("docs/priorities.md", "", "docs/priorities.md"),
        ("Docs/Priorities.md", "", "docs/priorities.md"),
        ("docs/priorities.md", "", "DOCS/PRIORITIES.md"),
        ("", "Docs/Wiki/", "docs/wiki/index.md"),
        ("", "docs/wiki/", "docs/wiki/index.md"),
        ("", "docs/wiki", "docs/wiki"),
        ("", "docs/wiki/**", "docs/wiki/index.md"),
    ],
)
def test_should_refuse_the_user_priorities_and_the_wiki_path_to_every_role(priorities, wiki, path):
    # Arrange
    roles = list(Role)
    worktree = WORKTREE

    # Act
    answers = [
        may_write(role, worktree, worktree / path, priorities, wiki, layout=DEFAULT_LAYOUT) for role in roles
    ]

    # Assert
    assert answers == [False] * len(roles)


def test_should_allow_a_ticket_tree_file_when_the_role_row_names_only_protected_globs():
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(
        Role.REVIEW_LEAD,
        worktree,
        WORKTREE / ".ai-aftifacts/epics.md",
        PRIORITIES,
        WIKI,
        layout=DEFAULT_LAYOUT,
    )

    # Assert
    assert result is True


def test_should_allow_nested_source_prose_that_holds_no_protected_folder_name():
    # Arrange
    path = WORKTREE / "src/claude/settings.py"

    # Act
    result = may_write(Role.DEV, WORKTREE, path, PRIORITIES, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_read_the_same_answers_when_the_worktree_is_given_relative():
    # Arrange
    worktree = Path("work/review-lead")

    # Act
    inside = may_write(Role.ARCHITECT, worktree, Path("src/a.py"), PRIORITIES, WIKI, layout=DEFAULT_LAYOUT)
    refused = may_write(
        Role.REVIEW_LEAD, worktree, Path(".github/workflows/ci.yml"), PRIORITIES, WIKI, layout=DEFAULT_LAYOUT
    )

    # Assert
    assert (inside, refused) == (True, False)


def test_should_keep_the_worktree_prefix_when_a_path_shares_its_first_letters():
    # Arrange
    sibling = Path("/Users/u/.celestia/acme-shop/work/review-lead-2/.github/workflows/ci.yml")

    # Act
    result = may_write(Role.REVIEW_LEAD, WORKTREE, sibling, PRIORITIES, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


def test_should_allow_a_path_that_names_the_worktree_itself_when_no_protected_folder_is_named():
    # Arrange
    path = Path("/Users/u/.celestia/acme-shop/work/review-lead/./src/../src/a.py")

    # Act
    result = may_write(Role.REVIEW_LEAD, WORKTREE, path, PRIORITIES, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


@pytest.mark.parametrize(
    ("role", "branch", "path", "expected"),
    [
        (Role.DEV, "setup/ci-workflow", ".factory-runtime/config/factory.toml", True),
        (Role.DEV, "setup/ci-workflow", ".github/workflows/ci.yml", True),
        (Role.DEV, "setup/ci-workflow", "src/auth/lock.py", True),
        (Role.DEV, "story/3-4-setup-stories-first", ".github/workflows/ci.yml", False),
        (Role.DEV, "story/3-4-setup-stories-first", ".factory-runtime/config/factory.toml", False),
        (Role.DEV, "", ".github/workflows/ci.yml", False),
        (Role.DEV, "feature/x", ".github/workflows/ci.yml", False),
        (Role.DEV, "setup/ci-workflow", ".factory-runtime/celestia/app.py", False),
        (Role.DEV, "setup/ci-workflow", ".claude/settings.json", False),
        (Role.PO, "setup/ci-workflow", ".github/workflows/ci.yml", False),
        (Role.OPERATIONS_DIRECTOR, "setup/ci-workflow", ".github/workflows/ci.yml", True),
    ],
)
def test_should_select_the_ad23_row_by_branch_when_the_hook_checks_a_write(role, branch, path, expected):
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI, branch, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is expected


@pytest.mark.parametrize(
    ("role", "path", "expected"),
    [
        (Role.PO, ".ai-aftifacts/planning-artifacts/intent/i.md", True),
        (Role.PO, ".ai-aftifacts/planning-artifacts/prds/prd.md", True),
        (Role.PO, ".ai-aftifacts/planning-artifacts/holdouts/HS-7.md", True),
        (Role.PO, ".ai-aftifacts/planning-artifacts/architecture/a.md", False),
        (Role.PO, ".ai-aftifacts/planning-artifacts/design/d.md", False),
        (Role.ARCHITECT, ".ai-aftifacts/planning-artifacts/architecture/a.md", True),
        (Role.ARCHITECT, ".ai-aftifacts/planning-artifacts/design/d.md", True),
        (Role.ARCHITECT, ".ai-aftifacts/planning-artifacts/intent/i.md", False),
        (Role.ARCHITECT, ".ai-aftifacts/planning-artifacts/holdouts/HS-7.md", False),
        (Role.DEV, ".ai-aftifacts/planning-artifacts/intent/i.md", False),
    ],
)
def test_should_apply_the_blueprint_change_row_when_the_branch_is_a_blueprint_branch(role, path, expected):
    # Arrange
    worktree = WORKTREE
    branch = "blueprint/scope" if role is Role.PO else "blueprint/design"

    # Act
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI, branch, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is expected


def test_should_keep_the_role_row_when_the_branch_is_not_a_blueprint_branch():
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(
        Role.PO,
        worktree,
        worktree / ".ai-aftifacts/planning-artifacts/architecture/a.md",
        PRIORITIES,
        WIKI,
        "plan/epic-3",
        layout=DEFAULT_LAYOUT,
    )

    # Assert
    assert result is False


TICKET_TREE_PATHS = (
    "epics.md",
    ".ai-aftifacts/planning-artifacts/epics.md",
    ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
    ".ai-aftifacts/implementation-artifacts/sprint-status.yaml",
    ".ai-aftifacts/specs/spec-x/SPEC.md",
    ".ai-aftifacts/implementation-artifacts/epic-1-context.md",
)


@pytest.mark.parametrize("role", [Role.PO, Role.ARCHITECT])
@pytest.mark.parametrize("path", TICKET_TREE_PATHS)
def test_should_refuse_every_ticket_tree_path_when_the_branch_is_a_blueprint_branch(role, path):
    # Arrange
    worktree = WORKTREE
    branch = "blueprint/scope" if role is Role.PO else "blueprint/design"

    # Act
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI, branch, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


@pytest.mark.parametrize("path", TICKET_TREE_PATHS)
def test_should_allow_the_ticket_tree_paths_when_the_branch_is_a_plan_branch(path):
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(
        Role.PO, worktree, worktree / path, PRIORITIES, WIKI, "plan/epic-3", layout=DEFAULT_LAYOUT
    )

    # Assert
    assert result is True


@pytest.mark.parametrize(
    "path",
    [
        "epics.md",
        "README.md",
        "runtime/celestia/x.py",
        ".ai-aftifacts/implementation-artifacts/sprint-change-proposal-2026-11-03-x.md",
    ],
)
def test_should_refuse_every_path_outside_the_blueprint_globs_when_the_branch_is_a_blueprint_branch(path):
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(
        Role.PO, worktree, worktree / path, PRIORITIES, WIKI, "Blueprint/scope", layout=DEFAULT_LAYOUT
    )

    # Assert
    assert result is False


def test_should_allow_the_blueprint_glob_when_the_branch_carries_another_case():
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/planning-artifacts/prds/prd.md"

    # Act
    result = may_write(Role.PO, worktree, path, PRIORITIES, WIKI, "Blueprint/scope", layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


CHANGE_PROPOSAL = ".ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-11-03-x.md"


@pytest.mark.parametrize("role", [Role.PO, Role.ARCHITECT])
def test_should_allow_the_change_proposal_at_the_blueprint_root_when_the_branch_is_a_blueprint_branch(role):
    # Arrange
    worktree = WORKTREE
    branch = "blueprint/scope" if role is Role.PO else "blueprint/design"

    # Act
    result = may_write(
        role, worktree, worktree / CHANGE_PROPOSAL, PRIORITIES, WIKI, branch, layout=DEFAULT_LAYOUT
    )

    # Assert
    assert result is True


def test_should_refuse_the_change_proposal_under_implementation_artifacts_on_a_blueprint_branch():
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/implementation-artifacts/sprint-change-proposal-2026-11-03-x.md"

    # Act
    result = may_write(Role.PO, worktree, path, PRIORITIES, WIKI, "blueprint/scope", layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


@pytest.mark.parametrize("branch", ["story/1-1-login", "plan/epic-3"])
def test_should_refuse_a_holdout_draft_when_the_branch_is_not_a_blueprint_branch(branch):
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/planning-artifacts/holdouts/HS-7.md"

    # Act
    result = may_write(Role.PO, worktree, path, PRIORITIES, WIKI, branch, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


def test_should_allow_a_prd_when_the_branch_is_a_plan_branch():
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/planning-artifacts/prds/prd.md"

    # Act
    result = may_write(Role.PO, worktree, path, PRIORITIES, WIKI, "plan/epic-3", layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_allow_a_story_its_own_spec_when_the_branch_is_a_story_branch():
    # Arrange
    worktree = WORKTREE.parent / "lab-1" / "story-1-1"
    path = worktree / ".ai-aftifacts/implementation-artifacts/spec-1-1-login.md"

    # Act
    result = may_write(Role.DEV, worktree, path, PRIORITIES, WIKI, "story/1-1-login", layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


LAB_TICKET_TREE_PATHS = (
    "epics.md",
    ".ai-aftifacts/planning-artifacts/epics.md",
    ".ai-aftifacts/implementation-artifacts/epic-4-context.md",
    ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
    ".ai-aftifacts/implementation-artifacts/sprint-status.yaml",
    ".ai-aftifacts/implementation-artifacts/spec-4-3-claim-the-next-ready-story.md",
    ".ai-aftifacts/implementation-artifacts/spec-4-40-other.md",
    ".ai-aftifacts/specs/spec-cart/SPEC.md",
    ".ai-aftifacts/specs/spec-password-reset/stories/2-another-story.md",
)


@pytest.mark.parametrize("role", [Role.DEV, Role.VALIDATOR])
@pytest.mark.parametrize(
    ("worktree", "path"),
    [
        (LAB, ".ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds.md"),
        (LAB, ".ai-aftifacts/implementation-artifacts/spec-4-4-other-slug.md"),
        (LAB, "src/auth/lock.py"),
        (QUICK_LAB, ".ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md"),
    ],
)
def test_should_allow_a_lab_roles_own_paths_when_the_worktree_names_the_story(role, worktree, path):
    # Arrange
    given = (worktree, worktree / path)

    # Act
    result = may_write(role, given[0], given[1], PRIORITIES, WIKI, "story/4-4-build", layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


@pytest.mark.parametrize("role", [Role.DEV, Role.VALIDATOR])
@pytest.mark.parametrize("path", LAB_TICKET_TREE_PATHS)
def test_should_refuse_a_ticket_tree_path_when_a_lab_role_writes_another_storys_file(role, path):
    # Arrange
    worktree = LAB

    # Act
    result = may_write(
        role, worktree, worktree / path, PRIORITIES, WIKI, "story/4-4-build", layout=DEFAULT_LAYOUT
    )

    # Assert
    assert result is False


@pytest.mark.parametrize("role", [Role.DEV, Role.VALIDATOR])
@pytest.mark.parametrize(
    "path",
    [
        ".ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds.md",
        ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
    ],
)
def test_should_refuse_every_ticket_tree_path_when_the_worktree_names_no_story(role, path):
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(
        role, worktree, worktree / path, PRIORITIES, WIKI, "story/4-4-build", layout=DEFAULT_LAYOUT
    )

    # Assert
    assert result is False


@pytest.mark.parametrize("role", [Role.DEV, Role.VALIDATOR])
@pytest.mark.parametrize(
    ("worktree", "path", "expected"),
    [
        (QUICK_LAB, ".ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md", True),
        (QUICK_LAB, ".ai-aftifacts/specs/spec-cart/stories/1-other.md", False),
        (QUICK_LAB, ".ai-aftifacts/specs/spec-cart/stories/SPEC.md", False),
        (LAB, ".ai-aftifacts/specs/spec-cart/stories/4-other.md", False),
    ],
)
def test_should_own_only_the_quick_spec_of_its_unit_when_a_lab_role_writes_one(
    role, worktree, path, expected
):
    # Arrange
    story_id = "password-reset.1" if worktree == QUICK_LAB else "4-4"

    # Act
    result = may_write(
        role,
        worktree,
        worktree / path,
        PRIORITIES,
        WIKI,
        story_branch(story_id, "build"),
        layout=DEFAULT_LAYOUT,
    )

    # Assert
    assert result is expected


@pytest.mark.parametrize(
    ("lab_id", "story_id", "flow", "unit_id"),
    [
        ("lab-1", "4-4", "project", "epic-4"),
        ("lab-1", "add-login.1", "quick", "spec-add-login"),
    ],
)
def test_should_allow_the_spec_when_the_worktree_and_the_spec_name_come_from_their_rules(
    lab_id, story_id, flow, unit_id
):
    # Arrange
    worktree = story_worktree(WORKTREE.parent, lab_id, story_id)
    name = spec_pattern(flow, story_id, DEFAULT_LAYOUT).replace("*", "a-slug")
    path = worktree / spec_folder(flow, unit_id, DEFAULT_LAYOUT) / name

    # Act
    result = may_write(
        Role.DEV, worktree, path, PRIORITIES, WIKI, story_branch(story_id, "a-slug"), layout=DEFAULT_LAYOUT
    )

    # Assert
    assert result is True


def test_should_allow_its_own_spec_when_the_worktree_is_an_alias_of_the_story_folder(tmp_path):
    # Arrange
    story = tmp_path / "work" / "lab-1" / "story-4-4"
    story.mkdir(parents=True)
    alias = tmp_path / "work" / "current"
    alias.symlink_to(story, target_is_directory=True)
    spec = alias / ".ai-aftifacts" / "implementation-artifacts" / "spec-4-4-a-build.md"

    # Act
    result = may_write(
        Role.DEV, alias, spec, PRIORITIES, WIKI, story_branch("4-4", "a-build"), layout=DEFAULT_LAYOUT
    )

    # Assert
    assert result is True


def test_should_refuse_another_storys_spec_when_the_worktree_is_an_alias(tmp_path):
    # Arrange
    story = tmp_path / "work" / "lab-1" / "story-4-4"
    story.mkdir(parents=True)
    alias = tmp_path / "work" / "current"
    alias.symlink_to(story, target_is_directory=True)
    spec = alias / ".ai-aftifacts" / "implementation-artifacts" / "spec-4-3-a-build.md"

    # Act
    result = may_write(
        Role.DEV, alias, spec, PRIORITIES, WIKI, story_branch("4-4", "a-build"), layout=DEFAULT_LAYOUT
    )

    # Assert
    assert result is False


def test_should_refuse_a_ticket_tree_file_when_a_symlink_in_the_worktree_reaches_it(tmp_path):
    # Arrange
    worktree = tmp_path / "work" / "lab-1" / "story-4-4"
    worktree.mkdir(parents=True)
    ticket_tree = tmp_path / ".ai-aftifacts" / "implementation-artifacts"
    ticket_tree.mkdir(parents=True)
    (ticket_tree / "epic-4-context.md").write_text("# Epic 4 Context: x\n", encoding="utf-8")
    link = worktree / "notes.md"
    link.symlink_to(ticket_tree / "epic-4-context.md")

    # Act
    result = may_write(Role.DEV, worktree, link, PRIORITIES, WIKI, "story/4-4-build", layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


def test_should_allow_a_source_file_when_the_symlink_stays_inside_the_worktree(tmp_path):
    # Arrange
    worktree = tmp_path / "work" / "lab-1" / "story-4-4"
    (worktree / "src").mkdir(parents=True)
    real = worktree / "src" / "lock.py"
    real.write_text("LOCK = True\n", encoding="utf-8")
    link = worktree / "lock.py"
    link.symlink_to(real)

    # Act
    result = may_write(Role.DEV, worktree, link, PRIORITIES, WIKI, "story/4-4-build", layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_allow_the_path_when_a_dev_path_is_inside_the_row():
    # Arrange
    paths = ("src/auth/lock.py",)

    # Act
    target = story_pr_offenders(paths, "4-4", "story/4-4-build", PRIORITIES, WIKI, DEFAULT_LAYOUT)

    # Assert
    assert target == ()


def test_should_refuse_the_path_when_a_dev_path_is_outside_the_row():
    # Arrange
    paths = (".github/workflows/ci.yml",)

    # Act
    target = story_pr_offenders(paths, "4-4", "story/4-4-build", PRIORITIES, WIKI, DEFAULT_LAYOUT)

    # Assert
    assert target == (".github/workflows/ci.yml",)


def test_should_allow_a_workflow_when_the_branch_is_a_setup_branch():
    # Arrange
    paths = (".github/workflows/ci.yml",)

    # Act
    target = story_pr_offenders(paths, "4-4", "setup/4-4-ci", PRIORITIES, WIKI, DEFAULT_LAYOUT)

    # Assert
    assert target == ()


def test_should_allow_the_storys_own_spec_when_the_story_pr_adds_it():
    # Arrange
    spec = ".ai-aftifacts/implementation-artifacts/spec-4-4-a-build.md"

    # Act
    target = story_pr_offenders((spec,), "4-4", "story/4-4-build", PRIORITIES, WIKI, DEFAULT_LAYOUT)

    # Assert
    assert target == ()


def test_should_refuse_another_storys_spec_when_the_story_pr_adds_it():
    # Arrange
    spec = ".ai-aftifacts/implementation-artifacts/spec-4-3-a-build.md"

    # Act
    target = story_pr_offenders((spec,), "4-4", "story/4-4-build", PRIORITIES, WIKI, DEFAULT_LAYOUT)

    # Assert
    assert target == (spec,)


def test_should_answer_as_before_when_may_write_reads_a_dev_path():
    # Arrange
    worktree = WORKTREE
    path = worktree / "src" / "auth" / "lock.py"

    # Act
    allowed = may_write(Role.DEV, worktree, path, PRIORITIES, WIKI, "story/4-4-build", layout=DEFAULT_LAYOUT)
    refused = may_write(
        Role.DEV, worktree, worktree / "epics.md", PRIORITIES, WIKI, "story/4-4-build", layout=DEFAULT_LAYOUT
    )

    # Assert
    assert (allowed, refused) == (True, False)


def test_should_refuse_a_ticket_tree_file_when_the_branch_is_a_setup_branch():
    # Arrange
    sprint = ".ai-aftifacts/implementation-artifacts/sprint-status.yaml"

    # Act
    target = story_pr_offenders((sprint,), "4-4", "setup/ci-workflow", PRIORITIES, WIKI, DEFAULT_LAYOUT)

    # Assert
    assert target == (sprint,)


@pytest.mark.parametrize(
    "spec",
    [
        LAB / f"{spec_folder('project', '4-4', DEFAULT_LAYOUT)}/spec-4-4-a-build.md",
        QUICK_LAB / f"{spec_folder('quick', 'spec-password-reset', DEFAULT_LAYOUT)}/1-a-build.md",
    ],
)
def test_should_allow_the_storys_own_spec_when_the_branch_is_a_setup_branch(spec):
    # Arrange
    worktree = QUICK_LAB if spec.is_relative_to(QUICK_LAB) else LAB

    # Act
    allowed = may_write(
        Role.DEV, worktree, spec, PRIORITIES, WIKI, "setup/ci-workflow", layout=DEFAULT_LAYOUT
    )

    # Assert
    assert allowed is True


def test_should_refuse_the_storys_own_spec_when_a_setup_pr_carries_it():
    # Arrange
    spec = ".ai-aftifacts/implementation-artifacts/spec-4-4-a-build.md"

    # Act
    offenders = story_pr_offenders((spec,), "4-4", "setup/ci-workflow", PRIORITIES, WIKI, DEFAULT_LAYOUT)

    # Assert
    assert offenders == (spec,)


def test_should_name_each_ticket_tree_path_when_setup_offenders_are_read():
    # Arrange
    paths = (
        ".ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md",
        ".ai-aftifacts/implementation-artifacts/spec-4-2-x.md",
        "epics.md",
        ".ai-aftifacts/implementation-artifacts/sprint-status.yaml",
        "../escape.md",
    )

    # Act
    offenders = setup_pr_offenders(paths, DEFAULT_LAYOUT)

    # Assert
    assert offenders == paths


def test_should_keep_a_product_file_out_when_setup_offenders_are_read():
    # Arrange
    paths = ("config/stack.toml", ".github/workflows/ci.yml", ".gitignore")

    # Act
    offenders = setup_pr_offenders(paths, DEFAULT_LAYOUT)

    # Assert
    assert offenders == ()


def _slug(cwd: Path) -> str:
    return "".join(character if character.isalnum() else "-" for character in str(cwd))


def test_should_allow_a_write_when_the_cwd_holds_an_underscore():
    # Arrange
    cwd = Path("/Users/admin/acme_shop/work/review-lead")
    path = SCRATCHPAD_ROOT / "-Users-admin-acme-shop-work-review-lead" / SESSION / "scratchpad" / "report.md"

    # Act
    result = is_own_scratchpad(path, cwd, SESSION, SCRATCHPAD_ROOT)

    # Assert
    assert result is True


def test_should_allow_a_write_when_the_cwd_slug_passes_the_length_limit():
    # Arrange
    cwd = Path("/" + "a" * 250)
    folder = ("-" + "a" * 249)[:200] + "-k3j5h2"
    path = SCRATCHPAD_ROOT / folder / SESSION / "scratchpad" / "report.md"

    # Act
    result = is_own_scratchpad(path, cwd, SESSION, SCRATCHPAD_ROOT)

    # Assert
    assert result is True


def test_should_refuse_a_write_when_a_long_cwd_slug_differs_before_the_cut():
    # Arrange
    cwd = Path("/" + "b" * 250)
    folder = ("-" + "a" * 199) + "-k3j5h2"
    path = SCRATCHPAD_ROOT / folder / SESSION / "scratchpad" / "report.md"

    # Act
    result = is_own_scratchpad(path, cwd, SESSION, SCRATCHPAD_ROOT)

    # Assert
    assert result is False


def test_should_refuse_a_write_when_the_scratchpad_root_names_another_uid(tmp_path):
    # Arrange
    path = tmp_path / "claude-0" / SCRATCHPAD_SLUG / SESSION / "scratchpad" / "report.md"

    # Act
    result = is_own_scratchpad(path, SCRATCHPAD_CWD, SESSION, tmp_path / "claude-501")

    # Assert
    assert result is False


def test_should_refuse_a_write_when_the_scratchpad_folder_is_the_target(tmp_path):
    # Arrange
    root = tmp_path / "claude-501"
    cwd = tmp_path / "work" / "lab"
    scratch = root / _slug(cwd) / SESSION / "scratchpad"

    # Act
    result = is_own_scratchpad(scratch, cwd, SESSION, root)

    # Assert
    assert result is False


def test_should_refuse_a_write_when_a_scratchpad_symlink_points_outside(tmp_path):
    # Arrange
    root = tmp_path / "claude-501"
    cwd = tmp_path / "work" / "lab"
    scratch = root / _slug(cwd) / SESSION / "scratchpad"
    scratch.mkdir(parents=True)
    outside = tmp_path / "outside.txt"
    outside.write_text("x\n", encoding="utf-8")
    link = scratch / "report.md"
    link.symlink_to(outside)

    # Act
    result = is_own_scratchpad(link, cwd, SESSION, root)

    # Assert
    assert result is False


# A product with `.ai-artifacts/` folders and its technical design in `docs/designs/` (acceptance criteria).
CONFIGURED = ProductLayout(
    planning_artifacts=".ai-artifacts/planning-artifacts",
    implementation_artifacts=".ai-artifacts/implementation-artifacts",
    specs=".ai-artifacts/specs",
    blueprint=BlueprintGlobs(design=("docs/designs/**",)),
)


@pytest.mark.parametrize(
    ("role", "path", "branch", "expected"),
    [
        (Role.DEV, "docs/designs/x.md", "story/4-4-build", True),
        (Role.DEV, "docs/designs/x.md", "setup/4-4-ci", False),
        (Role.VALIDATOR, "docs/designs/x.md", "story/4-4-build", False),
        (Role.DEV, ".ai-artifacts/planning-artifacts/intent/i.md", "story/4-4-build", False),
        (Role.DEV, ".ai-artifacts/planning-artifacts/holdouts/HS-1.md", "story/4-4-build", False),
        (Role.DEV, ".ai-aftifacts/planning-artifacts/intent/i.md", "story/4-4-build", True),
        (Role.ARCHITECT, "docs/designs/x.md", "blueprint/design", True),
        (Role.PO, "docs/designs/x.md", "blueprint/scope", False),
        (Role.PO, ".ai-artifacts/planning-artifacts/holdouts/HS-1.md", "blueprint/scope", True),
        (Role.PO, ".ai-artifacts/planning-artifacts/epics.md", "plan/epic-3", True),
        (Role.DEV, ".ai-artifacts/planning-artifacts/epics.md", "story/4-4-build", False),
    ],
)
def test_should_guard_the_configured_layout_when_the_product_moves_its_blueprint(
    role, path, branch, expected
):
    # Arrange
    worktree = LAB

    # Act
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI, branch, layout=CONFIGURED)

    # Assert
    assert result is expected


def test_should_fold_case_when_a_configured_blueprint_glob_holds_capitals():
    # Arrange
    layout = ProductLayout(blueprint=BlueprintGlobs(design=("Docs/Designs/**",)))

    # Act
    result = may_write(Role.DEV, LAB, LAB / "docs/designs/x.md", PRIORITIES, WIKI, layout=layout)

    # Assert
    assert result is False


@pytest.mark.parametrize(
    ("path", "branch", "touches", "expected"),
    [
        ("docs/designs/x.md", "story/4-4-build", ("docs/designs/x.md",), ()),
        ("docs/designs/a/x.md", "story/4-4-build", ("docs/designs/a/**",), ()),
        ("docs/designs/y.md", "story/4-4-build", ("docs/designs/x.md",), ("docs/designs/y.md",)),
        ("docs/designs/x.md", "story/4-4-build", (), ("docs/designs/x.md",)),
        ("docs/designs/x.md", "setup/4-4-ci", ("docs/designs/x.md",), ("docs/designs/x.md",)),
        (
            ".ai-artifacts/planning-artifacts/intent/i.md",
            "story/4-4-build",
            ("**",),
            (".ai-artifacts/planning-artifacts/intent/i.md",),
        ),
    ],
    ids=["named", "named-by-glob", "another-file", "no-touches", "setup-branch", "not-a-design-file"],
)
def test_should_allow_only_the_design_files_the_touches_name_when_a_story_pr_changes_them(
    path, branch, touches, expected
):
    # Arrange
    target = story_pr_offenders

    # Act
    offenders = target((path,), "4-4", branch, PRIORITIES, WIKI, CONFIGURED, touches)

    # Assert
    assert offenders == expected


PLANNING = DEFAULT_LAYOUT.planning_artifacts
RUNTIME_CODE = ".factory-runtime/celestia"


@pytest.mark.parametrize(
    ("branch", "path", "free"),
    [
        ("proposal/x", ".claude/skills/factory-dev/SKILL.md", True),
        ("proposal/x", "_bmad/custom/bmad-build.toml", True),
        ("proposal/x", f"{RUNTIME_CODE}/modules/talk/talk_controller.py", True),
        ("proposal/x", ".factory-runtime/VERSION", True),
        ("proposal/x", ".github/workflows/ci.yml", False),
        ("proposal/x", ".claude/settings.json", False),
        ("proposal/x", ".Claude/Settings.local.json", False),
        ("proposal/x", ".mcp.json", False),
        ("proposal/x", ".factory-runtime/config/factory.toml", False),
        ("proposal/x", ".factory-runtime/config/profiles/dev.toml", False),
        ("proposal/x", ".factory-runtime/settings/dev.json", False),
        ("proposal/x", f"{RUNTIME_CODE}/modules/guarding/usecases/guard.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/modules/delivery/usecases/merge_proposal_usecase.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/protected_path.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/transports/hooks/hook_io.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/gh_write_command.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/kill_by_name.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/whole_disk_search.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/types/product_layout.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/modules/help/models/requests/record_decision_request.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/modules/publishing/commands/handlers/publish_wiki_handler.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/modules/sessions/commands/handlers/launch_session_handler.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/modules/delivery/commands/handlers/sync_staging_handler.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/transports/rpc/rpc_server.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/api/impl/claude_cli_process_api.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/constants/limits.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/entities/budget.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/agent_command_catalog.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/agent_commands.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/diff_paths.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/done_commit.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/approved_by.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/can_claim.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/session_environment.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/apps/factory_exec.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/staging_move.py", False),
        ("proposal/x", f"{RUNTIME_CODE}/shared/domain/rules/review_packet.py", False),
        ("proposal/x", ".factory-runtime/../src/app.py", False),
        ("proposal/x", "src/app.py", False),
        ("proposal/x", f"{PLANNING}/architecture/ARCHITECTURE-SPINE.md", False),
        ("blueprint/x", f"{PLANNING}/architecture/ARCHITECTURE-SPINE.md", True),
        ("blueprint/x", f"{PLANNING}/prds/prd.md", False),
        ("blueprint/x", f"{DEFAULT_LAYOUT.holdouts_folder}/HS-01.md", False),
        ("blueprint/x", ".claude/skills/factory-dev/SKILL.md", False),
        ("setup/x", ".claude/skills/factory-dev/SKILL.md", False),
    ],
)
def test_should_name_the_path_when_only_the_user_may_merge_it(branch, path, free):
    # Arrange
    expected = None if free else path

    # Act
    answer = user_only_path(branch, (path,), DEFAULT_LAYOUT)

    # Assert
    assert answer == expected


def test_should_name_every_user_only_file_that_exists_when_the_list_is_read():
    # Arrange
    runtime = Path(__file__).resolve().parents[4]
    listed = [glob for glob in USER_ONLY if glob.startswith(".factory-runtime/celestia/")]

    # Act
    missing = [
        glob
        for glob in listed
        if not (runtime / glob.removeprefix(".factory-runtime/").removesuffix("/**")).exists()
    ]

    # Assert
    assert missing == []


@pytest.mark.parametrize(
    ("paths", "expected"),
    [
        ((".factory-runtime/VERSION", ".claude/x.md"), True),
        ((".Factory-Runtime/celestia/a.py",), True),
        ((".claude/x.md",), False),
    ],
)
def test_should_ask_for_the_start_check_when_the_runtime_changes(paths, expected):
    # Arrange
    target = changes_runtime

    # Act
    answer = target(paths)

    # Assert
    assert answer is expected
