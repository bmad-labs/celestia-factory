from pathlib import Path

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.protected_path import may_write

WORKTREE = Path("/Users/u/.celestia/acme-shop/work/review-lead")
PRIORITIES = "docs/priorities.md"
WIKI = "docs/wiki/"
IN_WORKTREE = WORKTREE / "epics.md"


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
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI)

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
    answers = [may_write(role, worktree, worktree / path, PRIORITIES, WIKI) for role in roles]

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
    result = may_write(Role.PO, worktree, Path(path), PRIORITIES, WIKI)

    # Assert
    assert result is False


def test_should_refuse_a_relative_path_outside_the_worktree_when_it_walks_up():
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(Role.PO, worktree, Path("../../po/epics.md"), PRIORITIES, WIKI)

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
    answers = [may_write(role, worktree, worktree / path, priorities, wiki) for role in roles]

    # Assert
    assert answers == [False] * len(roles)


def test_should_allow_a_ticket_tree_file_when_the_role_row_names_only_protected_globs():
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(Role.REVIEW_LEAD, worktree, WORKTREE / ".ai-aftifacts/epics.md", PRIORITIES, WIKI)

    # Assert
    assert result is True


def test_should_allow_nested_source_prose_that_holds_no_protected_folder_name():
    # Arrange
    path = WORKTREE / "src/claude/settings.py"

    # Act
    result = may_write(Role.DEV, WORKTREE, path, PRIORITIES, WIKI)

    # Assert
    assert result is True


def test_should_read_the_same_answers_when_the_worktree_is_given_relative():
    # Arrange
    worktree = Path("work/review-lead")

    # Act
    inside = may_write(Role.ARCHITECT, worktree, Path("src/a.py"), PRIORITIES, WIKI)
    refused = may_write(Role.REVIEW_LEAD, worktree, Path(".github/workflows/ci.yml"), PRIORITIES, WIKI)

    # Assert
    assert (inside, refused) == (True, False)


def test_should_keep_the_worktree_prefix_when_a_path_shares_its_first_letters():
    # Arrange
    sibling = Path("/Users/u/.celestia/acme-shop/work/review-lead-2/.github/workflows/ci.yml")

    # Act
    result = may_write(Role.REVIEW_LEAD, WORKTREE, sibling, PRIORITIES, WIKI)

    # Assert
    assert result is False


def test_should_allow_a_path_that_names_the_worktree_itself_when_no_protected_folder_is_named():
    # Arrange
    path = Path("/Users/u/.celestia/acme-shop/work/review-lead/./src/../src/a.py")

    # Act
    result = may_write(Role.REVIEW_LEAD, WORKTREE, path, PRIORITIES, WIKI)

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
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI, branch)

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
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI, branch)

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
    result = may_write(role, worktree, worktree / path, PRIORITIES, WIKI, branch)

    # Assert
    assert result is False


@pytest.mark.parametrize("path", TICKET_TREE_PATHS)
def test_should_allow_the_ticket_tree_paths_when_the_branch_is_a_plan_branch(path):
    # Arrange
    worktree = WORKTREE

    # Act
    result = may_write(Role.PO, worktree, worktree / path, PRIORITIES, WIKI, "plan/epic-3")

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
    result = may_write(Role.PO, worktree, worktree / path, PRIORITIES, WIKI, "Blueprint/scope")

    # Assert
    assert result is False


def test_should_allow_the_blueprint_glob_when_the_branch_carries_another_case():
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/planning-artifacts/prds/prd.md"

    # Act
    result = may_write(Role.PO, worktree, path, PRIORITIES, WIKI, "Blueprint/scope")

    # Assert
    assert result is True


CHANGE_PROPOSAL = ".ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-11-03-x.md"


@pytest.mark.parametrize("role", [Role.PO, Role.ARCHITECT])
def test_should_allow_the_change_proposal_at_the_blueprint_root_when_the_branch_is_a_blueprint_branch(role):
    # Arrange
    worktree = WORKTREE
    branch = "blueprint/scope" if role is Role.PO else "blueprint/design"

    # Act
    result = may_write(role, worktree, worktree / CHANGE_PROPOSAL, PRIORITIES, WIKI, branch)

    # Assert
    assert result is True


def test_should_refuse_the_change_proposal_under_implementation_artifacts_on_a_blueprint_branch():
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/implementation-artifacts/sprint-change-proposal-2026-11-03-x.md"

    # Act
    result = may_write(Role.PO, worktree, path, PRIORITIES, WIKI, "blueprint/scope")

    # Assert
    assert result is False


@pytest.mark.parametrize("branch", ["story/1-1-login", "plan/epic-3"])
def test_should_refuse_a_holdout_draft_when_the_branch_is_not_a_blueprint_branch(branch):
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/planning-artifacts/holdouts/HS-7.md"

    # Act
    result = may_write(Role.PO, worktree, path, PRIORITIES, WIKI, branch)

    # Assert
    assert result is False


def test_should_allow_a_prd_when_the_branch_is_a_plan_branch():
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/planning-artifacts/prds/prd.md"

    # Act
    result = may_write(Role.PO, worktree, path, PRIORITIES, WIKI, "plan/epic-3")

    # Assert
    assert result is True


def test_should_allow_a_story_its_own_spec_when_the_branch_is_a_story_branch():
    # Arrange
    worktree = WORKTREE
    path = worktree / ".ai-aftifacts/implementation-artifacts/spec-1-1-login.md"

    # Act
    result = may_write(Role.DEV, worktree, path, PRIORITIES, WIKI, "story/1-1-login")

    # Assert
    assert result is True
