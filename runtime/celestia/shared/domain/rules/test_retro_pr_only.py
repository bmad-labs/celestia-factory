import pytest

from celestia.shared.domain.rules.retro_pr_only import retro_pr_only, retro_unit
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, LayoutFiles, ProductLayout

EPIC_RETRO = ".ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
QUICK_RETRO = ".ai-aftifacts/specs/spec-reset/RETROSPECTIVE.md"
SPRINT = ".ai-aftifacts/implementation-artifacts/sprint-status.yaml"
TREE = (EPIC_RETRO, QUICK_RETRO, SPRINT)


def test_should_accept_the_three_retro_outputs_when_a_retro_pr_is_read():
    # Arrange
    paths = [EPIC_RETRO, QUICK_RETRO, SPRINT]

    # Act
    offender = retro_pr_only(paths, TREE, DEFAULT_LAYOUT)

    # Assert
    assert offender is None


@pytest.mark.parametrize(
    "path",
    [
        "src/auth/login.py",
        ".ai-aftifacts/implementation-artifacts/spec-6-3-retrospective.md",
        ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
        ".ai-aftifacts/implementation-artifacts/epic-6-context.md",
        ".ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.txt",
        ".ai-aftifacts/specs/spec-reset/SPEC.md",
        ".ai-aftifacts/specs/spec-reset/RETROSPECTIVE.md.orig",
    ],
)
def test_should_refuse_the_first_path_that_is_not_a_retro_output_when_a_retro_pr_is_read(path):
    # Arrange
    paths = [EPIC_RETRO, path, SPRINT]

    # Act
    offender = retro_pr_only(paths, (*TREE, path), DEFAULT_LAYOUT)

    # Assert
    assert offender == path


def test_should_refuse_the_sprint_status_line_alone_when_a_retro_pr_is_read():
    # Arrange
    paths = [SPRINT]

    # Act
    offender = retro_pr_only(paths, (SPRINT,), DEFAULT_LAYOUT)

    # Assert
    assert offender == SPRINT


def test_should_accept_the_sprint_status_line_with_one_document_when_a_retro_pr_is_read():
    # Arrange
    paths = [SPRINT, QUICK_RETRO]

    # Act
    offender = retro_pr_only(paths, (SPRINT, QUICK_RETRO), DEFAULT_LAYOUT)

    # Assert
    assert offender is None


def test_should_refuse_when_a_retro_pr_only_deletes_a_retro_document():
    # Arrange
    paths = [EPIC_RETRO, SPRINT]
    tree = (SPRINT,)

    # Act
    offender = retro_pr_only(paths, tree, DEFAULT_LAYOUT)

    # Assert
    assert offender == EPIC_RETRO


def test_should_refuse_when_a_retro_pr_deletes_sprint_status():
    # Arrange
    paths = [EPIC_RETRO, SPRINT]
    tree = (EPIC_RETRO,)

    # Act
    offender = retro_pr_only(paths, tree, DEFAULT_LAYOUT)

    # Assert
    assert offender == SPRINT


def test_should_name_the_unit_when_the_retro_branch_does():
    # Arrange
    branch = "retro/epic-6"

    # Act
    unit = retro_unit(branch, (EPIC_RETRO, SPRINT), DEFAULT_LAYOUT)

    # Assert
    assert unit == "epic-6"


def test_should_name_the_unit_when_the_retro_document_does_and_the_branch_does_not():
    # Arrange
    branch = "retro/cleanup"

    # Act
    unit = retro_unit(branch, (QUICK_RETRO, SPRINT), DEFAULT_LAYOUT)

    # Assert
    assert unit == "spec-spec-reset"


def test_should_answer_no_unit_when_neither_the_branch_nor_a_document_names_one():
    # Arrange
    branch = "retro/cleanup"
    paths = [SPRINT]

    # Act
    unit = retro_unit(branch, paths, DEFAULT_LAYOUT)

    # Assert
    assert unit is None


def test_should_accept_a_quick_unit_retro_pr_when_it_adds_only_the_retrospective_document():
    # Arrange
    paths = [QUICK_RETRO]

    # Act
    offender = retro_pr_only(paths, (QUICK_RETRO,), DEFAULT_LAYOUT)

    # Assert
    assert offender is None


# A product that keeps its implementation records in `plan`, its quick specs three folders deep, and other BMAD
# file names.
RENAMED = ProductLayout(
    implementation_artifacts="plan",
    specs="docs/work/specs",
    files=LayoutFiles(story_spec_prefix="story-", stories_folder="tasks"),
)


def test_should_accept_the_retro_outputs_and_name_the_unit_when_the_layout_renames_the_folders():
    # Arrange
    epic, quick, sprint = (
        "plan/epic-6-retro-2026-11-07.md",
        "docs/work/specs/spec-reset/RETROSPECTIVE.md",
        "plan/sprint-status.yaml",
    )
    paths = [epic, quick, sprint]

    # Act
    offender = retro_pr_only(paths, paths, RENAMED)
    units = (retro_unit("retro/cleanup", (epic,), RENAMED), retro_unit("retro/cleanup", (quick,), RENAMED))

    # Assert
    assert offender is None
    assert units == ("epic-6", "spec-spec-reset")


def test_should_refuse_a_default_folder_retro_when_the_layout_renames_the_folders():
    # Arrange
    paths = [EPIC_RETRO]

    # Act
    offender = retro_pr_only(paths, paths, RENAMED)

    # Assert
    assert offender == EPIC_RETRO
