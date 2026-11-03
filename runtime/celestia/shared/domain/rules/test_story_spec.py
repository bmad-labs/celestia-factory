from pathlib import Path

import pytest

from celestia.shared.domain.rules.story_spec import (
    PROJECT_SPECS,
    QUICK_SPECS,
    spec_folder,
    spec_pattern,
    spec_problem,
    spec_slug,
    spec_status,
)

ROOT = Path("/repo")
UNIT = "epic-4"
QUICK_UNIT = "spec-add-login"


@pytest.mark.parametrize(
    ("flow", "story_id", "unit", "folder", "pattern"),
    [
        ("project", "4-3", UNIT, PROJECT_SPECS, "spec-4-3-*.md"),
        ("quick", "add-login.1", QUICK_UNIT, f"{QUICK_SPECS}/{QUICK_UNIT}/stories", "1-*.md"),
    ],
)
def test_should_name_the_folder_and_pattern_when_a_flow_is_given(flow, story_id, unit, folder, pattern):
    # Arrange
    given = (flow, unit)

    # Act
    answer = (spec_folder(*given).as_posix(), spec_pattern(flow, story_id))

    # Assert
    assert answer == (folder, pattern)


@pytest.mark.parametrize(
    ("name", "flow", "story_id", "slug"),
    [
        ("spec-4-3-dispatch-a-fresh-dev-agent.md", "project", "4-3", "dispatch-a-fresh-dev-agent"),
        ("1-add-login.md", "quick", "add-login.1", "add-login"),
    ],
)
def test_should_read_the_slug_when_a_spec_name_is_given(name, flow, story_id, slug):
    # Arrange
    spec = ROOT / name

    # Act
    answer = spec_slug(spec, flow, story_id)

    # Assert
    assert answer == slug


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("---\ntitle: x\nstatus: 'done'\n---\n", "done"),
        ("---\nstatus: ready-for-dev\n---\n", "ready-for-dev"),
        ("---\nstatus: in-progress # the build started\n---\n", "in-progress"),
        ("---\ntitle: x\n---\n", None),
        ("no frontmatter\nstatus: done\n", None),
        ("\ufeff---\nstatus: 'done'\n---\n", "done"),
        ("\n---\nstatus: 'done'\n---\n", "done"),
    ],
)
def test_should_read_the_status_line_when_the_frontmatter_holds_one(text, status):
    # Arrange
    given = text

    # Act
    answer = spec_status(given)

    # Assert
    assert answer == status


def test_should_answer_no_status_when_there_is_no_text():
    # Arrange
    given = None

    # Act
    answer = spec_status(given)

    # Assert
    assert answer is None


def test_should_name_both_files_when_two_specs_carry_the_story_prefix():
    # Arrange
    matches = (ROOT / "spec-4-3-draft.md", ROOT / "spec-4-3-real.md")

    # Act
    answer = spec_problem(matches, ROOT, "4-3")

    # Assert
    assert answer == "Story 4-3 has more than one spec file, spec-4-3-draft.md, spec-4-3-real.md; keep one"


@pytest.mark.parametrize("matches", [(Path("/repo/spec-4-3-only.md"),), ()])
def test_should_answer_no_problem_when_one_or_no_spec_carries_the_prefix(matches):
    # Arrange
    given = matches

    # Act
    answer = spec_problem(given, ROOT, "4-3")

    # Assert
    assert answer is None
