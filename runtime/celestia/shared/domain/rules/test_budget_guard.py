from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.meter import RateWindow
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.rules.budget_guard import (
    BUDGET_LIMIT,
    PAUSED,
    PLAN_LIMIT,
    claim_refusal,
    spend_guard,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
RESET = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)


def _budget(spent_usd=0.0, budget_usd=100.0, five_pct=None, seven_pct=None):
    return Budget(
        day="2026-11-02",
        budget_usd=budget_usd,
        spent_usd=spent_usd,
        by_role={},
        guard=BudgetGuard.NORMAL,
        updated_at=NOW,
        five_hour=RateWindow(five_pct, RESET) if five_pct is not None else None,
        seven_day=RateWindow(seven_pct, RESET) if seven_pct is not None else None,
    )


@pytest.mark.parametrize(
    ("budget", "paused", "expected"),
    [
        (_budget(), False, None),
        (_budget(spent_usd=89.99), False, None),
        (_budget(spent_usd=90.0), False, BUDGET_LIMIT),
        (_budget(spent_usd=100.0), False, BUDGET_LIMIT),
        (_budget(five_pct=89.9), False, None),
        (_budget(five_pct=90.0), False, PLAN_LIMIT),
        (_budget(seven_pct=90.0), False, PLAN_LIMIT),
        # The design's order: paused first, then the budget, then the plan window.
        (_budget(spent_usd=100.0, five_pct=100.0), True, PAUSED),
        (_budget(spent_usd=90.0, five_pct=100.0), False, BUDGET_LIMIT),
    ],
)
def test_should_name_the_refusing_code_when_a_claim_is_checked(budget, paused, expected):
    # Arrange
    target = claim_refusal

    # Act
    result = target(budget, paused)

    # Assert
    assert result == expected


@pytest.mark.parametrize(
    ("budget", "expected"),
    [
        (_budget(), BudgetGuard.NORMAL),
        (_budget(spent_usd=89.99), BudgetGuard.NORMAL),
        (_budget(spent_usd=90.0), BudgetGuard.CLAIMS_STOPPED),
        (_budget(five_pct=95.0), BudgetGuard.CLAIMS_STOPPED),
        (_budget(spent_usd=100.0), BudgetGuard.STEPS_STOPPED),
    ],
)
def test_should_name_the_guard_when_the_spend_and_the_windows_are_read(budget, expected):
    # Arrange
    target = spend_guard

    # Act
    result = target(budget)

    # Assert
    assert result is expected
