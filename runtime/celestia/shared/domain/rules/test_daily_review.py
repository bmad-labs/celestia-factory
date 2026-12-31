from datetime import UTC, datetime

from celestia.shared.domain.rules.daily_review import daily_request_id, daily_review_item, report_page

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def test_should_hold_the_whole_day_in_the_key_when_the_daily_item_is_built():
    # Arrange
    day = "2026-11-02"

    # Act
    item = daily_review_item(day, NOW, ())

    # Assert
    assert item.request_id == daily_request_id(day)
    assert item.request_id == "runner:daily-review:2026-11-02"


def test_should_keep_two_days_apart_when_the_report_pages_are_named():
    # Arrange
    today = "2026-11-02"

    # Act
    keys = (daily_request_id(today), daily_request_id("2026-11-03"))
    pages = (report_page(today), report_page("2026-11-03"))

    # Assert
    assert keys[0] != keys[1]
    assert pages == ("reports/2026-11-02.md", "reports/2026-11-03.md")
