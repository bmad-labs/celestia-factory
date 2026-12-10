import pytest

from celestia.shared.domain.rules.read_back import (
    ALWAYS_REVIEW,
    NONE_NAMED,
    SPEC,
    UNDERSTOOD,
    read_back,
)

SUMMARY = "Epic 3 hands the plan to the User in plain words."
GAP_TEXT = "The Blueprint names no currency for the budget."
AREAS = ("src/auth/**", "db/migrations/**")
SPEC_PATH = ".ai-aftifacts/specs/spec-reset/SPEC.md"


@pytest.mark.parametrize(
    ("summary", "body", "areas", "expected"),
    [
        (
            SUMMARY,
            GAP_TEXT,
            AREAS,
            [UNDERSTOOD, SUMMARY, GAP_TEXT, ALWAYS_REVIEW, "- `src/auth/**`\n- `db/migrations/**`"],
        ),
        (SUMMARY, GAP_TEXT, (), [UNDERSTOOD, SUMMARY, GAP_TEXT, ALWAYS_REVIEW, NONE_NAMED]),
        (
            "\n" + SUMMARY + "\n",
            "\n" + GAP_TEXT + "\n",
            (),
            [UNDERSTOOD, SUMMARY, GAP_TEXT, ALWAYS_REVIEW, NONE_NAMED],
        ),
    ],
)
def test_should_name_the_sections_in_order_when_a_plan_body_is_composed(summary, body, areas, expected):
    # Arrange
    target = read_back

    # Act
    result = target(summary, body, areas, (), True)

    # Assert
    assert result.split("\n\n") == expected


def test_should_keep_every_gap_line_when_the_po_wrote_more_than_one():
    # Arrange
    body = "- The budget has no currency.\n- No CI workflow is named."
    target = read_back

    # Act
    result = target(SUMMARY, body, (), (), True)

    # Assert
    assert f"{body}\n\n{ALWAYS_REVIEW}" in result


@pytest.mark.parametrize(
    ("bmad_installed", "source"),
    [
        (True, "`bmad-spec` comes from `.claude/skills/bmad-spec/`"),
        (False, "BMAD is not installed in this repo"),
    ],
)
def test_should_name_the_unit_path_and_the_bmad_spec_source_when_the_body_is_composed(bmad_installed, source):
    # Arrange
    target = read_back
    paths = (SPEC_PATH,)

    # Act
    result = target(SUMMARY, GAP_TEXT, AREAS, paths, bmad_installed)

    # Assert
    assert result.index(GAP_TEXT) < result.index(SPEC) < result.index(ALWAYS_REVIEW)
    assert f"- `{SPEC_PATH}`" in result
    assert source in result


def test_should_omit_the_spec_part_when_the_plan_names_no_path():
    # Arrange
    target = read_back

    # Act
    result = target(SUMMARY, GAP_TEXT, AREAS, (), False)

    # Assert
    assert SPEC not in result
    assert result.index(GAP_TEXT) < result.index(ALWAYS_REVIEW)
