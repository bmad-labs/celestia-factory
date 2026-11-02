from pathlib import Path

from celestia.shared.domain.rules.approved_by import done_diff_only, with_approved_by

EXAMPLE = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs/06-data-modeling/factory-plan.example.yaml"
).read_text(encoding="utf-8")
DECISION = "0199a6f0-0310-7000-8000-000000000310"


def test_should_add_one_approved_by_line_when_the_unit_has_none():
    # Arrange
    before = EXAMPLE

    # Act
    after = with_approved_by(before, "spec-password-reset", DECISION)

    # Assert
    assert after is not None
    assert after.count("\n") == before.count("\n") + 1
    assert (
        "  - id: spec-password-reset                   # quick flow: spec-<slug>\n    approved_by: " in after
    )
    assert done_diff_only(before, after, "spec-password-reset")


def test_should_replace_the_line_when_the_unit_is_approved_again():
    # Arrange
    before = EXAMPLE

    # Act
    after = with_approved_by(before, "epic-1", DECISION)

    # Assert
    assert after is not None
    assert after.count("\n") == before.count("\n")
    assert f"    approved_by: {DECISION}" in after
    assert done_diff_only(before, after, "epic-1")


def test_should_answer_none_when_the_plan_has_no_such_unit():
    # Arrange
    target = with_approved_by

    # Act
    result = target(EXAMPLE, "epic-9", DECISION)

    # Assert
    assert result is None


def test_should_refuse_a_second_plan_line_when_the_diff_holds_more():
    # Arrange
    before = EXAMPLE
    after = with_approved_by(before, "spec-password-reset", DECISION).replace(
        "reason: One small, self-contained requirement.",
        "reason: One small, self-contained requirement, and a second change.",
    )

    # Act
    result = done_diff_only(before, after, "spec-password-reset")

    # Assert
    assert result is False


def test_should_refuse_an_unchanged_plan_when_no_line_was_added():
    # Arrange
    target = done_diff_only

    # Act
    result = target(EXAMPLE, EXAMPLE, "epic-1")

    # Assert
    assert result is False


def test_should_refuse_another_units_line_when_the_approval_lands_elsewhere():
    # Arrange
    before = EXAMPLE
    after = with_approved_by(before, "spec-password-reset", DECISION)

    # Act
    result = done_diff_only(before, after, "epic-1")

    # Assert
    assert result is False


def test_should_refuse_a_reindented_plan_when_the_whole_block_moved():
    # Arrange
    before = EXAMPLE
    after = with_approved_by(before, "spec-password-reset", DECISION).replace(
        "  - id: spec-password-reset", "   - id: spec-password-reset"
    )

    # Act
    result = done_diff_only(before, after, "spec-password-reset")

    # Assert
    assert result is False
