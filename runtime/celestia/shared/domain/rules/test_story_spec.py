from pathlib import Path

import pytest

from celestia.shared.domain.rules.story_spec import (
    PROJECT_SPECS,
    QUICK_SPECS,
    frontmatter_lines,
    quick_unit,
    spec_folder,
    spec_hint,
    spec_paths,
    spec_pattern,
    spec_problem,
    spec_slug,
    spec_status,
    story_of_spec,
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


@pytest.mark.parametrize(
    ("text", "lines"),
    [
        ("---\ntitle: x\nstatus: 'done'\n---\n", ["title: x", "status: 'done'"]),
        ("\ufeff---\nstatus: 'done'\n---\n", ["status: 'done'"]),
        ("body\nstatus: done\n", []),
        ("---\ntitle: x\n", []),
    ],
)
def test_should_answer_the_lines_between_the_delimiter_pair_when_the_frontmatter_is_read(text, lines):
    # Arrange
    given = text

    # Act
    answer = frontmatter_lines(given)

    # Assert
    assert answer == lines


@pytest.mark.parametrize(
    ("story_id", "unit"),
    [("add-login.1", QUICK_UNIT), ("add-login.12", QUICK_UNIT)],
)
def test_should_name_the_quick_unit_when_the_story_id_holds_a_dot(story_id, unit):
    # Arrange
    given = story_id

    # Act
    answer = quick_unit(given)

    # Assert
    assert answer == unit


@pytest.mark.parametrize(
    ("story_id", "hint"),
    [
        ("4-5", f"{PROJECT_SPECS}/spec-4-5-*.md"),
        ("add-login.1", f"{QUICK_SPECS}/{QUICK_UNIT}/stories/1-*.md"),
    ],
)
def test_should_name_the_spec_pattern_when_a_missing_spec_is_named(story_id, hint):
    # Arrange
    given = story_id

    # Act
    answer = spec_hint(given)

    # Assert
    assert answer == hint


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


def test_should_find_the_project_spec_when_the_commit_holds_it():
    # Arrange
    found = ("README.md", f"{PROJECT_SPECS}/spec-4-5-build.md")

    # Act
    answer = spec_paths(found, "4-5")

    # Assert
    assert answer == (f"{PROJECT_SPECS}/spec-4-5-build.md",)


def test_should_find_the_quick_spec_when_the_story_names_its_unit():
    # Arrange
    folder = f"{QUICK_SPECS}/{QUICK_UNIT}/stories"
    found = (f"{folder}/1-add-login.md",)

    # Act
    answer = spec_paths(found, "add-login.1")

    # Assert
    assert answer == (f"{folder}/1-add-login.md",)


def test_should_skip_another_units_spec_when_it_carries_the_same_story_number():
    # Arrange
    found = (f"{QUICK_SPECS}/spec-refunds/stories/1-refund-fee.md",)

    # Act
    answer = spec_paths(found, "add-login.1")

    # Assert
    assert answer == ()


def test_should_find_one_spec_when_two_units_hold_a_story_one():
    # Arrange
    own = f"{QUICK_SPECS}/{QUICK_UNIT}/stories/1-add-login.md"
    found = (own, f"{QUICK_SPECS}/spec-refunds/stories/1-refund-fee.md")

    # Act
    answer = spec_paths(found, "add-login.1")

    # Assert
    assert answer == (own,)


def test_should_answer_both_specs_in_path_order_when_the_commit_holds_two():
    # Arrange
    found = (f"{PROJECT_SPECS}/spec-4-5-second.md", f"{PROJECT_SPECS}/spec-4-5-build.md")

    # Act
    answer = spec_paths(found, "4-5")

    # Assert
    assert answer == (
        f"{PROJECT_SPECS}/spec-4-5-build.md",
        f"{PROJECT_SPECS}/spec-4-5-second.md",
    )


@pytest.mark.parametrize("found", [(), ("README.md", f"{PROJECT_SPECS}/draft-4-5.md")])
def test_should_answer_no_spec_when_the_commit_holds_none(found):
    # Arrange
    given = found

    # Act
    answer = spec_paths(given, "4-5")

    # Assert
    assert answer == ()


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (f"{PROJECT_SPECS}/spec-5-10-plan-changes.md", "5-10"),
        (f"{QUICK_SPECS}/{QUICK_UNIT}/stories/3-export.md", "add-login.3"),
        (f"{PROJECT_SPECS}/epic-5-context.md", None),
        (f"{PROJECT_SPECS}/spec-5-10.md", None),
        (f"{QUICK_SPECS}/{QUICK_UNIT}/stories/draft-3.md", None),
        (f"{QUICK_SPECS}/{QUICK_UNIT}/3-export.md", None),
        ("src/auth/login.py", None),
    ],
)
def test_should_answer_the_story_id_when_the_path_is_a_spec(path, expected):
    # Arrange
    given = path

    # Act
    answer = story_of_spec(given)

    # Assert
    assert answer == expected
