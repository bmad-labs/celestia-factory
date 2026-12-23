import pytest

from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.story_spec_files import read_spec_status, spec_matches

UNIT = "epic-4"
QUICK_UNIT = "spec-add-login"

PROJECT_SPECS = DEFAULT_LAYOUT.implementation_artifacts
QUICK_SPECS = DEFAULT_LAYOUT.specs


def test_should_find_the_project_spec_by_prefix_when_one_exists(tmp_path):
    # Arrange
    folder = tmp_path / PROJECT_SPECS
    folder.mkdir(parents=True)
    spec = folder / "spec-4-3-dispatch.md"
    spec.write_text("x\n")

    # Act
    found = spec_matches(tmp_path, "project", "4-3", UNIT, DEFAULT_LAYOUT)

    # Assert
    assert found == (spec,)


def test_should_find_the_quick_spec_by_prefix_when_one_exists(tmp_path):
    # Arrange
    folder = tmp_path / QUICK_SPECS / QUICK_UNIT / "stories"
    folder.mkdir(parents=True)
    spec = folder / "1-add-login.md"
    spec.write_text("x\n")

    # Act
    found = spec_matches(tmp_path, "quick", "add-login.1", QUICK_UNIT, DEFAULT_LAYOUT)

    # Assert
    assert found == (spec,)


@pytest.mark.parametrize(
    ("flow", "story_id", "unit"),
    [("project", "4-3", UNIT), ("quick", "add-login.1", QUICK_UNIT)],
)
def test_should_answer_no_spec_when_the_folder_is_missing(tmp_path, flow, story_id, unit):
    # Arrange
    given = (tmp_path, flow, story_id, unit)

    # Act
    found = spec_matches(*given, DEFAULT_LAYOUT)

    # Assert
    assert found == ()


def test_should_answer_every_spec_when_two_carry_the_prefix(tmp_path):
    # Arrange
    folder = tmp_path / PROJECT_SPECS
    folder.mkdir(parents=True)
    for name in ("spec-4-3-a.md", "spec-4-3-b.md"):
        (folder / name).write_text("x\n")

    # Act
    found = spec_matches(tmp_path, "project", "4-3", UNIT, DEFAULT_LAYOUT)

    # Assert
    assert [path.name for path in found] == ["spec-4-3-a.md", "spec-4-3-b.md"]


def test_should_read_the_status_when_the_spec_holds_a_frontmatter(tmp_path):
    # Arrange
    spec = tmp_path / "spec.md"
    spec.write_text("---\nstatus: 'done'\n---\n", encoding="utf-8")

    # Act
    answer = read_spec_status(spec)

    # Assert
    assert answer == "done"


@pytest.mark.parametrize("spec", [None])
def test_should_answer_no_status_when_there_is_no_spec(spec):
    # Arrange
    given = spec

    # Act
    answer = read_spec_status(given)

    # Assert
    assert answer is None


def test_should_answer_no_status_when_the_spec_cannot_be_read(tmp_path):
    # Arrange
    missing = tmp_path / "gone.md"

    # Act
    answer = read_spec_status(missing)

    # Assert
    assert answer is None
