from datetime import UTC, datetime

from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.meter import RateWindow
from celestia.shared.domain.enums.budget_guard import BudgetGuard

NOW = datetime(2026, 11, 2, 9, 12, 35, tzinfo=UTC)
RESET = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
DOCUMENT = {
    "day": "2026-11-02",
    "budget_usd": 80,
    "spent_usd": 31.4,
    "by_role": {"dev": 9.1, "validator": 4.2},
    "guard": "normal",
    "five_hour": {"used_pct": 37.5, "resets_at": "2026-11-02T14:00:00Z"},
    "seven_day": {"used_pct": 41.2, "resets_at": "2026-11-06T00:00:00Z"},
    "updated_at": "2026-11-02T09:12:35Z",
}


def test_should_read_the_whole_file_when_it_is_a_budget():
    # Arrange
    document = dict(DOCUMENT)

    # Act
    result = Budget.from_document(document)

    # Assert
    assert result == Budget(
        day="2026-11-02",
        budget_usd=80.0,
        spent_usd=31.4,
        by_role={"dev": 9.1, "validator": 4.2},
        guard=BudgetGuard.NORMAL,
        updated_at=NOW,
        five_hour=RateWindow(37.5, RESET),
        seven_day=RateWindow(41.2, datetime(2026, 11, 6, tzinfo=UTC)),
    )


def test_should_write_the_guard_and_the_wait_when_the_guard_is_rate_limited():
    # Arrange
    budget = Budget(
        day="2026-11-02",
        budget_usd=80.0,
        spent_usd=31.4,
        by_role={"dev": 9.1},
        guard=BudgetGuard.RATE_LIMITED,
        updated_at=NOW,
        rate_limited_until=RESET,
    )

    # Act
    result = budget.to_document()

    # Assert
    assert result == {
        "day": "2026-11-02",
        "budget_usd": 80.0,
        "spent_usd": 31.4,
        "by_role": {"dev": 9.1},
        "guard": "rate-limited",
        "guard_reason": None,
        "updated_at": "2026-11-02T09:12:35Z",
        "rate_limited_until": "2026-11-02T14:00:00Z",
    }


def test_should_count_a_guard_this_build_does_not_know_as_normal_when_the_file_is_read():
    # Arrange
    document = dict(DOCUMENT) | {"guard": "tuned-off"}

    # Act
    result = Budget.from_document(document)

    # Assert
    assert result.guard is BudgetGuard.NORMAL


def test_should_refuse_a_document_with_no_spend_when_the_file_is_read():
    # Arrange
    document = {name: value for name, value in DOCUMENT.items() if name != "spent_usd"}

    # Act
    result = Budget.from_document(document)

    # Assert
    assert result is None


def test_should_share_the_whole_line_when_the_budget_is_zero():
    # Arrange
    budget = Budget("2026-11-02", 0.0, 0.0, {}, BudgetGuard.NORMAL, NOW)

    # Act
    result = budget.spend_share()

    # Assert
    assert result == 1.0


def test_should_round_the_share_to_the_numbers_the_file_holds_when_half_is_spent():
    # Arrange
    budget = Budget("2026-11-02", 80.0, 40.0, {}, BudgetGuard.NORMAL, NOW)

    # Act
    result = budget.spend_share()

    # Assert
    assert result == 0.5
