from celestia.shared.domain.rules.plan_pr_only import plan_pr_only
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout

PLAN_PATHS = (
    ".ai-aftifacts/planning-artifacts/epics.md",
    ".ai-aftifacts/specs/spec-password-reset/SPEC.md",
    ".ai-aftifacts/specs/spec-password-reset/stories/password-reset.1-reset.md",
    ".ai-aftifacts/implementation-artifacts/sprint-status.yaml",
    ".ai-aftifacts/implementation-artifacts/epic-3-context.md",
    ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
)


def test_should_pass_every_ticket_tree_path_when_the_plan_row_is_checked():
    # Arrange
    target = plan_pr_only

    # Act
    result = target(PLAN_PATHS, DEFAULT_LAYOUT)

    # Assert
    assert result is None


def test_should_name_the_first_foreign_path_when_the_plan_pr_changes_code():
    # Arrange
    paths = (PLAN_PATHS[0], "src/auth/login.py", ".ai-aftifacts/implementation-artifacts/spec-3-5-x.md")

    # Act
    result = plan_pr_only(paths, DEFAULT_LAYOUT)

    # Assert
    assert result == "src/auth/login.py"


def test_should_refuse_a_spec_readme_when_it_sits_outside_the_spec_folder():
    # Arrange
    target = plan_pr_only

    # Act
    result = target((".ai-aftifacts/agent-diary.md", ".ai-aftifacts/specs/README.md"), DEFAULT_LAYOUT)

    # Assert
    assert result == ".ai-aftifacts/agent-diary.md"


def test_should_pass_an_empty_diff_when_nothing_changed():
    # Arrange
    target = plan_pr_only

    # Act
    result = target((), DEFAULT_LAYOUT)

    # Assert
    assert result is None


def test_should_follow_the_bmad_roots_when_the_project_keeps_them_elsewhere():
    # Arrange
    target = plan_pr_only

    # Act
    result = target(
        ("plan/epics.md", "plan/records/sprint-status.yaml"),
        ProductLayout(planning_artifacts="plan", implementation_artifacts="plan/records"),
    )

    # Assert
    assert result is None


def test_should_pass_the_renamed_epics_file_when_the_layout_moves_the_planning_folder():
    # Arrange
    layout = ProductLayout(
        planning_artifacts=".ai-artifacts/planning-artifacts",
        implementation_artifacts=".ai-artifacts/implementation-artifacts",
        specs=".ai-artifacts/specs",
    )

    # Act
    result = plan_pr_only(
        (".ai-artifacts/planning-artifacts/epics.md", ".ai-aftifacts/planning-artifacts/epics.md"), layout
    )

    # Assert
    assert result == ".ai-aftifacts/planning-artifacts/epics.md"
