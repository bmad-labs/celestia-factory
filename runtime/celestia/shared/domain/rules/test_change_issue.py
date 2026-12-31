from datetime import UTC, datetime

from celestia.shared.domain.rules.blueprint_review import BlueprintReview
from celestia.shared.domain.rules.change_issue import Change, issues_document, issues_from, with_changes

NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)
MERGED = "2026-12-24T09:00:00Z"
REVIEW = BlueprintReview("fits", "Before.", "After.", "Why.", "flowchart LR\n    A --> B")


def _rows(pr, count, review=None):
    return tuple(
        Change(pr, f"change {pr}.{n}", f"reason {pr}.{n}", MERGED, review if n == 1 else None)
        for n in range(1, count + 1)
    )


def _issue(*merges):
    issues = ()
    for rows in merges:
        issues = with_changes(issues, rows, NOW)
    [issue] = issues
    return issue


def test_should_name_the_change_number_when_one_pull_request_holds_several_changes():
    # Arrange
    target = _issue(_rows(141, 2), _rows(142, 1))

    # Act
    body = target.body

    # Assert
    assert "| change 141.1 | reason 141.1 | #141 (change 1) |" in body
    assert "| change 141.2 | reason 141.2 | #141 (change 2) |" in body
    assert "| change 142.1 | reason 142.1 | #142 |" in body


def test_should_show_an_undo_of_one_change_when_a_pull_request_holds_several():
    # Arrange
    target = _issue(_rows(141, 1), _rows(142, 3))

    # Act
    body = target.body

    # Assert
    assert "for example `undo #142 change 2`" in body


def test_should_show_an_undo_of_the_pull_request_when_each_holds_one_change():
    # Arrange
    target = _issue(_rows(141, 1), _rows(142, 1))

    # Act
    body = target.body

    # Assert
    assert "for example `undo #141`" in body


def test_should_draw_one_picture_when_a_reviewed_pull_request_holds_several_changes():
    # Arrange
    target = _issue(_rows(81, 3, REVIEW))

    # Act
    body = target.body

    # Assert
    assert body.count("<summary>#81: summary and picture</summary>") == 1


def test_should_add_every_change_once_when_the_same_merge_is_kept_twice():
    # Arrange
    rows = _rows(141, 2)

    # Act
    target = _issue(rows, rows)

    # Assert
    assert target.changes == rows
    assert issues_from(issues_document((target,))) == (target,)


def test_should_keep_every_row_under_the_body_limit_when_the_cells_are_too_long():
    # Arrange
    merges = [
        tuple(Change(pr, f"{n} <a|b> " * 90, f"why {n} " * 90, MERGED) for n in range(20))
        for pr in (141, 142, 143)
    ]
    target = _issue(*merges)

    # Act
    body = target.body

    # Assert
    rows = [line for line in body.splitlines() if line.endswith(" |") and "(change " in line]
    assert len(body) < 65_536
    assert len(rows) == 60
    assert rows[-1].endswith("| #143 (change 20) |")
    assert all(row.count("…") == 2 for row in rows)
