import pytest

from celestia.shared.domain.rules.read_back import ALWAYS_REVIEW, GAPS, NONE_NAMED, UNDERSTOOD, read_back

SUMMARY = "Epic 3 hands the plan to the User in plain words."
GAP_TEXT = "The Blueprint names no currency for the budget."
AREAS = ("src/auth/**", "db/migrations/**")


@pytest.mark.parametrize(
    ("summary", "gaps", "areas", "expected"),
    [
        (
            SUMMARY,
            GAP_TEXT,
            AREAS,
            [UNDERSTOOD, SUMMARY, GAPS, GAP_TEXT, ALWAYS_REVIEW, "- `src/auth/**`\n- `db/migrations/**`"],
        ),
        (SUMMARY, GAP_TEXT, (), [UNDERSTOOD, SUMMARY, GAPS, GAP_TEXT, ALWAYS_REVIEW, NONE_NAMED]),
        (
            "\n" + SUMMARY + "\n",
            "\n" + GAP_TEXT + "\n",
            (),
            [UNDERSTOOD, SUMMARY, GAPS, GAP_TEXT, ALWAYS_REVIEW, NONE_NAMED],
        ),
    ],
)
def test_should_name_the_three_sections_in_order_when_a_plan_body_is_composed(summary, gaps, areas, expected):
    # Arrange
    target = read_back

    # Act
    result = target(summary, gaps, areas)

    # Assert
    assert result.split("\n\n") == expected


def test_should_keep_every_gap_line_when_the_po_wrote_more_than_one():
    # Arrange
    gaps = "- The budget has no currency.\n- No CI workflow is named."
    target = read_back

    # Act
    result = target(SUMMARY, gaps, ())

    # Assert
    assert f"{GAPS}\n\n{gaps}\n\n{ALWAYS_REVIEW}" in result
