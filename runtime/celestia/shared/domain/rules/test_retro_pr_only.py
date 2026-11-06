import pytest

from celestia.shared.domain.rules.retro_pr_only import retro_pr_only

EPIC_RETRO = ".ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
QUICK_RETRO = ".ai-aftifacts/specs/spec-reset/RETROSPECTIVE.md"
SPRINT = ".ai-aftifacts/implementation-artifacts/sprint-status.yaml"
TREE = (EPIC_RETRO, QUICK_RETRO, SPRINT)


def test_should_accept_the_three_retro_outputs_when_a_retro_pr_is_read():
    # Arrange
    paths = [EPIC_RETRO, QUICK_RETRO, SPRINT]

    # Act
    offender = retro_pr_only(paths, TREE)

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
    offender = retro_pr_only(paths, (*TREE, path))

    # Assert
    assert offender == path


def test_should_refuse_the_sprint_status_line_alone_when_a_retro_pr_is_read():
    # Arrange
    paths = [SPRINT]

    # Act
    offender = retro_pr_only(paths, (SPRINT,))

    # Assert
    assert offender == SPRINT


def test_should_accept_the_sprint_status_line_with_one_document_when_a_retro_pr_is_read():
    # Arrange
    paths = [SPRINT, QUICK_RETRO]

    # Act
    offender = retro_pr_only(paths, (SPRINT, QUICK_RETRO))

    # Assert
    assert offender is None


def test_should_refuse_when_a_retro_pr_only_deletes_a_retro_document():
    # Arrange
    paths = [EPIC_RETRO, SPRINT]
    tree = (SPRINT,)

    # Act
    offender = retro_pr_only(paths, tree)

    # Assert
    assert offender == EPIC_RETRO


def test_should_refuse_when_a_retro_pr_deletes_sprint_status():
    # Arrange
    paths = [EPIC_RETRO, SPRINT]
    tree = (EPIC_RETRO,)

    # Act
    offender = retro_pr_only(paths, tree)

    # Assert
    assert offender == SPRINT
