import pytest

from celestia.shared.domain.rules.holdout_path import (
    first_holdout,
    is_holdout,
    strip_exclude_pathspecs,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT

HOLDOUTS = DEFAULT_LAYOUT.holdouts_folder


@pytest.mark.parametrize(
    "text",
    [
        ".ai-aftifacts/planning-artifacts/holdouts/HS-07.md",
        "/Users/u/.celestia/acme-shop/work/lab-1/story-1-2/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md",
        ".AI-AFTIFACTS/Planning-Artifacts/Holdouts/HS-07.md",
        "planning-artifacts/holdouts/",
        ".ai-aftifacts\\planning-artifacts\\holdouts\\HS-07.md",
        "see .ai-aftifacts/planning-artifacts/holdouts/HS-07.md and run it",
        "holdouts/HS-07.md",
        "cat ./holdouts/HS-07.md",
        "grep -r login holdouts/",
    ],
)
def test_should_name_the_holdout_folder_when_a_path_or_a_ref_points_into_it(text):
    # Arrange
    ref = text

    # Act
    refused = is_holdout(ref, HOLDOUTS)

    # Assert
    assert refused is True


@pytest.mark.parametrize(
    "text",
    [
        "holdouts",
        "staging-holdouts",
        "grades/staging-holdouts.jsonl",
        ".ai-aftifacts/planning-artifacts/prds/holdouts.md",
        "src/holdouts_test.py",
        "**/holdouts/*",
        "free form text about the holdout Scenarios that name no folder",
    ],
)
def test_should_name_no_holdout_folder_when_the_text_is_not_a_path_under_it(text):
    # Arrange
    value = text

    # Act
    refused = is_holdout(value, HOLDOUTS)

    # Assert
    assert refused is False


@pytest.mark.parametrize(
    "command",
    [
        "git diff -- ':!.ai-aftifacts/planning-artifacts/holdouts/**'",
        "git diff -- ':^.ai-aftifacts/planning-artifacts/holdouts/**'",
        "git status -- ':(exclude).ai-aftifacts/planning-artifacts/holdouts/**'",
        "git diff -- ':(exclude,glob).ai-aftifacts/planning-artifacts/holdouts/**'",
        "git status -- ':(top,exclude).ai-aftifacts/planning-artifacts/holdouts/**'",
    ],
    ids=["negation", "caret-negation", "exclude-magic", "exclude-and-glob", "top-and-exclude"],
)
def test_should_name_no_holdout_when_the_pathspec_excludes_the_folder(command):
    # Arrange
    text = command

    # Act
    stripped = strip_exclude_pathspecs(text)

    # Assert
    assert is_holdout(stripped, HOLDOUTS) is False
    assert is_holdout(text, HOLDOUTS) is True


def test_should_keep_a_magic_attribute_when_its_name_is_exclude():
    # Arrange
    command = "git diff -- ':(attr:exclude).ai-aftifacts/planning-artifacts/holdouts/**'"

    # Act
    stripped = strip_exclude_pathspecs(command)

    # Assert
    assert ":(attr:exclude)" in stripped
    assert is_holdout(stripped, HOLDOUTS) is True


def test_should_strip_an_exclude_pathspec_inside_a_nested_shell():
    # Arrange
    command = "bash -c \"git diff -- ':!.ai-aftifacts/planning-artifacts/holdouts/**'\""

    # Act
    stripped = strip_exclude_pathspecs(command)

    # Assert
    assert is_holdout(command, HOLDOUTS) is True
    assert is_holdout(stripped, HOLDOUTS) is False


def test_should_keep_the_rest_of_the_command_when_a_pathspec_excludes_the_folder():
    # Arrange
    command = "cat .ai-aftifacts/planning-artifacts/holdouts/HS-07.md ':!holdouts/HS-07.md'"

    # Act
    stripped = strip_exclude_pathspecs(command)

    # Assert
    assert stripped == "cat .ai-aftifacts/planning-artifacts/holdouts/HS-07.md"
    assert is_holdout(stripped, HOLDOUTS) is True


@pytest.mark.parametrize(
    "params",
    [
        {"ref": ".ai-aftifacts/planning-artifacts/holdouts/HS-07.md"},
        {"refs": ["docs/a.md", ".ai-aftifacts/planning-artifacts/holdouts/HS-07.md"]},
        {"text": "read /tmp/x/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md"},
        {"page": {"body": {"refs": ["planning-artifacts/holdouts/HS-07.md"]}}},
    ],
)
def test_should_find_a_holdout_path_when_it_sits_anywhere_in_the_input(params):
    # Arrange
    document = params

    # Act
    found = first_holdout(document, HOLDOUTS)

    # Assert
    assert found is not None
    assert "holdouts" in found


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"record": "holdouts", "story_id": "1-2"},
        {"refs": ["docs/a.md", "https://github.com/acme/shop/pull/7"]},
        {"n": 5, "to": ["lab-1-dev"]},
    ],
)
def test_should_find_nothing_when_the_input_names_no_holdout_path(params):
    # Arrange
    document = params

    # Act
    found = first_holdout(document, HOLDOUTS)

    # Assert
    assert found is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("qa/scenarios/HS-1.md", True),
        ("/Users/u/repo/qa/scenarios/HS-1.md", True),
        ("scenarios/HS-1.md", True),
        ("cat ./scenarios/HS-1.md", True),
        (".ai-aftifacts/planning-artifacts/holdouts/HS-1.md", False),
        ("docs/holdouts/HS-1.md", False),
        ("qa/scenarios-old/HS-1.md", True),
    ],
)
def test_should_follow_the_configured_folder_when_the_layout_moves_the_holdouts(text, expected):
    # Arrange
    folder = "qa/scenarios"

    # Act
    result = is_holdout(text, folder)

    # Assert
    assert result is expected


@pytest.mark.parametrize(
    ("text", "folder", "expected"),
    [
        ("cat /Users/a/.celestia/r/work/lab-1/s/holdouts/a.md", "holdouts", True),
        ("/Users/a/repo/docs/qa/holdouts/a.md", "docs/qa/holdouts", True),
        ("cat ./holdouts/a.md", "holdouts", True),
        ("cat /Users/a/repo/staging-holdouts/a.md", "holdouts", False),
    ],
)
def test_should_match_the_whole_folder_at_a_path_boundary_when_a_path_is_absolute(text, folder, expected):
    # Arrange
    target = is_holdout

    # Act
    result = target(text, folder)

    # Assert
    assert result is expected
